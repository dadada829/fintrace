import { RUN_STATUS_LABELS } from "@/lib/ui/labels";

/** 任务状态徽章；文案只来自服务端状态值，不使用本地推断。 */
export function RunStatusBadge({ status }: { status: string }) {
  const label = (RUN_STATUS_LABELS as Record<string, string>)[status] ?? status;
  return <span className={`badge badge--${status}`}>{label}</span>;
}
