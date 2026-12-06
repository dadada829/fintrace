import type { Metadata } from "next";

import { AnswerWorkspace } from "@/features/ask/AnswerWorkspace";

export const metadata: Metadata = { title: "财报问答 · FinTrace" };

export default async function AskPage({ searchParams }: { searchParams: Promise<{ doc?: string }> }) {
  return <AnswerWorkspace requestedDoc={(await searchParams).doc} preferencesEnabled={process.env.FINTRACE_ASK_MEMORY_PREFERENCES === "1"} />;
}
