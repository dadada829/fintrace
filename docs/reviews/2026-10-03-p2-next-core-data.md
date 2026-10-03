
## 下一版四份未见报告成员下载前冻结且原失败分母保留

- 开始时间（UTC）：`2026-10-03T11:08:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/select-next-unseen-core.py`
- 退出码：`0`

```text
{"document": "ashare-601899-2024", "announcement": {"title": "紫金矿业集团股份有限公司2024年年报报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-22/1225550234.PDF"}}
{"document": "ashare-600900-2024", "announcement": {"title": "长江电力2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-04-30/1223421172.PDF"}}
{"selection": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\tests\\fixtures\\p2\\p2-core-selection-v2.json", "sha256": "a77f7e9027be4a7aa61474f713065d82d3be2559cb09b94a52094b883fd027ae", "production_sha256": "71307d6481e6a74c912ad9ebdd1ef5972bbf75098cf2e1985e324af07e14afc8", "holdout": ["ko-2024", "abbv-2024", "ashare-601899-2024", "ashare-600900-2024"], "boundary": "原成员选择先冻结；未下载及生产消费，后续独立标注及完整审批尚待。"}

```

## 新成员正式原文独立下载及身份摘要冻结

- 开始时间（UTC）：`2026-10-03T11:09:44+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v2.json --out-dir backend/var/p2-data/core-originals-v2`
- 退出码：`1`

```text
aapl-2025 development ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f 原文身份通过
msft-2025 development e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 原文身份通过
jpm-2025 development 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d 原文身份通过
tsla-2024 development e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff 原文身份通过
amzn-2025 development c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 原文身份通过
gs-2025 development 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 原文身份通过
meta-2024 development a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff 原文身份通过
wmt-2025 development 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 原文身份通过
ashare-000001-2024 development 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 原文身份通过
ashare-600519-2024 development 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 原文身份通过
ashare-601318-2024 development 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 原文身份通过
ashare-600036-2024 development 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 原文身份通过
ashare-000333-2024 development b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 原文身份通过
ashare-002594-2024 development e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 原文身份通过
ashare-600276-2024 development 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc 原文身份通过
ashare-600031-2024 development 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a 原文身份通过
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py", line 353, in <module>
    raise SystemExit(main())
                     ^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py", line 344, in main
    result = prepare(args.selection.resolve(), args.out_dir)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py", line 218, in prepare
    identity = verify_original(path, target)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py", line 157, in verify_original
    or identity["report_end"] != target["report_end"]
                                 ~~~~~~^^^^^^^^^^^^^^
KeyError: 'report_end'

```

## 补全原选择报告截止元数据后全成员身份与原文冻结

- 开始时间（UTC）：`2026-10-03T11:10:48+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v2-complete.json --out-dir backend/var/p2-data/core-originals-v2-complete`
- 退出码：`0`

