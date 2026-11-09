"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import {
  createAcquisition,
  listAcquisitions,
  type Acquisition,
  type AcquisitionInput,
} from "@/lib/api/acquisitions";
import { ApiError } from "@/lib/api/errors";
import { useSessionStore } from "@/lib/auth/session";
import { formatDateTime } from "@/lib/ui/format";
import { AcquisitionError } from "./AcquisitionError";
import { MARKET_LABELS, acquisitionStatus } from "./model";

export function AcquisitionsPage() {
  const store = useSessionStore();
  const router = useRouter();
  const [items, setItems] = useState<Acquisition[] | null>(null);
  const [listError, setListError] = useState<unknown>(null);
  const [submitError, setSubmitError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const pending = useRef<AcquisitionInput | null>(null);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    store
      .run((session) => listAcquisitions(session), controller.signal)
      .then((page) => {
        setItems(page.acquisitions);
        setListError(null);
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setListError(error);
      });
    return () => controller.abort();
  }, [store, refresh]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = new FormData(event.currentTarget);
    if (!pending.current) {
      const cutoff = String(form.get("cutoff") ?? "");
      pending.current = {
        request_id: crypto.randomUUID(),
        issuer: {
          namespace: String(
            form.get("market"),
          ) as AcquisitionInput["issuer"]["namespace"],
          value: String(form.get("code")),
        },
        fiscal_year: Number(form.get("year")),
        ...(cutoff ? { as_of: new Date(cutoff).toISOString() } : {}),
      };
    }
    setBusy(true);
    setSubmitError(null);
    try {
      const job = await store.run((session) =>
        createAcquisition(pending.current!, session),
      );
      if (alive.current) router.push(`/acquisitions/${job.acquisition_id}`);
    } catch (error) {
      if (!alive.current) return;
      if (
        error instanceof ApiError &&
        [
          "validation",
          "conflict",
          "forbidden",
          "not_found",
          "not_enabled",
        ].includes(error.kind)
      ) {
        pending.current = null;
        setRetry(false);
      } else setRetry(true);
      setSubmitError(error);
    } finally {
      if (alive.current) setBusy(false);
    }
  }

  return (
    <section aria-labelledby="acquisition-title">
      <header className="page-header">
        <div>
          <h1 id="acquisition-title">年报获取</h1>
          <p className="page-description">
            从官方公告取得年报全文，核对公司与财年，保留来源记录。
          </p>
        </div>
      </header>
      <section
        className="panel acquisition-create"
        aria-labelledby="create-title"
      >
        <h2 id="create-title">获取一份年报</h2>
        <p className="muted">
          使用六位股票代码定位公司。当前来源处于开发验收阶段。
        </p>
        <form onSubmit={submit}>
          <fieldset className="acquisition-fields" disabled={busy || retry}>
            <legend className="sr-only">年报范围</legend>
            <label>
              上市市场
              <select name="market" defaultValue="cn-sse">
                {Object.entries(MARKET_LABELS).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              股票代码
              <input
                name="code"
                inputMode="numeric"
                pattern="[0-9]{6}"
                maxLength={6}
                placeholder="例如 600519"
                required
                autoComplete="off"
                title="请输入六位股票代码"
              />
            </label>
            <label>
              报告财年
              <input
                name="year"
                type="number"
                min={1990}
                max={2100}
                defaultValue={2025}
                required
              />
            </label>
          </fieldset>
          <details className="acquisition-cutoff">
            <summary>指定信息截止时间（可选）</summary>
            <label>
              截止时间
              <input
                name="cutoff"
                type="datetime-local"
                disabled={busy || retry}
              />
            </label>
            <p className="muted">
              默认以提交时点为准；只选择截止时点前有可得证据的版本。
            </p>
          </details>
          <AcquisitionError error={submitError} />
          {retry ? (
            <p role="status">
              提交结果尚未确认。重试会沿用同一请求，不会另建获取任务。
            </p>
          ) : null}
          <button
            className="button button--primary"
            disabled={busy}
            type="submit"
          >
            {busy ? "正在提交…" : retry ? "重试同一请求" : "获取年报"}
          </button>
        </form>
      </section>
      <section aria-labelledby="recent-title">
        <div className="page-header">
          <div>
            <h2 id="recent-title">最近获取</h2>
            <p className="muted">显示当前身份最近的 50 个任务。</p>
          </div>
          <button
            type="button"
            className="button"
            onClick={() => setRefresh((value) => value + 1)}
          >
            刷新列表
          </button>
        </div>
        <AcquisitionError error={listError} />
        {items === null && !listError ? (
          <p role="status">正在读取获取记录…</p>
        ) : null}
        {items?.length === 0 && !listError ? (
          <div className="acquisition-empty">
            <h3>还没有获取记录</h3>
            <p>填入公司代码和报告财年，开始获取第一份年报。</p>
          </div>
        ) : null}
        {items && items.length > 0 ? (
          <ul className="acquisition-list">
            {items.map((job) => (
              <li key={job.acquisition_id}>
                <div>
                  <Link
                    href={`/acquisitions/${job.acquisition_id}`}
                    className="acquisition-name"
                  >
                    {job.issuer_name} · {job.intent.fiscal_year} 年年度报告
                  </Link>
                  <p className="muted">
                    {job.intent.issuer.value}{" "}
                    <span>{formatDateTime(job.created_at)}</span>
                  </p>
                </div>
                <span className={`badge badge--${job.run_status}`}>
                  {acquisitionStatus(job)}
                </span>
              </li>
            ))}
          </ul>
        ) : null}
      </section>
    </section>
  );
}
