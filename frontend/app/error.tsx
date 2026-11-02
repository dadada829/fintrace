"use client";

import { StatusView } from "@/components/StatusView";

/** 渲染异常的兜底：不展示堆栈与业务正文，提供恢复入口而不是空白页。 */
export default function RouteError({ reset }: { error: Error; reset: () => void }) {
  return (
    <StatusView state="unavailable" detail="页面渲染失败" onRetry={reset} />
  );
}