```text
aapl-2025 development ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f 原文身份通过
msft-2025 development e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 原文身份通过
jpm-2025 development 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d 原文身份通过
tsla-2024 development e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff 原文身份通过
amzn-2025 development c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 原文身份通过
gs-2025 development 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 原文身份通过
meta-2024 development a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff 原文身份通过
wmt-2025 development 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 原文身份通过
ashare-000001-2024 development 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 原文身份通过
ashare-600519-2024 development 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 原文身份通过
ashare-601318-2024 development 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 原文身份通过
ashare-600036-2024 development 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 原文身份通过
ashare-000333-2024 development b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 原文身份通过
ashare-002594-2024 development e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 原文身份通过
ashare-600276-2024 development 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc 原文身份通过
ashare-600031-2024 development 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a 原文身份通过
ko-2024 holdout 7629915b1b7a577618515c72a093419ee84a876b529627d100a1b51f6483a885 原文身份通过
abbv-2024 holdout d22630ea4631c6d8c9cf1b7581cef59c46f015838561444815736a55f5a80879 原文身份通过
ashare-601899-2024 holdout 004f733e709beea878229ae02b80a952c543129037fc940aaf01b77dfa977a89 原文身份通过
ashare-600900-2024 holdout 556767ca1f7c06bb679c827aa6522ff9927d2a63dc2ab64b57194fdc57192048 原文身份通过
{"status": "documents_frozen_labels_pending", "counts": {"documents": 20, "markets": {"SEC": 10, "A_SHARE": 10}, "holdout": 4, "industries": 14, "report_years": [2024, 2025]}, "errors": []}
本次核对脚本 SHA256 488c3ec5acaf5476578ebe2561bbae48aa8f76315ed9a1ce7c6843673256eae3
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 新增保留报告独立原页标题检查，不调用生产解析

- 开始时间（UTC）：`2026-10-03T11:18:52+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-new-original-pages.py`
- 退出码：`0`

```text
ashare-601899-2024 物理页 4 'Annual Report 2024\n4\n战略报告\nStrategic Report\n可持续发展报告\nSustainability Report\n治理报告\nGovernance Report\n财务报告\nFinancial Report\n01\n02\n03\n04\n战略报告 \nStrategic Report\n可持续发展报告 \nSustainability Report\n治理报告\nGovernance Report\n财务报告 \nFinancial Report\n董事长致辞 \n报告摘要\n公司简介和主要财务指标 \n资源量和储量 \n主要运营产品 \n铜\n金\n锌（铅）\n白银、铁、钼、钨、钴、硫酸等\n锂\n新能源新材料\n管理层讨论与分析\n2025 年计划及展望 \n行业格局与趋势\n公司发展战略\n经营计划\n可能面对的风险\n07\n10\n14\n17\n25\n33\n53\n60\n64\n67\n80\n86\n91\n112\n113\n120\n123\n125\n127\n129\n131\n132\n134\n136\n财务报告\n已审财务报表\n合并资产负债表\n合并利润表\n合并股东权益变动表\n合并现金流量表\n公司资产负债表\n公司利润表\n公司股东权益变动表\n公司现金流量表\n财务报表附注\n环境与应对气候改变\n社会\n公司治理\n股份变动及股东情况\n重要事项\n债券相关情况\n更多紫金矿业信息请登录公司官方网站\n中文站：www.zjky.cn\n英文站：www.zijinmining.com\n西语站：es.zijinmining.com\n法语站：fr.zijinmining.com\n更多紫金矿业履行社会责任情况和可\n持续发展相关绩效信息，请查看同期\n发布的《2024 可持续发展报告》及\n2024 年ESG 绩效一览表\n目录\n/     Contents\n'
ashare-601899-2024 物理页 112 'Annual Report 2024\n112\n战略报告\nStrategic Report\n可持续发展报告\nSustainability Report\n治理报告\nGovernance Report\n财务报告\nFinancial Report\n阿根廷3Q 锂盐湖\nTres Quebradas Salar in Argentina\n审计报告\n本公司经审计的2024 年度审计报告\n附后\n董事长：\n陈景河\n董事会批准报送日期：\n2025 年3 月21 日\n已审财务报表\n合并资产负债表\n合并利润表\n合并股东权益变动表\n合并现金流量表\n公司利润表\n公司股东权益变动表\n公司现金流量表\n财务报表附注\n财务报告\nFinancial Report\n'
ashare-601899-2024 物理页 114 ' \n \n \n紫金矿业集团股份有限公司 \n \n \n \n \n目  录 \n \n \n \n \n页  次 \n \n审计报告  \n  1 - 5 \n \n已审财务报表 \n合并资产负债表 \n6 - 8 \n合并利润表 \n9 - 10 \n合并股东权益变动表 \n11 - 12 \n合并现金流量表 \n13 - 14 \n公司资产负债表 \n15 - 16 \n公司利润表 \n17 \n公司股东权益变动表 \n18 - 19 \n公司现金流量表 \n20 - 21 \n财务报表附注 \n22 - 262 \n \n \n \n补充资料 \n1. 非经常性损益明细表 \n1 \n2. 净资产收益率和每股收益 \n2 \n \n注：财务报表附注中标记为*号的部分为遵循香港《公司条例》和香港联合交易所《上市规则》所作的\n新增或更为详细的披露。 \n \n'
ashare-601899-2024 物理页 260 '紫金矿业集团股份有限公司 \n财务报表附注（续） \n2024年度 \n人民币元 \n \n146 \n \n \n \n \n五、 \n合并财务报表主要项目注释（续） \n \n50. \n其他综合收益 \n \n合并资产负债表中归属于母公司股东的其他综合收益累积余额： \n \n2024 年 \n年初余额 \n本年增减变动 \n年末余额 \n \n税前金额 \n所得税费用 \n税后金额 \n \n \n \n \n \n \n其他权益工具投资\n公允价值变动和\n结转留存收益\n（注 1） \n7,530,785,313 \n2,615,792,687 \n \n77,608,925 \n \n2,693,401,612 \n \n10,224,186,925 \n重新计算设定收\n益计划的变动额\n (20,422,345) \n \n(2,878,934) \n \n- \n \n(2,878,934) \n \n(23,301,279) \n权益法下可转损\n益的其他综合收\n益 \n(8,292,157) \n(26,896,790) \n \n- \n(26,896,790) \n \n(35,188,947) \n应收款项融资公\n允价值变动 \n(34,789,638) \n \n20,037,619 \n \n- \n20,037,619 \n \n(14,752,019) \n应收款项融资减\n值准备 \n7,754,193 \n \n(3,652,609) \n \n- \n \n(3,652,609) \n \n4,101,584 \n套期成本-远期要\n素 \n38,162,874 \n \n(35,576,449) \n \n- \n \n(35,576,449) \n \n2,586,425 \n外币财务报表折\n算差额 \n1,447,236,333 \n949,966,160 \n- \n949,966,160 \n2,397,202,493 \n \n \n \n \n \n合计 \n8,960,434,573 \n3,516,791,684 \n77,608,925 \n3,594,400,609 \n12,554,835,182 \n \n \n \n'
ashare-600900-2024 物理页 88 '中国长江电力股份有限公司2024 年年度报告\n88 / 262\n二、财务报表\n合并资产负债表\n2024 年12 月31 日\n编制单位：中国长江电力股份有限公司\n单位：元\n币种：人民币\n项目\n附注七\n2024 年12 月31 日\n2023 年12 月31 日\n流动资产：\n货币资金\n1\n6,555,341,578.63\n7,823,650,159.50\n结算备付金\n拆出资金\n交易性金融资产\n衍生金融资产\n21,113,693.72\n应收票据\n应收账款\n5\n9,326,624,055.45\n8,514,603,738.09\n应收款项融资\n预付款项\n8\n87,364,481.20\n77,585,806.42\n应收保费\n应收分保账款\n应收分保合同准备金\n其他应收款\n9\n322,992,759.32\n301,516,161.78\n其中：应收利息\n应收股利\n155,409,691.30\n120,305,200.00\n买入返售金融资产\n存货\n10\n641,979,948.58\n586,548,003.46\n合同资产\n11,348,594.37\n持有待售资产\n一年内到期的非流动资产\n其他流动资产\n13\n255,680,295.50\n408,862,261.95\n流动资产合计\n17,189,983,118.68\n17,745,228,419.29\n非流动资产：\n发放贷款和垫款\n债权投资\n14\n1,016,091,728.01\n1,052,752,691.20\n其他债权投资\n长期应收款\n长期股权投资\n17\n73,319,357,743.59\n71,684,283,644.31\n其他权益工具投资\n18\n3,914,542,906.75\n3,270,244,969.53\n其他非流动金融资产\n19\n1,899,908,777.49\n1,663,300,964.65\n投资性房地产\n20\n106,387,511.00\n103,479,850.76\n固定资产\n21\n430,424,887,744.43\n445,513,230,976.26\n在建工程\n22\n9,062,705,409.20\n5,000,934,415.86\n生产性生物资产\n油气资产\n使用权资产\n25\n753,774,250.36\n741,097,320.24\n无形资产\n26\n25,458,642,148.54\n23,781,566,726.52\n开发支出\n219,232,717.65\n164,029,769.41\n商誉\n27\n1,152,786,257.22\n1,136,419,113.59\n长期待摊费用\n28\n39,916,772.80\n38,711,665.32\n'
ashare-600900-2024 物理页 109 '中国长江电力股份有限公司2024 年年度报告\n109 / 262\n且有能力运用对被投资方的权力影响其回报金额。\n本公司在综合考虑所有相关事实和情况的基础上对是否控制被投资方进行判断。一旦相关事\n实和情况的变化导致对控制定义所涉及的相关要素发生变化的，本公司会进行重新评估。相关事\n实和情况主要包括：\n（1）被投资方的设立目的。\n（2）被投资方的相关活动以及如何对相关活动作出决策。\n（3）投资方享有的权利是否使其目前有能力主导被投资方的相关活动。\n（4）投资方是否通过参与被投资方的相关活动而享有可变回报。\n（5）投资方是否有能力运用对被投资方的权力影响其回报金额。\n（6）投资方与其他方的关系。\n2.\n合并范围\n本公司合并财务报表的合并范围以控制为基础确定，所有子公司均纳入合并财务报表。\n3.\n合并程序\n本公司以自身和各子公司的财务报表为基础，根据其他有关资料，编制合并财务报表。本公\n司编制合并财务报表，将整个公司视为一个会计主体，依据相关企业会计准则的确认、计量和列\n报要求，按照统一的会计政策，反映本公司整体财务状况、经营成果和现金流量。\n所有纳入合并财务报表合并范围的子公司所采用的会计政策、会计期间与本公司一致，如子\n公司采用的会计政策、会计期间与本公司不一致的，在编制合并财务报表时，按本公司的会计政\n策、会计期间进行必要的调整。\n合并财务报表时抵销本公司与各子公司、各子公司相互之间发生的内部交易对合并资产负债\n表、合并利润表、合并现金流量表、合并股东权益变动表的影响。如果站在公司合并财务报表角\n度与以本公司或子公司为会计主体对同一交易的认定不同时，从合并的角度对该交易予以调整。\n子公司所有者权益、当期净损益和当期综合收益中属于少数股东的份额分别在合并资产负债\n表中所有者权益项目下、合并利润表中净利润项目下和综合收益总额项目下单独列示。子公司少\n数股东分担的当期亏损超过了少数股东在该子公司期初所有者权益中所享有份额而形成的余额，\n冲减少数股东权益。\n对于同一控制下企业合并取得的子公司，以其资产、负债（包括最终控制方收购该子公司而\n形成的商誉）在最终控制方财务报表中的账面价值为基础对其财务报表进行调整。\n对于非同一控制下企业合并取得的子公司，以购买日可辨认净资产公允价值为基础对其财务\n报表进行调整。\n（1）\n增加子公司或业务\n在报告期内，若因同一控制下企业合并增加子公司或业务的，则调整合并资产负债表的期初\n数；将子公司或业务合并当期期初至报告期末的收入、费用、利润纳入合并利润表；将子公司或\n'
ashare-600900-2024 物理页 110 '中国长江电力股份有限公司2024 年年度报告\n110 / 262\n业务合并当期期初至报告期末的现金流量纳入合并现金流量表，同时对比较报表的相关项目进行\n调整，视同合并后的报告主体自最终控制方开始控制时点起一直存在。\n因追加投资等原因能够对同一控制下的被投资方实施控制的，视同参与合并的各方在最终控\n制方开始控制时即以目前的状态存在进行调整。在取得被合并方控制权之前持有的股权投资，在\n取得原股权之日与合并方和被合并方同处于同一控制之日孰晚日起至合并日之间已确认有关损益、\n其他综合收益以及其他净资产变动，分别冲减比较报表期间的期初留存收益或当期损益。\n在报告期内，若因非同一控制下企业合并增加子公司或业务的，则不调整合并资产负债表期\n初数；将该子公司或业务自购买日至报告期末的收入、费用、利润纳入合并利润表；该子公司或\n业务自购买日至报告期末的现金流量纳入合并现金流量表。\n因追加投资等原因能够对非同一控制下的被投资方实施控制的，对于购买日之前持有的被购\n买方的股权，本公司按照该股权在购买日的公允价值进行重新计量，公允价值与其账面价值的差\n额计入当期投资收益。购买日之前持有的被购买方的股权涉及权益法核算下的其他综合收益以及\n除净损益、其他综合收益和利润分配之外的其他所有者权益变动的，与其相关的其他综合收益、\n其他所有者权益变动转为购买日所属当期投资收益，由于被投资方重新计量设定受益计划净负债\n或净资产变动而产生的其他综合收益除外。\n（2）\n处置子公司或业务\n1）一般处理方法\n在报告期内，本公司处置子公司或业务，则该子公司或业务期初至处置日的收入、费用、利\n润纳入合并利润表；该子公司或业务期初至处置日的现金流量纳入合并现金流量表。\n因处置部分股权投资或其他原因丧失了对被投资方控制权时，对于处置后的剩余股权投资，\n本公司按照其在丧失控制权日的公允价值进行重新计量。处置股权取得的对价与剩余股权公允价\n值之和，减去按原持股比例计算应享有原有子公司自购买日或合并日开始持续计算的净资产的份\n额与商誉之和的差额，计入丧失控制权当期的投资收益。与原有子公司股权投资相关的其他综合\n收益或除净损益、其他综合收益及利润分配之外的其他所有者权益变动，在丧失控制权时转为当\n期投资收益，由于被投资方重新计量设定受益计划净负债或净资产变动而产生的其他综合收益除\n外。\n2）分步处置子公司\n通过多次交易分步处置对子公司股权投资直至丧失控制权的，处置对子公司股权投资的各项\n交易的条款、条件以及经济影响符合以下一种或多种情况，通常表明应将多次交易事项作为一揽\n子交易进行会计处理：\nA.这些交易是同时或者在考虑了彼此影响的情况下订立的；\nB.这些交易整体才能达成一项完整的商业结果；\n'
ashare-600900-2024 物理页 111 '中国长江电力股份有限公司2024 年年度报告\n111 / 262\nC.一项交易的发生取决于其他至少一项交易的发生；\nD.一项交易单独看是不经济的，但是和其他交易一并考虑时是经济的。\n处置对子公司股权投资直至丧失控制权的各项交易属于一揽子交易的，本公司将各项交易作\n为一项处置子公司并丧失控制权的交易进行会计处理；但是，在丧失控制权之前每一次处置价款\n与处置投资对应的享有该子公司净资产份额的差额，在合并财务报表中确认为其他综合收益，在\n丧失控制权时一并转入丧失控制权当期的损益。\n处置对子公司股权投资直至丧失控制权的各项交易不属于一揽子交易的，在丧失控制权之前，\n按不丧失控制权的情况下部分处置对子公司的股权投资的相关政策进行会计处理；在丧失控制权\n时，按处置子公司一般处理方法进行会计处理。\n（3）\n购买子公司少数股权\n本公司因购买少数股权新取得的长期股权投资与按照新增持股比例计算应享有子公司自购买\n日（或合并日）开始持续计算的净资产份额之间的差额，调整合并资产负债表中的资本公积中的\n股本溢价，资本公积中的股本溢价不足冲减的，调整留存收益。\n（4）\n不丧失控制权的情况下部分处置对子公司的股权投资\n在不丧失控制权的情况下因部分处置对子公司的长期股权投资而取得的处置价款与处置长期\n股权投资相对应享有子公司自购买日或合并日开始持续计算的净资产份额之间的差额，调整合并\n资产负债表中的资本公积中的股本溢价，资本公积中的股本溢价不足冲减的，调整留存收益。\n8、合营安排分类及共同经营会计处理方法\n√适用\n□不适用\n1．合营安排的分类\n本公司根据合营安排的结构、法律形式以及合营安排中约定的条款、其他相关事实和情况等\n因素，将合营安排分为共同经营和合营企业。共同经营，是指合营方享有该安排相关资产且承担\n该安排相关负债的合营安排。合营企业是指合营方仅对该安排的净资产享有权利的合营安排。\n2．共同经营会计处理方法\n本公司确认共同经营中利益份额中与本公司相关的下列项目，并按照相关企业会计准则的规\n定进行会计处理：\n（1）确认单独所持有的资产，以及按其份额确认共同持有的资产；\n（2）确认单独所承担的负债，以及按其份额确认共同承担的负债；\n（3）确认出售其享有的共同经营产出份额所产生的收入；\n（4）按其份额确认共同经营因出售产出所产生的收入；\n'

