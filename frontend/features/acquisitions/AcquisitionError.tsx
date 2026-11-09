import { ApiError } from "@/lib/api/errors";

export function AcquisitionError({ error }: { error: unknown }) {
  if (!error) return null;
  const api = error instanceof ApiError ? error : null;
  const title =
    api?.kind === "not_enabled"
      ? "年报获取尚未启用"
      : api?.kind === "forbidden"
        ? "当前身份未开通此操作"
        : api?.kind === "not_found"
          ? "任务不存在或无权访问"
          : api?.kind === "conflict"
            ? "任务状态已变化"
            : "暂时无法完成操作";
  return (
    <div className="status status--warning" role="alert">
      <p className="status__title">{title}</p>
      <p className="status__description">
        {api?.kind === "not_enabled"
          ? "请联系管理员启用年报来源与获取权限。"
          : (api?.message ?? "请刷新页面后重试。")}
      </p>
      {api?.traceId ? (
        <details>
          <summary>错误详情</summary>
          <code>{api.traceId}</code>
        </details>
      ) : null}
    </div>
  );
}
