import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { ApiError, type ApiErrorKind } from "@/lib/api/errors";
import { formatTimestamp, groupDecimal } from "@/lib/ui/format";
import { STATE_SPECS, stateForError } from "@/lib/ui/states";

describe("状态规范", () => {
  const kinds: ApiErrorKind[] = [
    "unauthorized",
    "forbidden",
    "not_found",
    "validation",
    "conflict",
    "not_enabled",
    "unavailable",
    "network",
    "incompatible",
  ];

  it("每类服务错误都映射到有文字标签的状态，且都不是“无可见记录”", () => {
    for (const kind of kinds) {
      const state = stateForError(new ApiError({ kind, message: "x" }));
      expect(state).not.toBeNull();
      expect(state).not.toBe("empty");
      expect(STATE_SPECS[state!].title.length).toBeGreaterThan(0);
      expect(STATE_SPECS[state!].role).toBe("alert");
    }
  });

  it("主动中止不渲染任何状态", () => {
    expect(stateForError(new ApiError({ kind: "aborted", message: "x" }))).toBeNull();
  });

  it("404 文案不区分不存在与无权访问", () => {
    expect(STATE_SPECS.not_found.title).toBe("不存在或无权访问");
  });
});

describe("展示格式化保真", () => {
  it("十进制字符串分组不经过 Number，不丢精度", () => {
    expect(groupDecimal("12345678901234567890.123456789")).toBe(
      "12,345,678,901,234,567,890.123456789",
    );
    expect(groupDecimal("-1000")).toBe("-1,000");
    expect(groupDecimal("1e5")).toBe("1e5");
  });

  it("无法解析的时间原样返回", () => {
    expect(formatTimestamp("not-a-time")).toBe("not-a-time");
  });
});

describe("令牌不落持久化存储（源码扫描）", () => {
  const root = path.resolve(import.meta.dirname, "..");
  const files: string[] = [];
  const walk = (dir: string) => {
    for (const name of readdirSync(dir)) {
      if ([".next", "node_modules", "tests", "contracts"].includes(name)) continue;
      const full = path.join(dir, name);
      if (statSync(full).isDirectory()) walk(full);
      else if (/\.(ts|tsx)$/.test(name)) files.push(full);
    }
  };
  walk(root);

  it("源码不使用 Web Storage / Cookie / 令牌查询参数", () => {
    expect(files.length).toBeGreaterThan(5);
    for (const file of files) {
      const text = readFileSync(file, "utf-8");
      expect(text, file).not.toMatch(/localStorage|sessionStorage|document\.cookie/);
      expect(text, file).not.toMatch(/[?&](token|access_token)=/);
    }
  });
});