```

## 新增紫金主表原字层及已消费失败格诊断

- 开始时间（UTC）：`2026-10-03T11:20:05+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-first-and-new.py`
- 退出码：`0`

```text
pg-2024 29 consolidated Consolidated Statements of Earnings 26
cases [{'case_id': 'pg-2024-operating_income-2024-06-30', 'document_id': 'pg-2024', 'metric_code': 'operating_income', 'expected': '18545', 'actual': None, 'serious_errors': [], 'reason': '生产查询未返回相同指标/期间事实', 'status': 'no_data', 'market': 'SEC', 'split': 'holdout'}]
pep-2024 35 consolidated Consolidated Balance Sheet 48
0 ['', '', '', '', '', '', '', '', '', '', '', '']
1 ['', None, None, '2024', None, None, '', None, None, '2023', None, None]
2 ['ASSETS', None, None, '', None, None, '', None, None, '', None, None]
3 ['Current Assets', None, None, '', None, None, '', None, None, '', None, None]
4 ['Cash and cash equivalents', None, None, '$', '8,505', '', '', None, None, '$', '9,711', '']
5 ['Short-term investments', None, None, '761', None, '', '', None, None, '292', None, '']
6 ['', None, None, '', None, None, '', None, None, '', None, None]
7 ['Accounts and notes receivable, net', None, None, '10,333', None, '', '', None, None, '10,815', None, '']
8 ['Inventories', None, None, '', None, None, '', None, None, '', None, None]
9 ['Raw materials and packaging', None, None, '2,440', None, '', '', None, None, '2,388', None, '']
10 ['Work-in-process', None, None, '104', None, '', '', None, None, '104', None, '']
11 ['Finished goods', None, None, '2,762', None, '', '', None, None, '2,842', None, '']
12 ['', None, None, '5,306', None, '', '', None, None, '5,334', None, '']
13 ['Prepaid expenses and other current assets', None, None, '921', None, '', '', None, None, '798', None, '']
14 ['', None, None, '', None, None, '', None, None, '', None, None]
cases [{'case_id': 'pep-2024-operating_income-2024-12-28', 'document_id': 'pep-2024', 'metric_code': 'operating_income', 'expected': '12887', 'actual': '12887', 'serious_errors': [], 'reason': None, 'status': 'match', 'fact_id': '01617d71-0f6e-465b-84db-ee6a721d10d3', 'source': {'table_ordinal': 27, 'row': 9, 'col': 3, 'cell_id': '9840aac1-1ea5-4e9c-a1e1-3c1c0fd8b1b3', 'chunk_id': 'b4366b7d-a62a-448a-94de-e2c05b74f504', 'document_sha256': '8b193be29130137d159eb2d4d00ec028243212b08dfdf370e040f5fc5e41d1ff', 'page': None, 'bbox': None}, 'market': 'SEC', 'split': 'holdout'}]
ashare-600887-2024 149 consolidated 合并资产负债表 104
0 ['项目', '附注', '2024 年12 月31 日', '2023 年12 月31 日']
1 ['流动资产：', None, None, None]
2 ['货币资金', '七（1）', '25,404,255,558.60', '43,371,541,992.39']
3 ['结算备付金', '', '', '']
4 ['拆出资金', '', '', '']
ashare-600887-2024 153 parent 母公司资产负债表 85
0 ['项目', '附注', '2024 年12 月31 日', '2023 年12 月31 日']
1 ['流动资产：', None, None, None]
2 ['货币资金', '', '8,471,582,485.64', '24,010,006,919.26']
3 ['交易性金融资产', '', '', '']
4 ['衍生金融资产', '', '', '']
cases [{'case_id': 'ashare-600887-2024-cash_and_equivalents-2024', 'document_id': 'ashare-600887-2024', 'metric_code': 'cash_and_equivalents', 'expected': '25404255558.60', 'actual': '8471582485.64', 'serious_errors': ['caliber_mismatch'], 'reason': '返回事实的完整口径不匹配', 'status': 'mismatch', 'market': 'A_SHARE', 'split': 'holdout'}]
紫金物理页 120 'SIGN\n'
紫金物理页 121 'SIGN\n'
紫金物理页 122 'SIGN\n'

