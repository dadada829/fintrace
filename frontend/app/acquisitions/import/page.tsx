import type { Metadata } from "next";
import { ImportPage } from "@/features/acquisitions/ImportPage";

export const metadata: Metadata = { title: "导入财报 · FinTrace" };

export default async function Page({ searchParams }: { searchParams: Promise<{ doc?: string }> }) {
  return <ImportPage requestedDoc={(await searchParams).doc} />;
}
