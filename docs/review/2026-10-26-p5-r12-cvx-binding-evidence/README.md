# Chevron R12 真实来源及回执绑定证据

本批复用冻结 Chevron 原件及专用工程库，只读核对 3 个完整原块、2 个覆盖切片，绑定原有 C4 重大提醒意见。两位实际 Windows 身份各有回查前后环境核验。16 项检查全部通过，Gold 仍为 74；未登记服务端运行资格、未运行规则或报告、未新增数据库写入和模型发送。

- [阶段记录](../../implementation/2026-10-26-p5-r12-chevron-binding.md)、[机器汇总](summary.json)。
- [负责人回查](owner-readback.json)、[工程身份回查](engineering-readback.json)、[工程退出状态](engineering-status.json)保留真实身份、原块、切片及原冻结环境摘要。
- [Disclosure](disclosure.json)、[回执溯源](receipt-provenance.json)区分原业务意见与新增技术补证；回执的资格摘要尚未加入服务端白名单。
- [原时间证据](../2026-10-26-p5-r12-cvx-timing-evidence/README.md)及[原问题范围](../2026-10-26-p5-r12-cvx-timing-evidence/prior-question-scope.json)保持不变，旧未签发状态为当时快照。
- `attempt001/`～`attempt003/` 保留已修正的启动诊断及失败源码，均未写库；不纳入最终脚本 Ruff 检查。新 D 盘探针目录仅补工程账户 Modify 权限，旧执行包文件未覆盖。

在仓库根离线复核当前绑定和最终结果（不连数据库）：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r12-cvx-binding-evidence/record_result.py
```

必要时补跑受影响检查：

```powershell
& backend/.venv/Scripts/python.exe -m pytest docs/review/2026-10-26-p5-r12-cvx-binding-evidence/test_binding.py -q --override-ini addopts=''
```

真实库复核入口为 D 盘冻结工程执行根下本批 `read_source.py --output <新收据路径>`。它强制登记代码根／运行清单／原件／reader，先建事件循环再限制网络仅连接登记数据库；在只读事务中逐字回查，并在前后校验整个原冻结库。凭证始终使用旧 private reader，不打印或提交。`run-engineering.ps1` 只用于已验证且空闲的真实工程会话；本批已成功，无需重送或重做摄取。离线测试的 `--help` 子进程只验证冻结包模块初始化，不访问数据库。