```

## 扫描主表资格失败后撤回候选包并冻结新的原生报告名单

- 开始时间（UTC）：`2026-10-03T11:25:26+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/select-next-native-core.py`
- 退出码：`1`

```text
{"document": "ashare-600690-2024", "announcement": {"title": "海尔智家股份有限公司2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-28/1222926246.PDF"}}
{"document": "ashare-601633-2024", "announcement": {"title": "长城汽车股份有限公司2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-29/1222951898.PDF"}}
Traceback (most recent call last):
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p2-data\select-next-native-core.py", line 17, in <module>
    validate_members({'documents':rows},json.loads((root/parent['prior_inventory']['path']).read_bytes()),json.loads((root/parent['prior_consumption']['path']).read_bytes()))
  File "C:\Users\wyh30\.zcode\workspace\default\fintrace\scripts\p2_prepare_core_data.py", line 71, in validate_members
    raise ValueError("已使用主体/原文不能追认为新保留集")
ValueError: 已使用主体/原文不能追认为新保留集

```

## 剔除消费过的COST，正式固定新的四报告名单

- 开始时间（UTC）：`2026-10-03T11:27:02+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/select-next-native-core.py`
- 退出码：`0`

```text
{"document": "ashare-600690-2024", "announcement": {"title": "海尔智家股份有限公司2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-28/1222926246.PDF"}}
{"document": "ashare-601633-2024", "announcement": {"title": "长城汽车股份有限公司2024年年度报告", "url": "https://static.cninfo.com.cn/finalpage/2025-03-29/1222951898.PDF"}}
{"selection": "C:\\Users\\wyh30\\.zcode\\workspace\\default\\fintrace\\backend\\tests\\fixtures\\p2\\p2-core-selection-v3.json", "sha256": "74857bcba472eeaba5c8a60c84eb91b44fb43a64acf3451bf15d17351dd51abc", "holdout": ["jnj-2024", "nke-2024", "ashare-600690-2024", "ashare-601633-2024"], "production_sha256": "694b28413f0ee764bfe4d9f70388d345c603b09227b4dbb5258b4fa9acdf33b1"}

