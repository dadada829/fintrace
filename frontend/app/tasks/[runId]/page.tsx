import { TaskRun } from "@/features/tasks/TaskRun";

export default async function TaskDetailPage({ params }: { params: Promise<{ runId: string }> }) {
  return <TaskRun runId={(await params).runId} />;
}
