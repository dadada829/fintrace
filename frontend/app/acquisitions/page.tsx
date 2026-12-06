import type { Metadata } from "next";
import { AcquisitionsPage } from "@/features/acquisitions/AcquisitionsPage";

export const metadata: Metadata = { title: "财报与获取 · FinTrace" };
export default function Page() {
  return <AcquisitionsPage />;
}
