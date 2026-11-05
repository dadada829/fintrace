import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const config = [
  ...nextVitals,
  ...nextTs,
  {
    ignores: [".next/**", "node_modules/**", "next-env.d.ts"],
  },
  {
    rules: {
      // 令牌只在内存：禁止前端代码触碰持久化存储（方案 §6.1）。
      "no-restricted-globals": [
        "error",
        { name: "localStorage", message: "令牌与业务数据不得进入 localStorage" },
        { name: "sessionStorage", message: "令牌与业务数据不得进入 sessionStorage" },
      ],
      "no-restricted-properties": [
        "error",
        { object: "window", property: "localStorage", message: "禁止持久化存储" },
        { object: "window", property: "sessionStorage", message: "禁止持久化存储" },
        { object: "document", property: "cookie", message: "令牌不得写入 Cookie" },
      ],
    },
  },
];

export default config;
