# 真实报告人工审阅准备证据

本目录保留准备快照，并追加本人实际签核的只读回收证明。`decision-status-001.json` 仍为准备时版本 0；后继 `decision-status-002.json` 和 `human-decision-proof.json` 回收本人 approve、版本 1。数据库中不可变决定、请求摘要及报告字节绑定已核对；理由仅公开摘要与字节数，不代写或复制理由正文。

`review-metadata.json` 绑定真实来源、八阶段发布后的 run/artifact、完整规范字节摘要、受限主体与报告授权；`http-proof.json` 是实际回环 HTTP 的 11 项检查及 2 项数据库权限检查；`browser-proof.json` 是可见 Chrome 完整载入后的逐对象比对及零签核提交证明。`local-environment-proof.json` 是实际监听及工作目录 ACL 观察。`decision-status-001.json` 为准备后只读回收，签核版本 0。

`reused-candidate-status.json` 来自本轮对既有冻结候选的独立 status 复核；755 项是前阶段工程结果，本轮没有重跑，不与 HTTP 检查相加。运行时应用与注册脚本未修改，未新建统一候选。本地审阅账户是 WYH\wyh30，不冒充前阶段双身份工程账户，审阅服务不属于生产部署。

复跑脚本先复制到新的 `backend/var/p6-human-review-20261023-随机标识/`，按私有工作目录同等 ACL（仅本人和 SYSTEM）保护后，从仓库根以 `backend/.venv/Scripts/python.exe` 执行。不要在本公开目录初始化凭据或运行服务。`prepare_review.py` 校验既有来源摘要、新建自己拥有的 schema/三个受限角色，真实八阶段发布并只授予 read/signoff；成功后保留数据库供人审阅，失败时仅清理自己的随机作用域。不得用 Python -O 跳过探针断言。`finalize_lock_privilege.py` 是本轮补齐 INSERT ON CONFLICT 加锁权限的独立记录；最终准备脚本已包含该权限。

`serve_review.py` 复用现有应用生命周期、治理运行时、报告处理函数、认证/同源检查和响应信封，仅注册三个必要路由；后台 worker、Redis、外部模型凭据和自动过期扫描关闭。用隐藏进程运行，日志留私有目录。`verify_review.py` 实跑读取/拒绝检查；其签核 POST 仅携带无效令牌。`open_review.cjs` 打开独立可见 Chrome，只载入报告，不点击任何决定按钮，令牌不写 URL、浏览器存储或日志。`inspect_review.py` 只读回收状态与绑定摘要，永不代签。探针按现有脚本方式延后导入并输出 CLI 结果；assert 用作验收断言，动态 SQL 的表/列名来自固定清单或受限随机作用域。整理后的 Python 复跑脚本已格式检查，非产品运行时源码。

成功后私有目录保留 `private.json`（作用域数据库密码、随机令牌）、报告字节、SQLite 和 Chrome profile；公开目录只按白名单封存元数据与代码。原始失败尝试不覆盖，见 `private-attempt-digests.json`，未计入通过。公开逐文件摘要见 `SHA256SUMS.json`。本人随后在页面作出内容 approve，助手只读回收；本轮未执行导出、外发、删除或付费调用。`verify_human_decision.py` 复核请求摘要、报告字节和审计事件，链内 3 个事件一致；由于本轮没有独立锚点，状态是 internal_only，不能声称完整防篡改通过。`draft_export_intent.py` 通过真实工具输入模型生成下一步 L2 草案（next-export-draft.json），只提出本机逻辑目标，不提交请求、不授予权限、不代作动作审批。
