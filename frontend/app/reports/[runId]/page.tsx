"use client";

/**
 * P7 已发布报告阅读页。
 *
 * 报告端点对“不存在 / 未发布 / 无 read 授权”统一返回 404；当当前身份还有该 run
 * 的查看权时，用 run 快照的 `report.state` 把可区分的状态说明白（未发布 /
 * 未登记读取授权 / 无该报告授权），其余情况保持“不存在或无权访问”。
 */
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { StatusView } from "@/components/StatusView";
import { ReportView } from "@/features/reports/ReportView";
import { SignoffStatus } from "@/features/reports/SignoffStatus";
import { ApiError, isApiError } from "@/lib/api/errors";
import { fetchReport, fetchReportState } from "@/lib/api/reports";
import type { ReportDocument } from "@/lib/api/schemas";
import { useSessionStore } from "@/lib/auth/session";
import { stateForError, type ViewState } from "@/lib/ui/states";

type Load =
  | { phase: "loading" }
  | { phase: "error"; state: ViewState; message: string; traceId: string | null }
  | { phase: "ready"; report: ReportDocument };

function BackLink() {
  return (
    <div className="status__actions">
      <Link className="button" href="/tasks">
        返回任务列表
      </Link>
    </div>
  );
}

export default function ReportPage() {
  const params = useParams();
  const runId = typeof params.runId === "string" ? params.runId : null;
  const store = useSessionStore();
  const [reloadKey, setReloadKey] = useState(0);
  const key = `${runId ?? "invalid"}|${reloadKey}`;
  const [result, setResult] = useState<{ key: string; load: Load } | null>(null);
  const load: Load = result?.key === key ? result.load : { phase: "loading" };
  const setLoad = useCallback((next: Load) => setResult({ key, load: next }), [key]);

  useEffect(() => {
    if (!runId) return;
    const controller = new AbortController();
    store
      .run((session) => fetchReport(runId, session), controller.signal)
      .then((report) => {
        if (controller.signal.aborted) return;
        setLoad({ phase: "ready", report });
      })
      .catch(async (error: unknown) => {
        if (controller.signal.aborted) return;
        const apiError = isApiError(error)
          ? error
          : new ApiError({ kind: "unavailable", message: "加载报告时发生未知错误" });
        let state: ViewState = stateForError(apiError) ?? "unavailable";
        let message = apiError.message;

        if (apiError.kind === "not_found") {
          try {
            const access = await store.run(
              (session) => fetchReportState(runId, session),
              controller.signal,
            );
            if (controller.signal.aborted) return;
            if (access.readAccess === "granted") {
              state = "forbidden";
              message = "报告授权已变化，当前请求未能读取正文，请重新加载。";
            } else if (access.readAccess === "not_published") {
              state = "not_published";
              message = "该任务尚未发布报告。";
            } else if (access.readAccess === "unregistered") {
              state = "forbidden";
              message = "报告已发布，但尚未登记不可变读取身份。";
            } else if (access.readAccess === "never_granted") {
              state = "forbidden";
              message = "报告已发布，但当前身份尚无读取授权。";
            } else {
              state = "forbidden";
              message = "当前身份的读取授权已失效或被撤销。";
            }
          } catch {
            // 快照也不可读时保持后端统一的 404 语义，不推断资源是否存在。
          }
        }

        if (!controller.signal.aborted) {
          setLoad({ phase: "error", state, message, traceId: apiError.traceId });
        }
      });
    return () => controller.abort();
  }, [runId, key, store, setLoad]);

  const retry = useCallback(() => setReloadKey((value) => value + 1), []);

  if (!runId) {
    return (
      <div className="report">
        <StatusView state="invalid_request" detail="URL 缺少或无法解析 run ID。">
          <BackLink />
        </StatusView>
      </div>
    );
  }

  if (load.phase === "loading") {
    return (
      <div className="report">
        <StatusView state="loading" />
      </div>
    );
  }

  if (load.phase === "error") {
    return (
      <div className="report">
        <nav className="breadcrumb" aria-label="位置">
          <Link href="/tasks">任务</Link>
          <span aria-hidden="true">/</span>
          <Link href={`/tasks/${runId}`}>任务详情</Link>
          <span aria-hidden="true">/</span>
          <span>报告</span>
        </nav>
        <StatusView
          state={load.state}
          detail={load.message}
          traceId={load.traceId}
        >
          <div className="status__actions">
            <Link className="button" href="/tasks">
              返回任务列表
            </Link>
            <button type="button" className="button" onClick={retry}>
              重试
            </button>
          </div>
        </StatusView>
      </div>
    );
  }

  return (
    <div className="report">
      <nav className="breadcrumb" aria-label="位置">
        <Link href="/tasks">任务</Link>
        <span aria-hidden="true">/</span>
        <Link href={`/tasks/${runId}`}>任务详情</Link>
        <span aria-hidden="true">/</span>
        <span>报告</span>
      </nav>
      <article aria-labelledby="report-title">
        <ReportView report={load.report} />
      </article>
      <SignoffStatus runId={runId} />
    </div>
  );
}
