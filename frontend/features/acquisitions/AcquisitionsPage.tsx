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
import { SignInForm } from "@/components/SignInForm";
import { ProductAccess, type ProductMaterial } from "@/components/ProductAccess";
import { useSession, useSessionStore } from "@/lib/auth/session";
import { formatDateTime } from "@/lib/ui/format";
import { AcquisitionError } from "./AcquisitionError";
import { MARKET_LABELS, acquisitionStatus } from "./model";

export function AcquisitionsPage() {
  const session = useSession();
  const [official, setOfficial] = useState(false);
  return (
    <section aria-labelledby="acquisition-title">
      <header className="v1-page-header">
        <div>
          <p className="page-kicker">SOURCES</p>
          <h1 id="acquisition-title">财报与获取</h1>
          <p className="page-description">管理 A 股非金融公司年报，查看原件与材料准备状态。</p>
        </div>
        <div className="page-header__actions">
          <Link className="button" href="/acquisitions/import">导入财报</Link>
            <button className="button button--primary" type="button" aria-controls="official-acquisition"
              aria-expanded={official} onClick={() => { setOfficial(true); document.getElementById("official-acquisition")?.scrollIntoView({ block: "nearest" }); }}>获取官方年报</button>
        </div>
      </header>
      <section className="panel filing-list" aria-label="授权财报">
        <ProductAccess>{(documents) => <FilingList documents={documents} />}</ProductAccess>
        <div className="filing-list-foot">
          问答材料按当前产品身份授权显示。<Link href="/acquisitions/import">核对解析、索引、主体和事实</Link>
          {" · "}<Link href="/tasks/new">查看已登记的尽调材料</Link>
        </div>
      </section>
      <section id="official-acquisition" className="panel official-entry" aria-label="获取官方年报">
        <header className="v1-panel-head">
          <div><h2>获取官方年报</h2><p className="muted">独立于问答，按证券市场、代码和财年发起。</p></div>
          <button className="button" type="button" aria-expanded={official} onClick={() => setOfficial(!official)}>
            {official ? "收起获取信息" : "填写获取信息"}
          </button>
        </header>
        {session.signedIn ? <OfficialAcquisitions key={session.epoch} showForm={official} />
          : official || session.notice === "expired" ? <SignInForm /> : null}
        <p className="filing-list-foot">核对候选版本与原件后，按获取进度处理需要确认的事项。</p>
      </section>
    </section>
  );
}

function FilingList({ documents }: { documents: ProductMaterial[] }) {
  const [keyword, setKeyword] = useState("");
  const visible = documents.filter((document) => (document.filename ?? document.doc_id).toLocaleLowerCase().includes(keyword.trim().toLocaleLowerCase()));
  return (
    <>
      <div className="filing-list-head">
        <input type="search" aria-label="搜索文件名" placeholder="搜索已授权文件名" value={keyword} onChange={(event) => setKeyword(event.target.value)} />
        <small className="muted">A 股 · 非金融 · 年报</small>
      </div>
      {visible.length ? (
        <div className="table-scroll" role="region" aria-label="当前授权财报" tabIndex={0}>
          <table className="table">
            <thead><tr><th scope="col">财报</th><th scope="col">财年 / 版本</th><th scope="col">状态</th><th scope="col">操作</th></tr></thead>
            <tbody>{visible.map((file) => (
              <tr key={file.doc_id}>
                <th scope="row"><span className="file-token" aria-hidden="true">{file.filename?.toLowerCase().endsWith(".pdf") ? "PDF" : "年报"}</span>{file.filename ?? "已登记财报"}</th>
                <td><Link href={`/acquisitions/import?doc=${file.doc_id}`}>核对材料</Link></td>
                <td><span className="badge badge--ok">已授权问答</span></td>
                <td className="filing-actions"><Link href={`/ask?doc=${file.doc_id}`}>用它提问</Link>
                  {file.filename?.toLowerCase().endsWith(".pdf") && /^[a-f0-9]{64}$/.test(file.source_sha256 ?? "") ? (
                    <a href={`/api/v1/product-documents/${encodeURIComponent(file.doc_id)}/source-pdf?sha256=${file.source_sha256}`}
                      target="_blank" rel="noopener noreferrer">原件 ↗</a>
                  ) : null}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      ) : <p className="v1-panel-body muted" role="status">{documents.length ? "没有匹配的已授权文件。" : "当前没有已授权财报。"}</p>}
    </>
  );
}

function OfficialAcquisitions({ showForm }: { showForm: boolean }) {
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
    <section aria-label="官方年报获取">
      <section
        className="panel acquisition-create"
        aria-labelledby="create-title"
        hidden={!showForm}
      >
        <h2 id="create-title">获取官方年报</h2>
        <p className="muted">
          使用六位证券代码定位公司。若服务返回多个合格版本，请核对原件后确认。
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
                placeholder="六位证券代码"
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
                placeholder="四位财年"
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