```

## 新的原生候选名单正式下载与身份核验

- 开始时间（UTC）：`2026-10-03T11:27:06+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v3.json --out-dir backend/var/p2-data/core-originals-v3`
- 退出码：`1`

```text
aapl-2025 development ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f 原文身份通过
msft-2025 development e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 原文身份通过
jpm-2025 development 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d 原文身份通过
tsla-2024 development e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff 原文身份通过
amzn-2025 development c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 原文身份通过
gs-2025 development 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 原文身份通过
meta-2024 development a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff 原文身份通过
wmt-2025 development 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 原文身份通过
ashare-000001-2024 development 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 原文身份通过
ashare-600519-2024 development 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 原文身份通过
ashare-601318-2024 development 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 原文身份通过
ashare-600036-2024 development 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 原文身份通过
ashare-000333-2024 development b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 原文身份通过
ashare-002594-2024 development e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 原文身份通过
ashare-600276-2024 development 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc 原文身份通过
ashare-600031-2024 development 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a 原文身份通过
jnj-2024 holdout 68919622ee55591b07dca4fc653f2d01b78d2b1f7b2b4c1449d0156ec560d373 原文身份通过
nke-2024 失败 ValueError: 原文 DEI 日期格式不能确定性归一
ashare-600690-2024 holdout cb2830d04860a0c18a491b9998c0928d1b77e740f07824a34f7543d823f7b10b 原文身份通过
ashare-601633-2024 holdout da4a2d594878268f77def8aee7e0e0ed1f9172a7fdd1414f0ff2f29d5df0f874 原文身份通过
{"status": "failed", "counts": {"documents": 19, "markets": {"SEC": 9, "A_SHARE": 10}, "holdout": 3, "industries": 12, "report_years": [2024, 2025]}, "errors": [{"document_id": "nke-2024", "reason": "ValueError: 原文 DEI 日期格式不能确定性归一"}]}
本次核对脚本 SHA256 488c3ec5acaf5476578ebe2561bbae48aa8f76315ed9a1ce7c6843673256eae3
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 新原生A股合并主表资格原字层核对

- 开始时间（UTC）：`2026-10-03T11:28:28+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/inspect-native-v3-pages.py`
- 退出码：`0`

