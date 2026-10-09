# P3 负责人私有标注工作区

已在 CentOS 7.6 VM 为六份预登记报告建立 40 个正例和 21 个负例空白工作项，提供初始化、校验及仅私有草稿组装入口。实际私有题目、负例和复核数量仍为 0；本阶段完成工具与工作区准备，未完成正式 Task 4 密封。

| 最终验证 | 结果 |
|---|---:|
| 六份文档身份 / 原家族分配 | 6/6 匹配；14/10/6 保留 |
| 初始化正例 / 负例分配 | 40 / 21 |
| 实际已标注正例 / 负例 / 复核声明 | 0 / 0 / 0 |
| 私有文件 root-owned 0600 / 目录 root-owned 0700 | 62/62；通过 |
| engineer / runner / scorer 普通文件读取拒绝 | 各 62/62，共 186/186 |
| 非 root UID 1000/1001/1002 工具入口拒绝 | 3/3；退出 1 |
| 空白工作区核验 / 重复初始化 / 空白组装 | 退出 2 / 1 / 1；符合预期 |
| 私有草稿 / 正式 namespace 条目 | 未生成 / 0 |
| 私有库 documents / tables / chunks / facts | 0 / 0 / 0 / 0 |
| 定向业务与冻结模板回归 | 15 通过；失败/错误/跳过均 0 |
| 完整单元测试 | 2,423 通过；失败/错误/跳过均 0；105 集成排除 |
| Ruff / 格式 / mypy / 锁 | 通过 / 366 文件 / 231 源文件通过 / 通过 |
| 原公开 160 题必需来源组审计 | 203/203 |
| 历史及用户修改保护 / 文档链接 | 1,568 文件无漂移 / 233 个链接无缺失 |

[工具](../../scripts/p3_owner_annotation_workspace.py)使用真实 POSIX root 身份与私有目录权限，不能通过角色字符串冒充。工作区保存冻结六份文档身份、40/21 分配及完整 JSON schema。复核声明必须绑定当前经 schema 规范化的 Case/Control 内容；空白、分配漂移、链接/路径旁路、签空白、覆写已有版本均拒绝。组装前后还核对私有输入摘要，禁止在校验后换内容。完整标注、61 项复核声明、来源组自洽及 21 个 corpus 收据摘要齐全时，只生成 `purpose=pilot`、`sealed_holdout/project_owner` 的私有草稿。没有自动复核或负例 corpus 验证；这些声明仍需独立原件/全语料核验，不代表形式证明或正式评分。

工具包有 136 个归档成员，398,834 字节，摘要为 `3316586c26ffeb0b78ede560615e9e96fbfc8b4951b3fc1b2e468dd5f659bd8f`。包括固定代码、公开元数据、两份冻结指南和空白 schema；不含六份报告正文、私人题目或答案。安装目录 `/srv/fintrace-p3-annotation-tools-3316586c26ffeb0b` 使用既有固定镜像 `sha256:105495d676231ae624b2a4a7dee13efe8b1737e95320d1520354ac27e1b2c73d`，容器无网络、只读系统盘、无额外 capabilities。原 runtime、公开角色试点及账本未改写。

负责人在原 root 控制台按[操作指南](../evaluation/p3/owner-annotation-workspace-v1/guide.md)独立填写私有目录 `/root/fintrace-p3-holdout/annotation-workspace-v1` 的工作项和 `sources.json`。随后执行：

```bash
bash /srv/fintrace-p3-annotation-tools-3316586c26ffeb0b/owner-workspace check
# 只有实际内容与逐项复核齐全后才可执行；目前会正确拒绝
bash /srv/fintrace-p3-annotation-tools-3316586c26ffeb0b/owner-workspace assemble --version v1
```

输出只包含聚合状态或摘要；逐题正文、问题、引文、答案和错误不复制到工程聊天。[既有协议](../evaluation/p3/lexical-ab-protocol-v2.md)要求负责人在工程不可读取的私有环境完成 Holdout 准备和复核。本轮没有读取原报告正文或私有 Gold，没有运行 seal/candidate/score。root SSH 按用户要求保留，工程管理员及宿主机隔离仍不成立，输出始终 `formal_acceptance=false`。空白项初始化不能代替真实 40 题/21 负例、公开 42 负例的完整 corpus 前提、运行 binding、协议采纳与隔离收据。

精确证据见[构建及源码摘要](./2026-10-09-p3-owner-annotation-workspace-evidence/build.json)、[真实部署/权限聚合](./2026-10-09-p3-owner-annotation-workspace-evidence/deployment.json)、[最终质量门](./2026-10-09-p3-owner-annotation-workspace-evidence/quality-final/quality.json)和[历史/摘要/链接保护](./2026-10-09-p3-owner-annotation-workspace-evidence/verified/final-pass/verification.json)。保留既有 Starlette/httpx 弃用警告。首次 stat 探针缺 CentOS Python 2 UTF-8 声明，随后又发现 runner/scorer 名称硬编码不符；初始证据保留，错误汇总[明确作废](./2026-10-09-p3-owner-annotation-workspace-evidence/account-name-mismatch/README.md)。最终按实际 UID 解析账号，只有明确的读取拒绝计入分母，启动错误/stderr 均失败；真实错误日志已转为回归，最终 186/186 拒绝、执行错误 0。原部署未覆盖。本地 Windows 业务测试只模拟元数据读写，不充当 Linux 权限证据；权限结论来自真实 VM。
