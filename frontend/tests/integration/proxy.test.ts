/**
 * F2 同源入口前置：经 scripts/p7_same_origin_proxy.py 的认证写命令与 SSE。
 *
 * 运行：
 *   FINTRACE_DEV_MANIFEST=<manifest> FINTRACE_PROXY_ORIGIN=http://127.0.0.1:3002 \
 *     npx vitest run --config vitest.integration.config.ts tests/integration/proxy.test.ts
 */
import { readFileSync } from "node:fs";

import { beforeAll, describe, expect, it } from "vitest";

interface Manifest {
  principals: Record<string, { token: string }>;
  runs: Record<string, string[]>;
  input_sha256: string;
}

const manifestPath = process.env.FINTRACE_DEV_MANIFEST;
const origin = process.env.FINTRACE_PROXY_ORIGIN ?? "http://127.0.0.1:3002";
let manifest: Manifest;

function token(name: string): string {
  const value = manifest.principals[name]?.token;
  if (!value) throw new Error(`manifest 缺少主体 ${name}`);
  return value;
}

beforeAll(() => {
  if (!manifestPath) throw new Error("需要 FINTRACE_DEV_MANIFEST");
  manifest = JSON.parse(readFileSync(manifestPath, "utf-8")) as Manifest;
});

describe("同源反向代理（F2 前置）", () => {
  it("认证 JSON 带 no-store，Host/Origin 保持浏览器同源", async () => {
    const response = await fetch(`${origin}/api/v1/p7/runs?limit=1`, {
      headers: { Authorization: `Bearer ${token("fe-owner")}` },
    });
    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
  });

  it("创建预算超天花板经代理返回 422，而不是 Origin 403", async () => {
    const response = await fetch(`${origin}/api/v1/p7/runs`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token("fe-owner")}`,
        Origin: origin,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        kind: "due_diligence",
        diligence: {
          input_sha256: manifest.input_sha256,
          create_request_id: crypto.randomUUID(),
        },
        budget_limits: { tokens: "1", tool_calls: "0", replans: "2" },
      }),
    });
    expect(response.status).toBe(422);
    const body = await response.json();
    expect(body.code).toBe("SYS_1001");
    expect(body.details.over_budget.tokens).toEqual({ requested: "1", ceiling: "0" });
  });

  it("取消终态 run 经代理到达后端（409），不是跨来源 403", async () => {
    const runId = manifest.runs["fe-owner"]![0]!;
    const response = await fetch(`${origin}/api/v1/p7/runs/${runId}/cancel`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token("fe-owner")}`, Origin: origin },
    });
    expect(response.status).toBe(409);
  });

  it("恢复终态 run 经代理到达后端（409）", async () => {
    const runId = manifest.runs["fe-owner"]![0]!;
    const response = await fetch(`${origin}/api/v1/p7/runs/${runId}/resume`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token("fe-owner")}`,
        Origin: origin,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ request_id: crypto.randomUUID(), expected_version: 0 }),
    });
    expect(response.status).toBe(409);
  });

  it("跨来源写请求仍由后端拒绝（403）", async () => {
    const runId = manifest.runs["fe-owner"]![0]!;
    const response = await fetch(`${origin}/api/v1/p7/runs/${runId}/cancel`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token("fe-owner")}`,
        Origin: "https://evil.example",
      },
    });
    expect(response.status).toBe(403);
  });

  it("终态 run 的 SSE 经代理追平后以 : terminal 收流", async () => {
    const runId = manifest.runs["fe-owner"]![0]!;
    const response = await fetch(`${origin}/api/v1/p7/runs/${runId}/stream?after=0`, {
      headers: { Authorization: `Bearer ${token("fe-owner")}`, Origin: origin },
    });
    expect(response.status).toBe(200);
    const text = await response.text();
    expect(text).toContain(": terminal");
  });
});
