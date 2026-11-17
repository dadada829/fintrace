import { describe, expect, it, vi } from "vitest";

import {
  createPreparation, preparationOptions, preparationSchema,
} from "@/lib/api/preparations";

const TOKEN = "governance-token-for-preparation-contract-00001";
const ID = "a91c0b3d-3065-4e6e-90b5-8c852a1a57c3";
const SHA = "a".repeat(64);

function respond(data: unknown) {
  return vi.fn(async () => new Response(JSON.stringify({
    code: "OK", message: "ok", data, trace_id: null,
  }), { status: 200 }));
}

describe("公司准备 API", () => {
  it("生产默认关闭时接受空选项并使用治理 Bearer 身份", async () => {
    const fetchImpl = respond({ modes: [], companies: [] });
    expect(await preparationOptions({ token: TOKEN, fetchImpl })).toEqual({ modes: [], companies: [] });
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/p7/preparation-options");
    expect(new Headers(init.headers).get("authorization")).toBe(`Bearer ${TOKEN}`);
    expect(init.credentials).toBe("omit");
  });

  it("重复创建使用稳定 request_id 和固定财务模式", async () => {
    const fetchImpl = respond({
      preparation_id: ID, status: "pending", revision: 1, checkpoint: "accepted",
      mode: "financial-six-checks-v1", fiscal_year: 2025, as_of: "2026-11-16T00:00:00Z",
      revision_sha256: SHA, coverage: null, gaps: [], candidates: [], sources: [],
      input_sha256: null, authorization: null, authorization_required: false,
    });
    const result = await createPreparation({ request_id: ID, issuer: "sec-cik:320193",
      fiscal_year: 2025, mode: "financial-six-checks-v1" }, { token: TOKEN, fetchImpl });
    expect(result.preparation_id).toBe(ID);
    const [url, init] = fetchImpl.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/v1/p7/preparations");
    expect(JSON.parse(String(init.body))).toMatchObject({ request_id: ID, fiscal_year: 2025,
      mode: "financial-six-checks-v1" });
  });

  it("不接受未评估规则伪装成已交付结果", () => {
    const base = {
      preparation_id: ID, status: "ready", revision: 2, checkpoint: "registered",
      mode: "financial-six-checks-v1", fiscal_year: 2025, as_of: "2026-11-16T00:00:00Z",
      revision_sha256: SHA, gaps: [], candidates: [], sources: [], input_sha256: SHA,
      authorization: null, authorization_required: true,
    };
    const malformed = { ...base, coverage: { required: [], other_results: [], input_gaps: [], deliverable: true } };
    expect(preparationSchema.safeParse(malformed).success).toBe(false);
    const badResult = { ...malformed, coverage: { ...malformed.coverage,
      required: [{ code: "R01", title: "资产负债权益", period_end: "2025-12-31",
        deliverable: true, reason: null, result: { code: "R01", outcome: "unassessed",
          reason: "missing_input", explanation: "缺输入", period: { kind: "point_in_time", start: null, end: "2025-12-31" } } }],
    } };
    expect(preparationSchema.safeParse(badResult).success).toBe(false);
  });
});
