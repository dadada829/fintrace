import type { RunSnapshot } from "@/lib/api/schemas";

const DIMENSIONS: { key: string; label: string }[] = [
  { key: "tokens", label: "模型用量（tokens）" },
  { key: "tool_calls", label: "调用次数" },
  { key: "replans", label: "分析调整次数" },
];

interface DimensionSnapshot {
  limit?: string;
  spent?: string;
  reserved?: string;
  released?: string;
  available?: string;
}

function dimensionSnapshot(
  value: Record<string, unknown>,
  dimension: string,
): DimensionSnapshot | null {
  const entry = value[dimension];
  if (!entry || typeof entry !== "object") return null;
  const record = entry as Record<string, unknown>;
  const read = (key: string): string | undefined =>
    typeof record[key] === "string" ? (record[key] as string) : undefined;
  return {
    limit: read("limit"),
    spent: read("spent"),
    reserved: read("reserved"),
    released: read("released"),
    available: read("available"),
  };
}

function limitText(value: Record<string, unknown>, dimension: string): string {
  const raw = value[dimension];
  if (typeof raw === "string") return raw;
  if (typeof raw === "number") return String(raw);
  return "—";
}

/**
 * 预算上限与服务端快照。全部使用服务端十进制字符串，页面不做比例换算或
 * 推算，避免把动态步骤包装成确定进度。
 */
export function BudgetPanel({ snapshot }: { snapshot: RunSnapshot }) {
  return (
    <section className="panel" aria-labelledby="budget-title">
      <h2 id="budget-title">预算与消耗</h2>
      <div className="table-scroll" role="region" aria-label="预算与消耗" tabIndex={0}>
        <table className="table">
          <caption className="visually-hidden">服务端返回的预算上限与当前快照</caption>
          <thead>
            <tr>
              <th scope="col">维度</th>
              <th scope="col">上限</th>
              <th scope="col">已用</th>
              <th scope="col">预留</th>
              <th scope="col">可用</th>
            </tr>
          </thead>
          <tbody>
            {DIMENSIONS.map(({ key, label }) => {
              const current = dimensionSnapshot(snapshot.budget_snapshot, key);
              return (
                <tr key={key}>
                  <th scope="row" className="nowrap">
                    {label}
                  </th>
                  <td className="num">{limitText(snapshot.budget_limits, key)}</td>
                  <td className="num">{current?.spent ?? "—"}</td>
                  <td className="num">{current?.reserved ?? "—"}</td>
                  <td className="num">{current?.available ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="muted">
        此处展示实际用量与额度，不代表金额费用或分析完成比例。未提供的数据以“—”显示。
      </p>
    </section>
  );
}
