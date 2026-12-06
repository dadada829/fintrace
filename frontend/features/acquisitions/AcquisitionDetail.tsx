"use client";

import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  cancelAcquisition,
  controlAcquisition,
  getAcquisition,
  getAcquisitionEvents,
  getCandidates,
  type Acquisition,
  type AcquisitionControl,
  type AcquisitionEvents,
  type Candidates,
} from "@/lib/api/acquisitions";
import { ApiError } from "@/lib/api/errors";
import { useSessionStore } from "@/lib/auth/session";
import { formatDateTime } from "@/lib/ui/format";
import { AcquisitionError } from "./AcquisitionError";
import {
  MARKET_LABELS,
  acquisitionStatus,
  canConfirm,
  isTerminal,
  isWaiting,
  progressStep,
} from "./model";

type Data = { job: Acquisition; candidates: Candidates };
type Command = { operation: "confirm" | "resume"; body: AcquisitionControl };

export function AcquisitionDetail({ id }: { id: string }) {
  const store = useSessionStore();
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [commandError, setCommandError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [busy, setBusy] = useState(false);
  const [pendingCommand, setPendingCommand] = useState<Command | null>(null);
  const [events, setEvents] = useState<AcquisitionEvents | null>(null);
  const [eventError, setEventError] = useState<unknown>(null);
  const [eventsBusy, setEventsBusy] = useState(false);
  const alive = useRef(true);
  const mutation = useRef(false);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function load() {
      try {
        const job = await store.run(
          (session) => getAcquisition(id, session),
          controller.signal,
        );
        const candidates = await store.run(
          (session) => getCandidates(id, session),
          controller.signal,
        );
        if (controller.signal.aborted) return;
        setData({ job, candidates });
        setError(null);
        if (!isWaiting(job) && !mutation.current)
          timer = setTimeout(load, 2000);
      } catch (caught) {
        if (!controller.signal.aborted) setError(caught);
      }
    }
    void load();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [store, id, refresh]);

  async function command(
    operation: "confirm" | "resume",
    body?: AcquisitionControl,
  ) {
    if (!data || mutation.current) return;
    const current = pendingCommand ?? {
      operation,
      body: body ?? {
        request_id: crypto.randomUUID(),
        expected_version: data.job.version,
        retry_ingest: data.job.reason === "ingest_failed",
      },
    };
    mutation.current = true;
    setBusy(true);
    setCommandError(null);
    setNotice("");
    setPendingCommand(current);
    try {
      await store.run((session) =>
        controlAcquisition(id, current.operation, current.body, session),
      );
      if (!alive.current) return;
      setPendingCommand(null);
      setNotice("操作已受理，正在查询任务进度。");
    } catch (caught) {
      if (!alive.current) return;
      setCommandError(caught);
      if (
        caught instanceof ApiError &&
        [
          "validation",
          "conflict",
          "forbidden",
          "not_found",
          "not_enabled",
        ].includes(caught.kind)
      )
        setPendingCommand(null);
    } finally {
      mutation.current = false;
      if (alive.current) {
        setBusy(false);
        setRefresh((value) => value + 1);
      }
    }
  }

  function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!data) return;
    const form = new FormData(event.currentTarget);
    const selected = data.candidates.eligible.find(
      (c) =>
        `${c.candidate_id}:${c.source_record_sha256}` === form.get("candidate"),
    );
    if (!selected) return;
    void command("confirm", {
      request_id: crypto.randomUUID(),
      expected_version: data.candidates.version,
      candidate_id: selected.candidate_id,
      source_record_sha256: selected.source_record_sha256,
      reason: String(form.get("reason")).trim(),
    });
  }

  async function cancel() {
    if (mutation.current) return;
    mutation.current = true;
    setBusy(true);
    setCommandError(null);
    try {
      await store.run((session) => cancelAcquisition(id, session));
      if (alive.current) setNotice("取消已受理，等待当前步骤收尾。");
    } catch (caught) {
      if (alive.current) setCommandError(caught);
    } finally {
      mutation.current = false;
      if (alive.current) {
        setBusy(false);
        setRefresh((value) => value + 1);
      }
    }
  }

  async function readEvents() {
    if (eventsBusy) return;
    setEventsBusy(true);
    setEventError(null);
    try {
      const page = await store.run((session) =>
        getAcquisitionEvents(id, events?.next_cursor ?? 0, session),
      );
      if (alive.current)
        setEvents((prior) => ({
          events: [...(prior?.events ?? []), ...page.events],
          next_cursor: page.next_cursor,
        }));
    } catch (caught) {
      if (alive.current) setEventError(caught);
    } finally {
      if (alive.current) setEventsBusy(false);
    }
  }

  const job = data?.job;
  const originalSelected = job ? Boolean(job.confirmation) || data?.candidates.selection?.status === "selected" : false;
  return (
    <section aria-labelledby="acquisition-detail-title">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">OFFICIAL SOURCES</p>
          <h1 id="acquisition-detail-title">
            {job
              ? `${job.issuer_name} ${job.intent.fiscal_year} 年年度报告`
              : "获取进度"}
          </h1>
          {job ? (
            <p className="page-description">
              {MARKET_LABELS[job.intent.issuer.namespace]}{" "}
              {job.intent.issuer.value}
            </p>
          ) : null}
        </div>
        <div className="page-header__actions">
        <Link href="/acquisitions" className="button">返回财报与获取</Link>
        <button
          className="button"
          type="button"
          onClick={() => setRefresh((v) => v + 1)}
        >
          刷新进度
        </button>
        </div>
      </header>
      <AcquisitionError error={error} />
      {!data && !error ? <p role="status">正在读取获取进度…</p> : null}
      {data && job ? (
        <>
          <section className="panel acquisition-progress" aria-label="获取进度">
            <div className="acquisition-status">
              <h2>{acquisitionStatus(job)}</h2>
              <span className="muted">
                {isWaiting(job) || error ? "可手动刷新进度" : "每 2 秒更新进度"}
              </span>
            </div>
            <ol className="acquisition-steps">
              {["查找全文", "下载原件", "解析年报", "核对身份"].map(
                (label, index) => (
                  <li
                    key={label}
                    data-complete={progressStep(job) > index}
                    aria-current={
                      progressStep(job) === index ? "step" : undefined
                    }
                  >
                    <span aria-hidden="true">{index + 1}</span>
                    {label}
                  </li>
                ),
              )}
            </ol>
            <p className="muted">
              信息截止 {formatDateTime(job.intent.as_of)} · 提交于{" "}
              {formatDateTime(job.created_at)}
            </p>
            {originalSelected ? <p><span className="badge badge--ok">已选原件</span>{job.access_granted
              ? <span className="badge badge--ok">已摄取并核对报告身份</span> : null}</p> : null}
            {notice ? <p role="status">{notice}</p> : null}
            <AcquisitionError error={commandError} />
            {pendingCommand ? (
              <div className="acquisition-action">
                <p>操作结果尚未确认。重试会沿用原决定和原请求。</p>
                <button
                  className="button button--primary"
                  disabled={busy}
                  onClick={() => void command(pendingCommand.operation)}
                >
                  重试同一操作
                </button>
              </div>
            ) : null}
            {job.stage === "paused" &&
            !isTerminal(job) &&
            !job.cancel_requested &&
            !pendingCommand ? (
              <div className="acquisition-action">
                <p>
                  {job.reason === "ingest_failed"
                    ? "原件已下载，解析未成功。重试会保留原作业并创建后继尝试，无需再次下载。"
                    : "来源当前不可用。请在管理员恢复来源后继续，原范围和已用额度会保留。"}
                </p>
                <button
                  className="button button--primary"
                  disabled={busy}
                  onClick={() => void command("resume")}
                >
                  {job.reason === "ingest_failed" ? "重新解析原件" : "继续获取"}
                </button>
              </div>
            ) : null}
            {!isTerminal(job) && !job.cancel_requested && !pendingCommand ? (
              <details className="acquisition-cancel">
                <summary>取消获取</summary>
                <p>停止后续处理；已发生的请求与用量会保留。</p>
                <button
                  type="button"
                  className="button"
                  disabled={busy}
                  onClick={() => void cancel()}
                >
                  确认取消获取
                </button>
              </details>
            ) : null}
          </section>
          {job.stage === "awaiting_confirmation" ? (
            <section
              className="panel acquisition-confirmation"
              aria-labelledby="candidate-title"
            >
              <h2 id="candidate-title">核对年报版本</h2>
              {canConfirm(job, data.candidates) ? (
                <form onSubmit={confirm}>
                  <p>
                    找到多份合格全文。请核对披露日期和标题，选择本次使用的版本。
                  </p>
                  <fieldset
                    className="acquisition-candidates"
                    disabled={busy || pendingCommand !== null}
                  >
                    <legend className="sr-only">选择年报全文</legend>
                    {data.candidates.eligible.map((candidate) => (
                      <div
                        key={`${candidate.candidate_id}:${candidate.source_record_sha256}`}
                      >
                      <label className="input-option">
                        <input
                          type="radio"
                          name="candidate"
                          value={`${candidate.candidate_id}:${candidate.source_record_sha256}`}
                          required
                        />
                        <span className="input-option__body">
                          <strong>{candidate.title}</strong>
                          <span className="muted">
                            披露日期 {candidate.disclosed_at.slice(0, 10)} ·{" "}
                            {candidate.revision_kind === "revised"
                              ? "来源标记为修订版"
                              : "原始披露"} · {candidate.source_id === "cninfo" ? "巨潮资讯" : "来源未标注"}
                          </span>
                        </span>
                      </label>
                      {candidate.source_id === "cninfo" && /^(?:[A-Za-z0-9_-]+\/)+[A-Za-z0-9_.-]+\.pdf$/i.test(candidate.attachment_id) ? (
                        <a className="button button--small" target="_blank" rel="noopener noreferrer"
                          href={`https://static.cninfo.com.cn/${candidate.attachment_id}`}>打开候选原件</a>
                      ) : null}
                      </div>
                    ))}
                  </fieldset>
                  <label className="acquisition-reason">
                    选择依据
                    <textarea
                      name="reason"
                      required
                      minLength={3}
                      maxLength={2000}
                      disabled={busy || pendingCommand !== null}
                      placeholder="说明采用该版本的依据"
                    />
                  </label>
                  <button
                    className="button button--primary"
                    disabled={busy || pendingCommand !== null}
                    type="submit"
                  >
                    确认版本并继续
                  </button>
                </form>
              ) : (
                <>
                  <p>当前证据还不足以继续，不能直接确认放行。</p>
                  <p className="muted">
                    {data.candidates.selection?.reason ??
                      "需要核对原件内容与获取范围。"}
                  </p>
                  <p>
                    请联系管理员核对来源记录；检索缺页、同日时点不足或正文身份冲突需要先解决。
                  </p>
                </>
              )}
            </section>
          ) : null}
          {job.access_granted ? (
            <section
              className="panel acquisition-result"
              aria-labelledby="result-title"
            >
              <h2 id="result-title">
                {job.consumption_allowed
                  ? "原件已可用"
                  : "原件已保留，来源暂不可用"}
              </h2>
              <p>已选原件并完成解析与报告身份核对。本次官方获取只负责摄取原件。</p>
              <p>索引、事实和问答授权请在财报处理页核对。尽调登记请在创建尽调时核对。</p>
              {job.consumption_allowed && job.doc_id ? (
                <div className="actions">
                  <Link className="button" href={`/acquisitions/import?doc=${job.doc_id}`}>核对授权与处理状态</Link>
                  <Link className="button" href="/tasks/new">准备尽调材料</Link>
                </div>
              ) : null}
              {!job.consumption_allowed ? (
                <p role="status">
                  来源恢复前，暂停通过本次获取进行新的消费；原有独立授权不受影响。
                </p>
              ) : null}
              <details>
                <summary>查看来源核对记录</summary>
                <dl className="kv">
                  <div className="kv__item">
                    <dt>文档标识</dt>
                    <dd>{job.doc_id}</dd>
                  </div>
                  <div className="kv__item">
                    <dt>核对状态</dt>
                    <dd>
                      {job.binding_status === "content_verified"
                        ? "报告身份已核对"
                        : "等待核对"}
                    </dd>
                  </div>
                  <div className="kv__item">
                    <dt>确认依据</dt>
                    <dd>
                      {job.confirmation?.reason ?? "完整检索中的合格全文"}
                    </dd>
                  </div>
                </dl>
              </details>
            </section>
          ) : null}
          {job.run_status === "failed" || job.stage === "not_found" ? (
            <div className="status status--warning" role="status">
              <p className="status__title">{acquisitionStatus(job)}</p>
              <p>
                请核对公司代码、报告财年和截止时间。原任务记录与已用额度会保留。
              </p>
              {job.reason ? (
                <details>
                  <summary>查看原因</summary>
                  <p>{job.reason}</p>
                </details>
              ) : null}
            </div>
          ) : null}
          <details className="acquisition-records">
            <summary>处理记录</summary>
            <p className="muted">
              来源事件按发生顺序保留，可继续读取后续记录。
            </p>
            <button
              type="button"
              className="button"
              disabled={eventsBusy}
              onClick={() => void readEvents()}
            >
              {eventsBusy
                ? "正在读取…"
                : events
                  ? "读取后续记录"
                  : "读取处理记录"}
            </button>
            <AcquisitionError error={eventError} />
            {events ? (
              <ol className="acquisition-event-list">
                {events.events.map((event) => (
                  <li key={event.event_id}>
                    <time>{formatDateTime(event.created_at)}</time>
                    <span>
                      {event.event_type.startsWith("acquisition_")
                        ? "获取状态更新"
                        : event.event_type === "run_succeeded"
                          ? "任务完成"
                          : event.event_type === "run_canceled"
                            ? "任务已取消"
                            : "处理步骤更新"}
                    </span>
                    <details>
                      <summary>记录详情</summary>
                      <pre>{JSON.stringify(event.data, null, 2)}</pre>
                    </details>
                  </li>
                ))}
              </ol>
            ) : null}
          </details>
        </>
      ) : null}
    </section>
  );
}
