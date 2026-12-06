import type { Acquisition, Candidates } from "@/lib/api/acquisitions";

const STAGES: Record<string, string> = {
  accepted: "已受理",
  discovery: "检索官方公告",
  selection: "核对全文版本",
  download: "下载原件",
  handoff: "准备解析",
  ingest_wait: "解析年报",
  content_verification: "核对公司与财年",
  completed: "原件已可用",
  awaiting_confirmation: "需要核对",
  paused: "已暂停",
  not_found: "未找到合格年报",
};
export const MARKET_LABELS = {
  "cn-sse": "上海证券交易所",
  "cn-szse": "深圳证券交易所",
  "cn-bse": "北京证券交易所",
};
export function acquisitionStatus(job: Acquisition): string {
  if (job.stage === "not_found") return STAGES.not_found!;
  if (job.run_status === "failed") return "获取失败";
  if (job.run_status === "canceled") return "已取消";
  if (job.cancel_requested) return "正在取消";
  if (job.access_granted && !job.consumption_allowed) return "来源暂不可用";
  return STAGES[job.stage] ?? "状态待识别";
}
export function canConfirm(job: Acquisition, candidates: Candidates): boolean {
  const records = candidates.discovery?.candidates ?? [];
  const hashes = new Map<string, string>();
  for (const c of records) {
    if (
      hashes.has(c.candidate_id) &&
      hashes.get(c.candidate_id) !== c.source_record_sha256
    )
      return false;
    hashes.set(c.candidate_id, c.source_record_sha256);
  }
  return (
    !isTerminal(job) &&
    !job.cancel_requested &&
    !job.binding_status &&
    !job.confirmation &&
    job.stage === "awaiting_confirmation" &&
    candidates.version === job.version &&
    candidates.discovery?.coverage_complete === true &&
    candidates.eligible.length > 1 &&
    candidates.selection?.status === "awaiting_confirmation"
  );
}
export function isTerminal(job: Acquisition): boolean {
  return ["succeeded", "failed", "canceled"].includes(job.run_status);
}
export function isWaiting(job: Acquisition): boolean {
  return (
    isTerminal(job) ||
    job.stage === "awaiting_confirmation" ||
    job.stage === "paused"
  );
}
export function progressStep(job: Acquisition): number {
  if (job.stage === "completed") return 4;
  if (job.stage === "content_verification" || job.binding_status === "rejected")
    return 3;
  if (job.ingest_job_id || job.binding_status === "bytes_verified") return 2;
  if (["download", "handoff"].includes(job.stage)) return 1;
  return 0;
}
