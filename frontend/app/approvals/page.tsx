import type { Metadata } from "next";
import { Suspense } from "react";

import { StatusView } from "@/components/StatusView";
import { ApprovalsPage } from "@/features/approvals/ApprovalsPage";

export const metadata: Metadata = { title: "审批与签核 · FinTrace" };

export default function Page() {
  return (
    <Suspense fallback={<StatusView state="loading" />}>
      <ApprovalsPage />
    </Suspense>
  );
}
