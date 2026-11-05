import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api/errors";
import {
  assertSourceBytes,
  assertSourceIdentity,
  sha256Hex,
} from "@/lib/reports/source-identity";

const base = {
  report: {
    source_run_id: "11111111-1111-4111-8111-111111111111",
    report_key: "run/artifact",
    artifact_id: "22222222-2222-4222-8222-222222222222",
    published_sha256: "a".repeat(64),
    bytes_sha256: "b".repeat(64),
  },
  citation: { citation_id: "33333333-3333-4333-8333-333333333333" },
  document: {
    doc_id: "44444444-4444-4444-8444-444444444444",
    file_sha256: "c".repeat(64),
  },
  citationNo: 3,
  source: {
    run_id: "11111111-1111-4111-8111-111111111111",
    report_key: "run/artifact",
    report_artifact_id: "22222222-2222-4222-8222-222222222222",
    report_published_sha256: "a".repeat(64),
    report_bytes_sha256: "b".repeat(64),
    doc_id: "44444444-4444-4444-8444-444444444444",
    file_sha256: "c".repeat(64),
    citation_no: 3,
    citation_id: "33333333-3333-4333-8333-333333333333",
  },
};

describe("来源身份一致性", () => {
  it("逐项一致的同一发布快照通过", () => {
    expect(() => assertSourceIdentity(base)).not.toThrow();
  });

  it.each([
    ["run_id", { run_id: "99999999-9999-4999-8999-999999999999" }],
    ["citation_id", { citation_id: "55555555-5555-4555-8555-555555555555" }],
    ["doc_id", { doc_id: "66666666-6666-4666-8666-666666666666" }],
    ["published_sha256", { report_published_sha256: "d".repeat(64) }],
  ])("字段 %s 不一致时停止混合显示", (_field, patch) => {
    try {
      assertSourceIdentity({ ...base, source: { ...base.source, ...patch } });
      throw new Error("预期失败");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      const apiError = error as ApiError;
      expect(apiError.kind).toBe("conflict");
      expect(apiError.message).toContain("重新加载");
    }
  });

  it("原件字节摘要不符时拒绝显示", async () => {
    const data = new TextEncoder().encode("pdf-bytes").buffer;
    await expect(assertSourceBytes(data, "0".repeat(64))).rejects.toMatchObject({
      kind: "conflict",
    });
    const digest = await sha256Hex(data);
    await expect(assertSourceBytes(data, digest)).resolves.toBeUndefined();
  });
});
