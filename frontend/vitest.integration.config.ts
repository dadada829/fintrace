import path from "node:path";
import { defineConfig } from "vitest/config";

/** 真实 API 集成检查：只在显式提供隔离环境 manifest 时运行，不进入默认单元测试。 */
export default defineConfig({
  resolve: { alias: { "@": path.resolve(import.meta.dirname) } },
  test: {
    include: ["tests/integration/**/*.test.ts"],
    environment: "node",
    testTimeout: 30_000,
    fileParallelism: false,
  },
});
