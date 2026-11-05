"use client";

import { useParams } from "next/navigation";

import { StatusView } from "@/components/StatusView";
import { ReplayPage } from "@/features/replay/ReplayPage";

export default function Page() {
  const params = useParams();
  const runId = typeof params.runId === "string" ? params.runId : null;
  if (!runId) {
    return (
      <div className="replay-page">
        <StatusView state="invalid_request" detail="URL 缺少或无法解析任务标识。" />
      </div>
    );
  }
  return <ReplayPage runId={runId} />;
}
