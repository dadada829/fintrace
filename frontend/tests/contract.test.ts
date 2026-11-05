/**
 * 契约测试：前端运行时 schema 与后端 OpenAPI 快照（contracts/p7-openapi.json）逐字段比对。
 * 快照由 scripts/export_p7_openapi.py 从实际 FastAPI 应用生成；后端契约变化时本测试失败，
 * 必须显式更新快照与前端 schema，不能静默漂移。
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";
import type { z } from "zod";

import { MAX_RUN_PAGE_SIZE } from "@/lib/api/runs";
import { CONTRACT_BINDINGS, RUN_READ_SCHEMA } from "@/lib/api/schemas";

interface JsonSchema {
  properties?: Record<string, JsonSchema & { const?: string; default?: unknown }>;
  required?: string[];
  anyOf?: JsonSchema[];
  type?: string;
  maximum?: number;
}

const openapi = JSON.parse(
  readFileSync(path.join(import.meta.dirname, "..", "contracts", "p7-openapi.json"), "utf-8"),
) as {
  paths: Record<string, Record<string, { parameters?: { name: string; in: string; schema: JsonSchema }[] }>>;
  components: { schemas: Record<string, JsonSchema> };
};

function shapeOf(schema: z.ZodType): Record<string, z.ZodType> {
  return (schema as unknown as { shape: Record<string, z.ZodType> }).shape;
}

function nullable(prop: JsonSchema): boolean {
  return Boolean(prop.anyOf?.some((item) => item.type === "null"));
}

describe("前端 schema 与后端 OpenAPI 快照一致", () => {
  for (const binding of CONTRACT_BINDINGS) {
    it(`${binding.component} 字段集合与必填性一致`, () => {
      const component = openapi.components.schemas[binding.component];
      expect(component, `快照缺少组件 ${binding.component}`).toBeDefined();
      const backendFields = Object.keys(component?.properties ?? {}).sort();
      const shape = shapeOf(binding.schema);
      expect(Object.keys(shape).sort()).toEqual(backendFields);

      const required = new Set(component?.required ?? []);
      for (const [name, field] of Object.entries(shape)) {
        const prop = component?.properties?.[name] ?? {};
        const acceptsMissing = field.safeParse(undefined).success;
        const acceptsNull = field.safeParse(null).success;
        // 后端必填字段在前端不能是可缺省的（schema_version 由后端恒定输出，例外检查见下）。
        if (required.has(name)) expect(acceptsMissing, `${name} 应必填`).toBe(false);
        // 后端可为 null 的字段，前端必须接受 null；不可为 null 的字段前端必须拒绝 null。
        expect(acceptsNull, `${name} null 语义`).toBe(nullable(prop));
      }
    });
  }

  it("RunListPage.schema_version 与后端常量一致", () => {
    const prop = openapi.components.schemas.RunListPage?.properties?.schema_version;
    expect(prop?.const ?? prop?.default).toBe(RUN_READ_SCHEMA);
  });

  it("列表端点存在，且前端分页上限不超过服务端上限", () => {
    const get = openapi.paths["/api/v1/p7/runs"]?.get;
    expect(get).toBeDefined();
    const params = Object.fromEntries((get?.parameters ?? []).map((p) => [p.name, p]));
    expect(Object.keys(params).sort()).toEqual(
      ["cursor", "kind", "limit", "report_available", "status"].sort(),
    );
    expect(params.limit?.schema.maximum).toBe(MAX_RUN_PAGE_SIZE);
  });

  it("快照仅含 /api/v1/p7 路径，不暴露其他接口", () => {
    for (const key of Object.keys(openapi.paths)) {
      expect(key.startsWith("/api/v1/p7/")).toBe(true);
    }
  });
});
