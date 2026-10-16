# P3 私有生产 checklist：环境预检 + 六步编排 + 就绪探测

为负责人本人执行私有 holdout 生产（6 份报告摄入 `fintrace_p3_holdout` 库 + 21 条负例实库前提）提供的锁定编排工具。工程侧只提供工具；执行、私有原件与收据都在 VM 负责人环境内完成，本工具不回传私有内容。

## 交付物

| 文件 | 作用 |
|---|---|
| `scripts/p3_private_production_checklist.py` | `prepare`（VM 就绪探测）+ `run`（六步生产编排），黑盒输出 |
| `backend/tests/test_p3_private_production_checklist.py` | 31 项编排契约回归（全 mock，不连库、不调真实脚本） |
| `scripts/p3_private_ingest.py`（1 行类型修复） | `total` 的 Optional 比较补 `or 0`，消除被测试 import 拖入 mypy 门的 1 个错误；行为等价（count 聚合不为 None） |

## 两个子命令

**`prepare`**（VM 上先跑，不写任何生产目录）：逐项 ready/blocked 就绪清单，每项带修复提示，一次性收齐所有断点而不是遇到第一个就退出。检查项：解释器依赖 import、ingest 脚本 `--help` 冒烟（重依赖链 + `app.*`）、`backend/.env` 的 `FINTRACE_EMBEDDING_API_KEY`（只报 configured/missing 与来源，绝不读值）、`config.yaml` 的 embedding.base_url、incoming 与清单同名、workspace.json 可解析、holdout 容器在跑、库连接/revision/业务表空否、输出根不存在。全绿退出 0，有 blocked 退出 1。

**`run`**（默认）：六步与既有驱动脚本一一对应，参数与手工运行逐字一致（测试 golden 钉住）：

1. `inventory`——只读核对 6 份原件字节 SHA-256 与清单、workspace 元数据
2. `ingest`——预检（身份/库全空/revision）后逐份 parse→store→facts 落库
3. `embed`——云端向量化（1024 维，与公开语料同模型）
4. `snapshot`——全表快照 + 生产指纹复核
5. `negatives`——21 条负例实库前提探针（verified / needs_owner_confirmation / failed 三态）
6. `declare`——把 verified 收据声明写回负例文件，闭合 gold 组装链缺口（`552b673` 登记的死循环）

编排安全约束：`--output-root` 与每步目录已存在即拒绝（永不覆盖）；任一步非零退出即停止并解析子进程固定错误码；步骤间轻量门（ingest 前业务表全空、embed 前有 documents 且无既有 embedding、snapshot/negatives 前有 chunks）；stdout 只含状态、计数与错误码，数据库凭证绝不打印（测试用带密码 DSN 断言）；negatives 收据按真实键结构汇总三态，`needs_owner_confirmation` 醒目提示需负责人本人逐条确认、脚本不代签。

## 负责人执行卡

**A. 工程机打包上传**（本工具未提交，`git archive` 打不到，需补传未提交文件）：

```bash
git archive --format=tar HEAD | gzip > fintrace-p3-prod.tar.gz
scp fintrace-p3-prod.tar.gz root@192.168.100.128:/root/
scp scripts/p3_private_production_checklist.py scripts/p3_private_ingest.py \
    root@192.168.100.128:<解包目录>/scripts/
scp backend/.env root@192.168.100.128:<解包目录>/backend/.env
```

`.env` 必须单独传：它被 gitignore（archive 不含），且 embedding key 的 `FINTRACE_EMBEDDING_API_KEY` 行在其中（工程机 `.env` 已核实有值）。ingest 必须带修过 Optional 比较的版本。

**B. VM 上就绪探测**（解包后在仓库根）：

```bash
export FINTRACE_DATABASE_URL='postgresql://fintrace_holdout_owner:<密码>@127.0.0.1:15433/fintrace_p3_holdout'
python3 scripts/p3_private_production_checklist.py prepare \
  --private-root /root/fintrace-p3-holdout --output-root /root/fintrace-p3-holdout/production-v1
```

按 blocked 项 hint 逐项补齐，直到退出 0。工程机实测（无 docker/库/输入的对照环境）：9 项检查、5 blocked、每项带 error_code，退出 1。

**C. 开跑**：prepare 全绿后，同参数把 `prepare` 换成默认 `run`（或省略子命令）。预期输出：`checklist_preflight_passed` → 六步各一行 `checklist_step_passed`（每步前等回车）→ negatives 三态汇总 → `checklist_completed`。

**D. 出错处理**：任一步红必有固定 `error_code`，把该行 JSON 贴回工程会话即可诊断；私有 JSON、引文、答案、逐题错误一律不回传。

## 验证（本机实测）

- ruff check + format：改动文件全过（line-length 100，scripts per-file 豁免不变）
- 新增回归：31/31 passed（常量与 `p3_private_ingest` 对拍、六步参数 golden、失败即停、禁覆盖、DSN 密码不出 stdout、步骤门、确认交互、三态汇总、prepare 全绿/断点收集/报告落盘/表非空/usage 错误、`.env` 前缀键名两例）
- 全量单测门：3781 passed / 0 failed / 108 deselected（integration）
- mypy：新增测试文件 Success；全量门存在 **84 个既有错误**，全部位于并行会话 10-14~10-15 提交的 `scripts/p3_*`（被各自测试 import 拖入类型门），与本工具无关；本工具引入的 1 个（`p3_private_ingest.py:476`）已修复，85→84
- 工程机端到端：`prepare` 真实运行输出符合预期（blocked 清单 + 退出 1）；`embedding_key` 对真实 `.env` 判 ready(dotenv)

## 边界

- 未连库实跑：生产只能在 VM 负责人侧执行（工程身份无 root、holdout 库仅回环），测试全 mock
- 未改生产、协议、ROADMAP/TODO 与任何封存记录；仅本地文件，未 commit、未 push
