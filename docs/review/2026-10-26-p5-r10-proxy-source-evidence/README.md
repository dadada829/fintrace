# R10 代理来源访问结果

固定四个发行人的 SEC DEF14A 各请求 1 次，CrowdStrike 官网明确链接的 PDF 另请求 1 次，合计 5 次均返回 HTTP 403；自动重试 0，新取得且验证的原件 0。失败与官网入口另存收据，不覆盖前继元数据，也不把浏览工具文本视为本地完整原件。

8 项来源绑定、防路径替换、解码与缓存检查全部通过。复跑 `backend/.venv/Scripts/python.exe -B -m pytest docs/review/2026-10-26-p5-r10-proxy-source-evidence/test_sources.py -q`；缓存复跑禁止发送网络。

`acquisition.json` 保存四个 SEC 失败；`crwd-issuer-receipt.json` 保存官网 PDF 的独立失败。官方入口为 [CrowdStrike 年会材料](https://ir.crowdstrike.com/annual-meeting/)，网站链接指向 2026 Proxy Statement；PDF 字节未取得，不声称与 SEC 文件逐字一致。`summary.json` 绑定结果，`exposure-exclusions.json` 保留既有实体排除及本批非目标搜索片段的保守排除。未解析名称不能放回未见集；搜索摘要不计为完整文件或独立家族。

本地有摘要原件仍为 60 文件／48 家族，Gold 74（36 正／38 负）；运行画像、最终控制集团、同业批准、写库与模型增量均 0。下一阶段复用已有年报量化服务组合影响；控制证据保持开放。首次缺少 lxml 的脚本在 HTTP 前退出，private `attempt001` 留存；最终采用标准库 HTMLParser 和已有解码器，未安装依赖。
