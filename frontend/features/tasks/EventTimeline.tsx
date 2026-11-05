import { formatTimestamp } from "@/lib/ui/format";
import { eventTypeLabel } from "@/lib/ui/labels";

import { eventDetail } from "@/lib/tasks/events";
import type { LiveEvent } from "@/lib/tasks/live";

/**
 * 按事件序号展示已应用事件。历史事件带服务端时间；实时事件没有服务端时间，
 * 显示本地接收时间并明确标注，不冒充服务端时间。
 */
export function EventTimeline({
  events,
  watermark,
  historyLimitReached,
}: {
  events: LiveEvent[];
  watermark: number;
  historyLimitReached: boolean;
}) {
  return (
    <section className="panel" aria-labelledby="events-title">
      <h2 id="events-title">事件</h2>
      <p className="muted">
        已应用 {events.length} 条事件，游标 {events.at(-1)?.event_id ?? 0} / 服务端水位{" "}
        {watermark}。
      </p>
      {historyLimitReached ? (
        <p className="notice notice--warning">
          历史事件未完整加载（已达到单次读取上限）；缺失的序号不会显示为已应用。
        </p>
      ) : null}
      {events.length === 0 ? (
        <p className="muted">服务端尚未返回事件。</p>
      ) : (
        <ol className="event-list">
          {events.map((event) => {
            const detail = eventDetail(event);
            return (
              <li className="event" key={event.event_id}>
                <code className="event__id">#{event.event_id}</code>
                <span className="event__type">{eventTypeLabel(event.type)}</span>
                {detail ? <span className="event__detail">{detail}</span> : null}
                <span className="event__time">
                  {event.created_at ? (
                    <time dateTime={event.created_at} data-received-at={event.received_at} title={event.created_at}>
                      {formatTimestamp(event.created_at)}
                    </time>
                  ) : (
                    <span
                      data-received-at={event.received_at}
                      title="服务端 SSE 未携带事件时间；此处为浏览器接收时间"
                    >
                      接收于 {formatTimestamp(event.received_at)}（本地）
                    </span>
                  )}
                </span>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
