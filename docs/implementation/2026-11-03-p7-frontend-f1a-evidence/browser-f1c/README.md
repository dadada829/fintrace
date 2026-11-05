# F1c 证据索引与候选说明

- 浏览器：Chrome 156.0.8078.74 headless。
- 最终候选：2026-11-04 的 `PdfSourceViewer` cropbox 契约、显式返回目标、来源身份核对、认证 Range；入口为 `scripts/p7_same_origin_proxy.py`（3000）→ Next（3001）/ FastAPI（8000）。
- 本目录中的 `browser-check-f1c.json`（30/30）与 `before-*.png` 是**修复前历史候选**，只用于对照，不并入最终成绩。
- 最终成绩：
  - `browser-check-real.json`：真实 CRWD 32/32。
  - `geometry/browser-check-geometry.json`：合成几何 72/72（四种旋转、非零不对称 CropBox、三种视口、两种缩放、页级回退、Range）。
  - `browser-check-source-identity.json`：PDF/HTML 身份不一致拦截 2/2。
- 复跑脚本：
  - `scripts/p7_f1c_real_check.mjs`
  - `scripts/p7_f1c_geometry_check.mjs`
  - `scripts/p7_source_consistency_check.mjs`
- 合成夹具：`scripts/p7_f1c_geometry_fixture.py`；记录：`backend/var/f1c-geometry/manifest.json`（被忽略，不进入仓库）。
- 不把合成几何夹具的成绩写成真实 CRWD 旋转链路；真实 CRWD 页面 rotation=0、CropBox 原点为 0。
