# P6 浏览器与外部身份候选证据

[精确结果](results.json)与[实施记录](../../implementation/2026-10-21-p6-browser-and-external-evidence.md)。candidate/ 只归档冻结清单、收集身份、分组原始结果、三个浏览器 JSON/截图及已完成登记的外部门公开白名单。Chrome profiles、私钥、client.json、实际令牌和数据库凭据不归档。外部门准备文件不是通过回执；以 candidate-status.json 及 external 结果为本次快照结论。

page-reproduction 是两个确定性产品反例；browser-probe 是最初 Python 夹具误读列表响应的失败，historical-duplicate-cards.png 来自旧页面，保留实际重复卡片。browser-fixed-final 是中间修正夹具的 3 浏览器 + 13 旧单元，不计最终同候选分母。正式同候选结果只取 candidate/ 中最新完整尝试。新增 17 证据单元与 2 页面单元已纳入 302 分组及 4,833 钩子单元，不重复相加。

source-bindings.json 逐项绑定 960 项源码/固定夹具到代码提交；Git 与实际测试的换行差异保留双摘要与 source-eol 原字节。公开 Windows 证据会验证候选指纹/nonce、部署源码、20 权限拒绝、SID/子进程和真实签名；固定历史签名夹具只验证解析契约，不能冒充本轮 OS 实测。两个实际账户使用的解释器/依赖分别记录，不声称全部平台环境一致。

复跑（仓库根目录 PowerShell，本机测试 PG 已配置；模块方式启动确保 scripts 可导入）：

```powershell
$env:PYTHONUTF8='1'
$env:PYTHONPATH=(Get-Location).Path
backend/.venv/Scripts/python.exe -m scripts.p6_unified_acceptance freeze --candidate backend/var/p6-external-next
backend/.venv/Scripts/python.exe -m scripts.p6_unified_acceptance run --candidate backend/var/p6-external-next --group approval_page_browser
backend/.venv/Scripts/python.exe -m scripts.p6_unified_acceptance status --candidate backend/var/p6-external-next
```

浏览器需要 Node 自带 WebSocket 与真实 Chrome，可用 P6_BROWSER_EXECUTABLE 指定浏览器路径；缺失会失败，不会跳过或降级成 DOM 模拟。仅监听 127.0.0.1，使用独立测试 profile，CDP 完成后关闭。页面已有最小 DOM 探针继续作快速回归。

Windows 按原隔离准备工具新建自有 D 盘目录；prepare 增加 --candidate-sha256 和 --candidate-nonce（来自新冻结清单）。在真正工程账户终端执行部署后的 application，锚定身份执行 finish；两次验签完成后用 windows --candidate <目录> --isolation-root <自有目录> 登记，最后 cleanup。不得把密码放入参数。脚本只读取公开白名单，不导入私钥；独立延迟门尚未实现登记时始终 pending，完整治理退出门仍须同候选重跑。

SHA256SUMS.json 校验除自身外的封存原字节。日志/JUnit 中 URI 密码按 redactions.json 遮盖，并保留原件摘要关联。既有 P3 改动不纳入本轮提交。