```text
ashare-600690-2024 物理页 117 '海尔智家股份有限公司2024 年年度报告 \n117 / 247 \n \n \n \n \n \n和信会计师事务所（特殊普通合伙）        中国注册会计师:左伟 \n（项目合伙人） \n \n中国·济南                     中国注册会计师:李祥智 \n \n \n2025 年3 月27 日 \n \n \n \n \n二、 财务报表 \n合并资产负债表 \n2024 年12 月31 日 \n编制单位：海尔智家股份有限公司 \n单位：元  币种：人民币 \n项目 \n附注 \n2024 年12 月31 日 2023 年12 月31 日 \n流动资产： \n货币资金 \n七、1 \n55,583,842,589.70 \n57,255,962,206.24 \n结算备付金 \n \n \n \n拆出资金 \n \n \n \n交易性金融资产 \n七、2 \n1,236,017,839.53 \n956,995,543.83 \n衍生金融资产 \n七、3 \n142,709,716.91 \n67,565,829.44 \n应收票据 \n七、4 \n12,118,681,244.14 \n8,790,151,269.91 \n应收账款 \n七、5 \n26,473,001,745.01 \n22,682,921,254.25 \n应收款项融资 \n七、6 \n360,069,391.56 \n200,326,471.85 \n预付款项 \n七、7 \n2,382,805,400.24 \n1,391,536,213.26 \n应收保费 \n \n \n \n应收分保账款 \n \n \n \n应收分保合同准备金 \n \n \n \n其他应收款 \n七、8 \n3,489,181,537.80 \n2,949,235,439.77 \n其中：应收利息 \n \n771,591,076.67 \n748,496,020.24 \n应收股利 \n \n \n \n买入返售金融资产 \n \n \n \n存货 \n七、9 \n43,044,414,227.38 \n39,524,006,616.33 \n  其中：数据资源 \n \n \n \n合同资产 \n七、10 \n987,669,298.29 \n260,939,408.73 \n持有待售资产 \n \n \n \n一年内到期的非流动资产 \n七、11 \n1,439,758,652.55 \n- \n'
ashare-601633-2024 物理页 17 '长城汽车股份有限公司2024 年年度报告 \n17 / 393 \n \n \n \n注：资本负债比率是指合并资产负债表中负债总额与权益总额的比例。 \n \n收购及出售资产事项 \n报告期内本公司及其附属公司并无重大收购及出售资产事项。 \n \n资本架构 \n本集团主要以自有现金及银行借款满足日常经营所需。截至2024 年12 月31 日止，本公司取得短\n期借款人民币6,664,939,122.24 元，长期借款( 含一年内到期的长期借款) 为人民币\n8,883,078,472.20 元，主要用于国内外工厂建设以及提升日常流动性。 \n \n外汇风险 \n外汇风险指因汇率变动产生损失的风险。此外，本集团内部公司之间存在外币计价往来款项\n余额，这也使本集团面临外币风险。因外汇风险可能对本集团的经营业绩产生影响的外币资\n产和负债(包含外币计价内部往来款项)情况列示如下： \n \n单位：元   币种：人民币  \n \n本集团密切关注汇率变动对本集团外汇风险的影响。除以上项目外，本集团其他金融工具不涉及\n外汇风险。 \n \n雇员、培训及发展 \n截至2024 年12 月31 日止，本集团共雇用雇员84,915 名（2023 年12 月31 日：82,439 名）。\n本集团按雇员的表现、资历及当时的行业惯例给予雇员报酬，酬金政策及组合并定期检讨。根据\n雇员工作表现评估，可能会获得发放奖金以示鼓励。员工成本总额（不含股权激励成本）占本集\n团截至2024 年12 月31 日止营业总收入的9.47%（2023 年12 月31 日：10.60%）。 \n \n \n \n2024年12月31日（经审计） \n2023年12月31日（经审计） \n负债总额 \n138,269,994,927.77 \n132,761,504,625.02 \n权益总额 \n78,996,228,818.70 \n68,508,783,945.19 \n资本负债比率 \n175.03% \n193.79% \n项目 \n2024 年12 月31 日（经审\n计） \n2023 年12 月31 日（经审计） \n货币资金 \n4,649,301,718.74 \n3,336,276,222.56 \n应收账款 \n6,012,588,551.47 \n4,949,191,124.35 \n其他应收款 \n1,365,373,367.23 \n777,920,211.92 \n应付账款 \n-1,060,448,257.23 \n-2,310,309,436.13 \n其他应付款 \n-645,275,098.12 \n -296,633,563.80 \n长期借款（含一年内到期\n的） \n \n-84,409,351.98 \n短期借款 \n \n-491,460,113.28 \n17/330 \n'
ashare-601633-2024 物理页 171 '长城汽车股份有限公司 \n \n \n \n2024 年12 月31 日 \n \n \n合并资产负债表 \n人民币元 \n项目 \n附注 \n2024 年12 月31 日 \n2023 年12 月31 日 \n流动资产： \n \n \n \n货币资金 \n(六)1 \n30,740,975,160.65 \n38,337,235,066.54 \n交易性金融资产 \n(六)2 \n14,181,400,741.40 \n4,112,386,017.05 \n衍生金融资产 \n \n10,163,635.81 \n11,834,681.50 \n应收票据 \n(六)4 \n2,365,113,198.10 \n2,951,761,611.60 \n应收账款 \n(六)3 \n7,273,343,067.28 \n7,193,193,843.92 \n应收款项融资 \n(六)4 \n41,099,767,102.54 \n28,923,599,369.45 \n预付款项 \n(六)5 \n1,941,672,577.74 \n3,872,727,438.14 \n其他应收款 \n(六)6 \n3,384,567,614.14 \n2,113,975,772.93  \n存货 \n(六)7 \n25,407,813,490.36 \n26,627,754,349.95 \n合同资产 \n(六)8 \n26,480,562.00 \n52,210,745.00 \n一年内到期的非流动资产 \n(六)10 \n1,594,787,210.60 \n1,827,661,501.49 \n其他流动资产 \n(六)9 \n5,408,999,885.95  \n2,559,503,451.38 \n流动资产合计 \n \n133,435,084,246.57 \n118,583,843,848.95  \n非流动资产： \n \n \n \n长期应收款 \n(六)10 \n1,754,348,195.73 \n1,791,158,697.34 \n长期股权投资 \n(六)11 \n11,551,372,036.92 \n10,751,122,072.61  \n其他权益工具投资 \n(六)12 \n1,545,977,894.51 \n1,920,519,915.82 \n其他非流动金融资产 \n \n225,393,657.46 \n207,928,692.28 \n投资性房地产 \n(六)13 \n431,901,081.34 \n449,961,881.17 \n固定资产 \n(六)14 \n30,013,574,985.53 \n30,235,058,181.32 \n在建工程 \n(六)15 \n3,960,451,831.94 \n6,477,355,064.20 \n使用权资产 \n(六)16 \n1,830,895,699.92 \n735,708,393.90 \n无形资产 \n(六)17 \n12,344,898,460.37 \n11,310,336,232.21 \n开发支出 \n(七)2 \n12,336,613,743.77 \n12,064,760,883.35 \n商誉 \n \n27,763,359.77 \n27,763,359.77 \n长期待摊费用 \n \n570,342,825.58 \n256,546,688.91 \n递延所得税资产 \n(六)18 \n5,450,467,458.52  \n4,660,192,442.29  \n其他非流动资产 \n(六)19 \n1,787,138,268.54 \n1,798,032,216.09  \n非流动资产合计 \n \n83,831,139,499.90 \n82,686,444,721.26  \n资产总计 \n \n217,266,223,746.47 \n201,270,288,570.21  \n \n \n \n171/330 \n'
ashare-601633-2024 物理页 172 '长城汽车股份有限公司 \n \n \n \n2024 年12 月31 日 \n \n \n合并资产负债表 - 续 \n人民币元 \n项目 \n附注 \n2024 年12 月31 日 \n2023 年12 月31 日 \n流动负债： \n \n \n \n短期借款 \n(六)20 \n6,664,939,122.24 \n5,700,850,933.24 \n衍生金融负债 \n \n51,491,477.50 \n84,400,226.04 \n应付票据 \n(六)21  \n36,027,754,592.49 \n27,939,790,253.08 \n应付账款 \n(六)22 \n43,543,299,522.71 \n40,546,651,118.94 \n合同负债 \n(六)23 \n11,711,283,359.57  \n9,583,075,738.92  \n应付职工薪酬 \n(六)24 \n4,902,244,432.99 \n4,393,889,722.37 \n应交税费 \n(六)25 \n3,646,399,228.28 \n2,390,118,827.57  \n其他应付款 \n(六)26 \n5,724,638,292.37 \n6,217,886,256.09  \n一年内到期的非流动负债 \n(六)27 \n3,687,906,718.71 \n6,890,334,761.20 \n其他流动负债 \n(六)28 \n6,268,841,051.39  \n7,088,140,056.33 \n流动负债合计 \n \n122,228,797,798.25 \n110,835,137,893.78 \n非流动负债： \n \n \n \n长期应付款 \n \n11,871,342.39 \n26,013,927.49 \n长期借款 \n(六)20 \n6,481,137,877.98 \n13,286,088,708.96 \n应付债券 \n(六)29 \n3,674,795,129.52 \n3,463,059,969.50 \n租赁负债 \n(六)30 \n1,371,754,634.41 \n661,565,279.50 \n递延收益 \n(六)31 \n3,454,640,377.25 \n3,197,720,150.53 \n递延所得税负债 \n(六)18 \n992,376,130.10 \n1,064,463,059.59 \n长期应付职工薪酬 \n \n- \n47,876,655.23 \n其他非流动负债 \n \n54,621,637.87 \n179,578,980.44 \n非流动负债合计 \n \n16,041,197,129.52  \n21,926,366,731.24 \n负债合计 \n \n138,269,994,927.77  \n132,761,504,625.02  \n股东权益： \n \n \n \n股本 \n(六)32 \n8,556,164,379.00 \n8,497,528,597.00 \n其他权益工具 \n(六)33 \n335,554,731.55 \n335,560,107.73 \n资本公积 \n(六)34 \n3,625,847,438.66 \n2,054,642,157.73 \n减：库存股 \n(六)35 \n950,845,326.57 \n804,050,463.01 \n其他综合收益 \n(六)55 \n(1,299,163,945.22) \n12,192,749.99 \n专项储备 \n \n344,662,183.20 \n162,768,426.67 \n盈余公积 \n(六)36 \n6,944,280,309.94 \n5,513,191,992.02  \n未分配利润 \n(六)37 \n61,431,324,356.50 \n52,728,780,842.33  \n归属于母公司股东权益合计 \n \n78,987,824,127.06 \n68,500,614,410.46  \n少数股东权益 \n \n8,404,691.64 \n8,169,534.73  \n股东权益合计 \n \n78,996,228,818.70 \n68,508,783,945.19  \n负债和股东权益总计 \n \n217,266,223,746.47 \n201,270,288,570.21  \n \n附注为财务报表的组成部分 \n \n第5 页至第161 页的财务报表由下列负责人签署： \n \n \n \n                                魏建军                                   李红栓                                   王海萍 \n法定代表人 \n \n主管会计工作负责人  \n会计机构负责人 \n \n \n \n \n172/330 \n'

```

