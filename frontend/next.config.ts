import type { NextConfig } from "next";

/**
 * 同源入口：浏览器只访问本站 `/api/v1/*`，由 Next.js 转发到 FastAPI。
 * FastAPI 仍是唯一业务权限执行点；这里不注入令牌、不缓存、不改写正文。
 * 后端地址只在服务端环境变量中配置，不进入浏览器构建产物。
 *
 * 已实测的限制（F0 记录 G-01/G-02/G-03）：Next 外部转发固定改写 Host（changeOrigin），
 * 后端 Origin==Host 校验会拒绝经此入口的同源写请求；默认 30s 转发超时会截断 SSE；
 * 转发响应不附加本文件 headers()。只读页面可用；写命令/SSE 前须冻结同源反向代理方案。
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
    // 注意：headers() 不作用于 rewrites 转发到外部后端的 /api/v1 响应（已实测）；
    // 认证响应的 no-store 需由同源反向代理或后端提供，见 F0 记录缺口 G-02。
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
