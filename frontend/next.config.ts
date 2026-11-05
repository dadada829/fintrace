import type { NextConfig } from "next";

/**
 * 仅用于本地只读预览：Next rewrites 把 `/api/v1/*` 转发到 FastAPI。
 *
 * 已实测（F0 G-01/G-03）：Next 外部转发固定把 Host 改成后端地址，后端
 * Origin==Host 校验会拒绝同源写请求；默认 30s 转发超时会截断 SSE。
 * 因此创建/取消/恢复/审批与实时 SSE 的生产/验收入口必须使用
 * `scripts/p7_same_origin_proxy.py`（保留 Host、无读超时、认证 JSON no-store）。
 * 本文件不注入令牌、不缓存、不改写正文；后端地址只在服务端环境变量中。
 */
const apiOrigin = process.env.FINTRACE_API_ORIGIN ?? "http://127.0.0.1:8000";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "X-Frame-Options", value: "DENY" },
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'",
  },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  async redirects() {
    // 根路径直接进入任务页；放在路由层，避免被页面内的认证门挡住。
    return [{ source: "/", destination: "/tasks", permanent: false }];
  },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${apiOrigin}/api/v1/:path*` }];
  },
  async headers() {
    // 页面安全头；认证 JSON 的 no-store 由后端中间件与同源代理共同保证。
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