## 封存耐克真实DEI大小写日期片段

- 开始时间（UTC）：`2026-10-03T11:30:18+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/freeze-nike-dei.py`
- 退出码：`0`

```text
{"path": "backend/var/p2-data/core-originals-v3/nke-2024.htm", "sha256": "20eac0508f34a95b82ee61226f07014e428ab8349aec9ebf8813277f18ba4c0d", "source_url": "https://www.sec.gov/Archives/edgar/data/320187/000032018724000044/nke-20240531.htm", "html_excerpt": "<ix:nonNumeric contextRef=\"c-1\" name=\"dei:EntityCentralIndexKey\" id=\"f-38\">0000320187</ix:nonNumeric>\n<ix:nonNumeric contextRef=\"c-1\" name=\"dei:DocumentType\" id=\"f-1\">10-K</ix:nonNumeric>\n<ix:nonNumeric contextRef=\"c-1\" name=\"dei:DocumentPeriodEndDate\" format=\"ixt:date-monthname-day-year-en\" id=\"f-4\"><ix:nonNumeric contextRef=\"c-1\" name=\"dei:CurrentFiscalYearEndDate\" format=\"ixt:date-monthname-day-en\" id=\"f-3\">MAY 31</ix:nonNumeric>", "expected": {"entity_key": "320187", "report_type": "10-K", "report_end": "2024-05-31", "report_end_display": "MAY 31, 2024"}}

```

## 原文身份及冻结契约回归

- 开始时间（UTC）：`2026-10-03T11:30:30+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_data_acceptance.py tests/test_p2_core_data_preparation.py -q --no-cov`
- 退出码：`1`

```text
...F.............                                                        [100%]
================================== FAILURES ===================================
____ test_original_uppercase_month_is_exact_and_invalid_month_still_fails _____

    def test_original_uppercase_month_is_exact_and_invalid_month_still_fails():
        case = json.loads(
            (ROOT / "backend/tests/fixtures/p2/dei-uppercase-original-v1.json").read_bytes()
        )
>       assert html_identity(case["html_excerpt"].encode()) == case["expected"]
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

tests\test_p2_data_acceptance.py:28:
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _

data = b'<ix:nonNumeric contextRef="c-1" name="dei:EntityCentralIndexKey" id="f-38">0000320187</ix:nonNumeric>\n<ix:nonNumeri...ontextRef="c-1" name="dei:CurrentFiscalYearEndDate" format="ixt:date-monthname-day-en" id="f-3">MAY 31</ix:nonNumeric>'

    def html_identity(data: bytes) -> dict:
        document = IdentityReader()
        document.feed(data.decode("utf-8"))
        fields = document.fields
        if any(
            len(fields.get(k, ())) != 1
            for k in ("EntityCentralIndexKey", "DocumentPeriodEndDate", "DocumentType")
        ):
>           raise ValueError("原文 DEI 主体/期末/报告类型缺失或不唯一")
E           ValueError: 原文 DEI 主体/期末/报告类型缺失或不唯一

..\scripts\p2_data_acceptance.py:93: ValueError
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=========================== short test summary info ===========================
FAILED tests/test_p2_data_acceptance.py::test_original_uppercase_month_is_exact_and_invalid_month_still_fails

```

## 修正身份核验后重新下载同一冻结名单

- 开始时间（UTC）：`2026-10-03T11:30:20+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' scripts/p2_prepare_core_data.py --selection backend/tests/fixtures/p2/p2-core-selection-v3.json --out-dir backend/var/p2-data/core-originals-v3-complete`
- 退出码：`0`

```text
aapl-2025 development ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f 原文身份通过
msft-2025 development e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 原文身份通过
jpm-2025 development 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d 原文身份通过
tsla-2024 development e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff 原文身份通过
amzn-2025 development c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 原文身份通过
gs-2025 development 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 原文身份通过
meta-2024 development a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff 原文身份通过
wmt-2025 development 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 原文身份通过
ashare-000001-2024 development 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 原文身份通过
ashare-600519-2024 development 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 原文身份通过
ashare-601318-2024 development 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 原文身份通过
ashare-600036-2024 development 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 原文身份通过
ashare-000333-2024 development b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 原文身份通过
ashare-002594-2024 development e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 原文身份通过
ashare-600276-2024 development 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc 原文身份通过
ashare-600031-2024 development 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a 原文身份通过
jnj-2024 holdout 68919622ee55591b07dca4fc653f2d01b78d2b1f7b2b4c1449d0156ec560d373 原文身份通过
nke-2024 holdout 20eac0508f34a95b82ee61226f07014e428ab8349aec9ebf8813277f18ba4c0d 原文身份通过
ashare-600690-2024 holdout cb2830d04860a0c18a491b9998c0928d1b77e740f07824a34f7543d823f7b10b 原文身份通过
ashare-601633-2024 holdout da4a2d594878268f77def8aee7e0e0ed1f9172a7fdd1414f0ff2f29d5df0f874 原文身份通过
{"status": "documents_frozen_labels_pending", "counts": {"documents": 20, "markets": {"SEC": 10, "A_SHARE": 10}, "holdout": 4, "industries": 13, "report_years": [2024, 2025]}, "errors": []}
本次核对脚本 SHA256 488c3ec5acaf5476578ebe2561bbae48aa8f76315ed9a1ce7c6843673256eae3
仅冻结报告成员；事实标签、人工审批和官方对照仍待完成。

```

