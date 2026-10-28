# P5 R10 多来源运行登记批次

准备状态及精确结果见[阶段记录](../../implementation/2026-10-28-p5-r10-profile-runtime-preparation.md)。

- source-plan.json：32份原件、SHA、工程SID及执行目录。
- package-manifest.json：269个冻结包文件摘要；包及凭据位于私有backend/var，不入Git。
- environment-plan.json：本批新库及两个受限角色身份，无密码。
- database-ready.json：摄取前独立reader的只读、权限及空库结果，不能作为摄取后验收。
- preflight-tests.xml、engineering-python-preflight.xml：各5项离线检查，后者仅使用工程解释器，不代表实际工程令牌执行。
- prepare.py：维护侧创建新资源并冻结包，属于写入操作，不是只读复放入口。
- bootstrap-engineering.ps1：必须由真实fintrace-engineering账户启动；deploy.ps1由负责人验证存活工程进程后部署；launch-engineering.ps1在工程目录启动runtime.py。
- runtime.py：实际原生摄取与独立reader回读，逐源检查点保存在私有目录，成功结果写入工程目录artifacts/runtime-result.json；目前该结果尚未取得。
- test_preflight.py：离线原件与包完整性、路径／篡改拒绝、身份隔离及XML类型边界。

仅复核准备包时，从仓库backend目录运行`.venv/Scripts/python.exe -m pytest ../docs/review/2026-10-28-p5-r10-profile-runtime-evidence/test_preflight.py -q -o addopts=`，不要覆盖已封存JUnit。实际执行必须按登记的新目录、新库及身份续接，不能运行旧验收批次。

本批目的为运行来源身份登记。原件注释UUID、真实doc_id、财务快照和完整画像资格分别处理；不自动签发human_verified，不改变Gold74，不调用供应商模型。
