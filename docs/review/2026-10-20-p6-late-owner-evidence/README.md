# P6 存活旧 owner 迟发原始证据

最终结果与边界见[实现记录](../../implementation/2026-10-20-p6-late-owner.md)。`candidate.json` 绑定四个源文件和依赖；`source/` 保留对应源码。`results.json` 指定十四项有效 JUnit 来源，`probe-v4/`、`remaining-v1/`、`remaining-v2/` 保存实际逐案事件、PID、指纹、前后 fencing、查询答案及预算。

本轮仅使用受控 P5 输入和独立假 MCP，不计作财务 gold。暂停的是实际独立 worker 主线程和同一事件循环中的 heartbeat；进程存活。每案在本地数据库自然 lease 接管后才释放，业务结果仍由实际 P4/P6 事务处理，不模拟失权异常或重置 lease。诊断包装只记录真实 LeaseLostError。

`probe-v1/v2/v3.*` 和 `remaining-v1.xml` 中失败的 L3 期望是历史夹具修订，不计入最终分母；`probe-v4.xml` 一项、`remaining-v1.xml` 中 import_document 一项及 `remaining-v2.xml` 十二项构成最终 14 项。`unit-v2.xml` 二十项控制边界与 `negative-control.xml` 一项真实 MCP 重复请求对照组成新增 21 项。`unit-hook.xml` 及 `code-commit-hook.log` 是实际强制钩子结果。

在 backend 目录设置 `PYTHONUTF8=1`、`PYTHONPATH` 为仓库根，然后执行：

```powershell
.venv/Scripts/python.exe -m pytest tests/test_p6_late_owner_probe.py
.venv/Scripts/python.exe -m pytest tests/test_p6_late_owner_integration.py -m integration
```

`P6_ACCEPTANCE_EVIDENCE_DIR` 指定逐项 JSON 目录（相对于 backend）。独立 CLI 为 `scripts/p6_late_owner_probe.py`，参数见 `--help`，只接受 P6 随机 schema；它复用原 schema、业务表、审计函数及零模型守卫。`seal.py` 从实际 XML/JSON 去重汇总；SHA256 索引排除自身。费用 ¥0，未启用生产或修改操作系统策略。
