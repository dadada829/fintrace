# R10 四案画像准备材料

4 份草案、4 项唯一年报元数据及 4 项唯一代理候选，15 项检查通过；运行画像、回执及同业准入为 0。A 政策已采纳，不再要求重复选择；公司业务／成本／控制复核分别保留。

[画像准备](profile-dossiers.json)、[申报元数据筛选](filing-metadata.json)、[原件及政策绑定](input-bindings.json)、[汇总](summary.json)、[阶段记录](../../implementation/2026-10-26-p5-r10-profile-preparation.md)。S／RBRK 新元数据字节与获取收据分别保留，CRWD／OKTA 复用原缓存；元数据不计为新增年报正文。

在仓库根复放，已有缓存不会重发网络：

```powershell
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-profile-preparation-evidence/collect_metadata.py
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-profile-preparation-evidence/build_dossiers.py
& backend/.venv/Scripts/python.exe -B docs/review/2026-10-26-p5-r10-profile-preparation-evidence/record_result.py
```

`proxy_body_opened=false` 指本批定位 URL 的 SEC 代理 HTML 尚未读取，不否认先前已经阅读 Okta 年报／代理 PDF 合册。画像可得日、经济集团、分类及独立回执仍待补齐；准备材料不能直接解析为运行画像，也没有创建新的准入机制。
