# P6 当前候选 Windows 实测

[最终结果](results.json)与[实施记录](../../implementation/2026-10-21-p6-windows-candidate.md)。evidence/ 是统一入口从实际自有目录登记的 11 个公开白名单文件，receipt.json 逐项绑定原始摘要；与原目录逐字核对。私钥、client.json、private/state.json 和任何数据库凭据不归档。签名/身份/源码/nonce 已由正式入口重新校验。

candidate.json/sha256 与上轮相同；source-verification.json 引用并核验已封存的 960 项源码绑定，代码仍为 1b15991。candidate-status.json 是本轮登记后的快照：Windows 已通过；外部门仅剩独立延迟，其余八个 pytest 分组未在这个候选下跑完。原浏览器/302 分组回执继续有效，4,833 单元是上一轮成绩，本轮未重复执行。

previous/ 保留认证等待超时清理和首次 UTF-8/native CP936 解码失败。当前 windows-controller.json 保留控制器登记步骤缺 scripts 搜索路径的失败；随后 windows-registration.log 为使用模块入口成功补办登记。最终应用退出码 0、两次 complete 和公开签名才是有效测量结果，控制器中间错误不加入 20 权限分母。

locale_probe.py、locale-before/during/restored.json 记录实际账户命令输出：whoami /groups 原始输出不符合 UTF-8、符合 CP936。仅在该应用探针进程临时使用 PYTHONUTF8=0，结束后还原原值，未改系统代码页/机器策略。application-command.txt 与 application-submit.json 是真正登录终端执行的命令/提交回执，不含口令。runtime-environment.json 与应用回执分别记录两个解释器和实际导入库版本；同代码候选不等于同平台运行环境。

复跑时须创建新的自有目录/数据库角色；原数据库已清理，不伪造事后数据库快照。仓库根目录使用 python -m scripts.p6_unified_acceptance ... 登记/查询，确保模块可导入。应用仍从实际工程账户运行部署后的探针；在本机 CP936 控制台按 application-command.txt 仅对子进程选择本地编码，再由锚定账户执行 finish。两个验签完成后登记并 cleanup。该流程只操作新目录和自有随机角色/schema，不能拿旧目录复签冒充新测量。

SHA256SUMS.json 校验除自身外的封存原字节；控制台如为 UTF-16 则保留原编码，敏感 URI 如需遮盖按 redactions.json 留存原摘要。本轮未修改冻结源码、未付费调用模型、未启用生产、未 push。