## 纠正探针截断嵌套DEI片段，封存完整原文修订2

- 开始时间（UTC）：`2026-10-03T11:32:12+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' backend/var/p2-data/freeze-nike-dei-complete.py`
- 退出码：`0`

```text
{"path": "backend/var/p2-data/core-originals-v3/nke-2024.htm", "sha256": "20eac0508f34a95b82ee61226f07014e428ab8349aec9ebf8813277f18ba4c0d", "source_url": "https://www.sec.gov/Archives/edgar/data/320187/000032018724000044/nke-20240531.htm", "html_excerpt": "<ix:nonNumeric contextRef=\"c-1\" name=\"dei:EntityCentralIndexKey\" id=\"f-38\">0000320187</ix:nonNumeric>\n<ix:nonNumeric contextRef=\"c-1\" name=\"dei:DocumentType\" id=\"f-1\">10-K</ix:nonNumeric>\n<ix:nonNumeric contextRef=\"c-1\" name=\"dei:DocumentPeriodEndDate\" format=\"ixt:date-monthname-day-year-en\" id=\"f-4\"><ix:nonNumeric contextRef=\"c-1\" name=\"dei:CurrentFiscalYearEndDate\" format=\"ixt:date-monthname-day-en\" id=\"f-3\">MAY 31</ix:nonNumeric>, 2024</ix:nonNumeric>", "expected": {"entity_key": "320187", "report_type": "10-K", "report_end": "2024-05-31", "report_end_display": "MAY 31, 2024"}, "capture_correction": {"previous_path": "backend/tests/fixtures/p2/dei-uppercase-original-v1.json", "previous_sha256": "1d386a5db210d9e49c54b596904868492cdf3fd4c983ae22e6fb22b5d235a74a", "reason": "旧探针正则在嵌套DEI第一处闭标签截断；修订为按原文成对标签深度截取，保留完整外层日期，原报告字节未改。"}}

```

## 完整DEI原文片段及冻结契约复验

- 开始时间（UTC）：`2026-10-03T11:32:13+00:00`
- 工作目录：`C:\Users\wyh30\.zcode\workspace\default\fintrace\backend`
- 命令（参数按 POSIX 引号展示）：`'C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Scripts\python.exe' -m pytest tests/test_p2_data_acceptance.py tests/test_p2_core_data_preparation.py -q --no-cov`
- 退出码：`0`

```text
.................                                                        [100%]
============================== warnings summary ===============================
var\p1-full\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\wyh30\.zcode\workspace\default\fintrace\backend\var\p1-full\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html

```

## v3 原生报告独立标注重跑与新版金标准候审包（2026-10-03 续）

### SEC 标注重跑（含强生/耐克）

- 命令：`backend/.venv/Scripts/python.exe scripts/p2_annotate_sec_core.py --roster backend/var/p2-data/core-originals-v3-complete/roster.json --out-dir backend/var/p2-data/core-sec-labels-v3-complete --references-from backend/var/p2-data/core-sec-labels-v3/sec-labels.json`
- 退出码 0；**438 facts**：8 个开发成员 352 条与修订 2 已确认标签**逐字一致**（352/352）；jnj 42、nke 44；pg/pep 按名册退出。
- 代码改动：`MAIN_TABLES` 增 jnj {75,77,83,85}、nke {31,33,34}（ordinal 由概念签名定位探针独立确定，探针存 `backend/var/p2-data/locate-sec-main-tables.py`）；强生现金流量表被排版拆成两表（83: 经营+投资，85: 筹资），经 `CASHFLOW_PARTIAL_TABLES` 按独立定位 ordinal 放行；`--references-from` 缓存未命中时回退为下载（新成员 jnj/nke 照常取 companyfacts）。
- jnj（CIK 200406）/nke（320187）companyfacts 新下载并并入 references。

### PDF 标注重跑（含海尔/长城；三处原页形态与既有成员不同，全部实测定位）

- PAGES：600690 [117,118,119]、601633 [171,172]。
- 海尔 p118 为 BS 续表且**无年份词**（不重复打印表头）→ 新增 `CONTINUATION_PAGES` 继承声明页的列锚点与单位声明，proof 如实记录继承来源；p117/p119 另有标题日期行孤立"2024"（y≈393/644），成对唯一性校验拦住误配，表头窗口按实测 (250,750)。
- 海尔 p119 下半页为母公司资产负债表（其货币资金 8,721,089,765.37 与合并口径 55,583,842,589.70 同身份异值，**标注器的同身份冲突护栏当场拦下**）→ 新增 `BALANCE_SCOPE_MAX_Y` 以母公司标题 y=624 为合并段上界。
- 退出码 0；**208 facts**：5 个开发成员 132 条与修订 2 逐字一致；600690 38、601633 38；600887/601088 按名册退出。

### 修订 2 人工修正对齐

- `backend/var/p2-data/apply-revision2-case-ids.py`：三一重工两条营业总收入标签（人工修订 2 决策 total_revenue→total_operating_revenue）按原格坐标套用到重标注，case_id 对齐修订 2 命名以保跨版本失败样本对齐。
- 13 个继续成员 **484/484** 与 `p2-gold-v1-revision-2.json` 完全一致。

### 新版金标准候审包

- 命令：`backend/.venv/Scripts/python.exe scripts/p2_build_core_gold.py --roster backend/var/p2-data/core-originals-v3-complete/roster.json --sec-labels backend/var/p2-data/core-sec-labels-v3-complete/sec-labels.json --pdf-labels backend/var/p2-data/core-pdf-labels-v3-complete/pdf-labels.json --out-dir docs/reviews/p2-core-labels-v3`
- 退出码 0；**manifest SHA256 `49bf0e35ccc4d6be8b786c60732a46542324189a0a4015c6129a1815056b9bf1`**；**806 facts / 20 documents**（16 开发 + 4 新保留：jnj 42、nke 44、海尔 38、长城 38）；官方 companyfacts 对照 **438/438 match**。
- readiness：`["缺少绑定 manifest SHA256 的人工审批"]` —— 工具链已就绪，**待人工确认**（`docs/reviews/p2-core-labels-v3/human-review.md`），确认后写审批文件绑定 manifest 字节摘要，再冻结进入正式验收。
