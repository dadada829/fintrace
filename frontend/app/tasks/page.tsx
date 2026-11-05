import type { Metadata } from "next";

import { RunList } from "@/features/tasks/RunList";

export const metadata: Metadata = { title: "任务 · FinTrace" };

export default function TasksPage() {
  return <RunList />;
}
