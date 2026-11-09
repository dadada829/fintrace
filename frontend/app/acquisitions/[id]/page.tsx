import type { Metadata } from "next";
import { AcquisitionDetail } from "@/features/acquisitions/AcquisitionDetail";

export const metadata: Metadata = { title: "获取进度 · FinTrace" };
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <AcquisitionDetail id={id} />;
}
