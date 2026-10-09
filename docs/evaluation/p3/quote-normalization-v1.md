# P3 引用规范化契约：quote-norm-v1

Task 3 冻结现有生产行为，真实实现版本为 **`quote-norm-v1`**；文档文件名中的
`normalization-v1` 不另造运行时版本。引用规范化用于比较/计算摘要，原始引文仍
单独保留。所有匹配阶段复用 `app.rag.hydration.normalize_quote`，不能在 evaluator
中追加规则。实现与验证结果见 [阶段记录](../../implementation/2026-10-09-p3-task3-quote-contract.md)。

## 算法顺序

`hydration.normalize_quote(text)` 直接调用 `ingest.normalize_text(text)`：

1. 按下表替换显式登记的排版字符。
2. Python Unicode 模式的 `re.compile(r"\s+")` 把连续空白折叠为一个 ASCII 空格。
3. `str.strip()` 去掉首尾空白；空输入仍返回空字符串。

| 字符 | code point | 替换结果 |
|---|---|---|
| 左/右单引号 | U+2018、U+2019 | ASCII `'` |
| 左/右双引号 | U+201C、U+201D | ASCII `"` |
| en dash、em dash、数学减号 | U+2013、U+2014、U+2212 | ASCII `-` |
| 不换行空格、数字空格、窄不换行空格、全角空格 | U+00A0、U+2007、U+202F、U+3000 | ASCII 空格 |
| BOM | U+FEFF | 空字符串 |

共 12 项显式映射；BOM 在任何位置均删除，不只删除文本开头。空白类别绑定这 29
个 code point：U+0009～U+000D、U+001C～U+001F、U+0020、U+0085、U+00A0、
U+1680、U+2000～U+200A、U+2028、U+2029、U+202F、U+205F、U+3000。冻结
产物同时绑定两个正则表达式及其 flags；解释器若改变空白分类，也必须拒绝旧快照。

`hydration.quote_hash(normalized)` 对**规范化后字符串**的 UTF-8 字节执行 SHA256，
输出 64 位小写十六进制；它自身不会再次规范化。不能用原文 hash、平台编码、
JSON 字节 hash、Python `hash()` 或 UTF-16 替代这个引用摘要。

## 保留的差异

没有 NFC/NFKC、大小写变换、标点删除、全角转换或数字解析。逗号/小数点、ASCII
括号、百分号、比较运算符和斜杠均保留；负号只做上述等价字符替换。

| 原文对 | 结果 |
|---|---|
| `133,050` 与末尾带 NBSP 的相同金额 | 规范化后相同 |
| 弯引号与直引号；数学减号与 ASCII 负号 | 显式映射后相同 |
| `September 27,2025` 与 `September 27, 2025` | 不同；不会在逗号后补空格 |
| `USD` 与 `usd` | 不同 |
| `１３３，０５０` 与 `133,050` | 不同；金额解析的 `parse_number` 另用 NFKC，与引用摘要无关 |
| 预组字符 `Café` 与 `Cafe` 加 U+0301 | 不同；不做 Unicode 组合归一化 |
| 带 U+200B/200C/200D/2060 与不带这些字符的原文 | 不同；这些零宽字符未登记为可删除字符 |
| `133,050` 与 `-133,050` / `(133,050)`；`12.5` 与 `12.5%` | 不同，财务符号保留 |

空白/BOM 可能规范化为空，摘要函数可计算空字符串 hash；Gold 与原子证据模型
仍拒绝规范化后的空引文。不能把摘要计算成功当作存在有效证据。
Task 2 的 PDF 字形上下文拼接是显式来源重放，片段原文/定位各自保留，不是新的
引用规范化步骤，也不能用于任意正文清洗。

## 代码与固定样例绑定

机器契约为 [quote-normalization-v1.json](./quote-normalization-v1.json)，
schema 为 [quote-contract-v1.schema.json](./quote-contract-v1.schema.json)。
固定样例为 `backend/tests/fixtures/p3/quote-normalization-v1.json`，
schema 为 [quote-golden-v1.schema.json](./quote-golden-v1.schema.json)。
保留每条样例的 raw、normalized 与 quote SHA256；39 条真实来源覆盖 Task 2 目录
全部原子单元，另有 62 条明确标记的边界变体，不把变体算成未见真实样本。

源函数摘要取 `inspect.getsource` 的完整函数文本，将 CRLF 转为 LF 后编码 UTF-8
计算 SHA256；只绑定这三段函数与显式映射/正则/空白类别，不把无关数值解析代码
纳入引用实现摘要。原始生产模块未修改。

| 源函数 | SHA256 |
|---|---|
| `app.rag.hydration.normalize_quote` | `64c09caf39d288cfe786fc4983644b73172da397bb74c06ec14b078497761913` |
| `app.rag.hydration.quote_hash` | `4060612b270cb8f4cfc57be8977f05796f43be8292edee63273d937c6a6d1d85` |
| `app.ingest.normalize.normalize_text` | `131d3aadd233fdcdb4c4de0d4dcfa299154956432bf900f6cd689b95c118b753` |

完整规则 canonical SHA256：
`3d2efff5da5c271a8951752756bf17681210fd45a816bdac47ae7d4f275f8ea4`。
Golden 原始字节 SHA256：
`a820557a542d46a2736e4884e3b15b9d0e719b3be6c764481cdbcdf8a2d488bc`。
机器契约原始字节 SHA256：
`81d95d67c4e2b591b541b83bcd63eafd7cf21a66bda9940b4e8e034a3027c7f3`。

## 校验与变更纪律

项目根目录执行（`python` 为 `backend/.venv/Scripts/python.exe`）：

```powershell
python scripts/p3_quote_contract.py
```

退出 0 仅表示引用契约、101 条固定输入/输出/UTF-8 摘要/幂等性及原文目录绑定
全部一致，`formal_acceptance=false`。版本、代码文本、映射、正则、空白分类、
golden 字节或真实 raw quote 漂移返回 1。初次构建器 `p3_build_quote_golden.py`
要求新的 `--output-dir` 并拒绝覆盖已有契约/样例，用于独立重放与复核，不自动
覆盖本版本产物。`p3_match_evidence.py` 先检查 Gold 访问权限，再强制校验此契约，
成功结果携带机器契约 hash；失配时在读取待评候选前拒绝。

行为变更（包括将来引入 NFC）必须提升运行时引用版本，发布新契约与 golden，
审查 Gold 引文/摘要迁移，更新来源目录及 runtime binding，并在两个 arm 的同一
版本重建基线。不能只改 evaluator、替换旧样例或保持旧版本号默默改映射。
仅代码文本变化也会使本冻结快照失效，须明确复核并发布新 artifact/binding；
只有证明行为等价后才能保留规范版本。历史 Gold、评测输出与消费账本不覆写。
P2 既有正式验收保持原字节；本任务没有发起新的 P2 或 Holdout 消费。
