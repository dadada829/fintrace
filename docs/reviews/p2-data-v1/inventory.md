# P2 归档年报数据验收

## 运行记录

| 日期 | 代码版本 | 策略或配置 | 一句话结论 |
|---|---|---|---|
| 2026-10-02T14:14:55.573641+00:00 | `54e8ad0560a0d598afe97ebd2775dcbb4d533fea` + 数据验收脚本 | 只读原文、metadata与消费历史 | 完整性 failed；核心准备度 incomplete |

## 汇总

```json
{
  "schema_version": "p2-data-inventory-v1",
  "duplicates": [
    {
      "identity": [
        "SEC",
        "789019",
        "2025-06-30"
      ],
      "paths": [
        "backend/var/samples/html/msft-10k.htm",
        "backend/var/samples/holdout/msft-2025-06-30.htm"
      ],
      "same_bytes": false
    }
  ],
  "errors": [
    {
      "path": "backend/var/samples/html-new/jd-20f.htm",
      "reason": "缺少官方 SEC 原报告 URL"
    },
    {
      "path": "backend/var/samples/html-new/ko-10k.htm",
      "reason": "缺少官方 SEC 原报告 URL"
    },
    {
      "path": "backend/var/samples/html-new/nvda-10k.htm",
      "reason": "缺少官方 SEC 原报告 URL"
    }
  ],
  "counts": {
    "archived_source_files": 41,
    "source_files": 38,
    "unique_reports": 37,
    "markets": {
      "SEC": 17,
      "A_SHARE": 20
    },
    "unseen_holdout": 0,
    "without_prior_byte_hash": 7
  },
  "scope": "SEC HTML/A股 PDF 年报；季度、港股与 PDF 孪生件单列，不凑核心原报告数",
  "human_approval": "未制作 P2 事实人工审批",
  "data_readiness": "incomplete",
  "integrity_status": "failed"
}
```

## 原报告清单

| 文件 | 市场 | 主体 | 期末 | SHA256 | 已消费 |
|---|---|---|---|---|---|
| backend/var/samples/html/aapl-10k.htm | SEC | 320193 | 2025-09-27 | ea53d6054844f0754bdc4f32c1aa30484991e81e4f2811de14d78321157f700f | True |
| backend/var/samples/html/baba-20f.htm | SEC | 1577552 | 2025-03-31 | 60203f3236b88704f60fa5c07714427c4abb01dbc1b76f00e8fd784cdce6c1b1 | True |
| backend/var/samples/html/jpm-10k.htm | SEC | 19617 | 2025-12-31 | 590d8842517749f8269017ea099d29ceed5da96fb4d202553c40af25feb03b2d | True |
| backend/var/samples/html/msft-10k.htm | SEC | 789019 | 2025-06-30 | e7b538015f78cb0428ee2711946dd3787ca41024f3c93b4f6fdacc453446f4d5 | True |
| backend/var/samples/html/tsla-10k.htm | SEC | 1318605 | 2024-12-31 | e6122f15e548b7eec7e1ce101981ed63b1c4a0cba8bb7801c74b3fe8d18346ff | True |
| backend/var/samples/html-new/amzn-10k.htm | SEC | 1018724 | 2025-12-31 | c2556b14dd916f18bda9c13e40b63d7cd4de8bb30b225704337b8caab6e56ad3 | True |
| backend/var/samples/html-new/gs-10k.htm | SEC | 886982 | 2025-12-31 | 451cf573e5e6a7f1b4970a6fcaa9148c54e087a51664017e6c0fe958551b3141 | True |
| backend/var/samples/holdout/aapl-2022-09-24.htm | SEC | 320193 | 2022-09-24 | f1b51322960d6239e36bd850f18ed7bc6191d08bd6305b727819949331a488a9 | True |
| backend/var/samples/holdout/aapl-2023-09-30.htm | SEC | 320193 | 2023-09-30 | c7c6a2d84672d78ffa6557b3e3af6c6c0edc2ca97ca7bdace97b725d24aa7747 | True |
| backend/var/samples/holdout/aapl-2024-09-28.htm | SEC | 320193 | 2024-09-28 | 5576dfea21529b1d1db92aa23b9fa01dc85e35d82df91e229225e16c0e4a0634 | True |
| backend/var/samples/holdout/jpm-2023-12-31.htm | SEC | 19617 | 2023-12-31 | 9277b4e0b02e365ab5a8262207b3809ea6f3017b3d39c4f36dc6d313144600bb | True |
| backend/var/samples/holdout/jpm-2024-12-31.htm | SEC | 19617 | 2024-12-31 | fe02d700ffd4030451b738d6dfb4a14285dbbf8663c69905d5e039404df59635 | True |
| backend/var/samples/holdout/msft-2023-06-30.htm | SEC | 789019 | 2023-06-30 | 5e4c952b13bff5777e42168baaac319dfa004523052f459b6b13a4dcc959d186 | True |
| backend/var/samples/holdout/msft-2024-06-30.htm | SEC | 789019 | 2024-06-30 | c1296771e7872be97c04f79db9156f497acbea9a8beca800b3b0dcabd74b5681 | True |
| backend/var/samples/holdout/msft-2025-06-30.htm | SEC | 789019 | 2025-06-30 | 2951b331db559184e07cb8772111bc88d8a4e2d2761a1d7954c9a04881480d36 | True |
| backend/var/samples/p1-unseen/cost-2025.htm | SEC | 909832 | 2025-08-31 | 9b7e33875bae691eca5b035cd46160360961d285d1932e2b21ff5bf778739e00 | True |
| backend/var/samples/p1-unseen/meta-2024.htm | SEC | 1326801 | 2024-12-31 | a03fad5e6660986b164d1209fc012fe3825d4bba0ee417a61fdddd1040730fff | True |
| backend/var/samples/p1-unseen/wmt-2025.htm | SEC | 104169 | 2025-01-31 | 9a0aac48b456f1f2d9738950dfed6430b188ef69c4fade73bea4e3f891fcd893 | True |
| backend/var/samples/a-share/000001-2023-annual.pdf | A_SHARE | 000001 | 2023-12-31 | 8561144288e31ff5cce0789723233335749df2183305999d097b67a1df46d7bd | True |
| backend/var/samples/a-share/000001-annual.pdf | A_SHARE | 000001 | 2024-12-31 | 77d98b2636f31c0a546728637d99da85d00c4d1783e1372b090a753ad46e14f1 | True |
| backend/var/samples/a-share/000333-2023-annual.pdf | A_SHARE | 000333 | 2023-12-31 | 22f4915d91ada74a37eab8d074aef4c15420f3b1a8b5f5bd5777c00f97d58b86 | True |
| backend/var/samples/a-share/000333-annual.pdf | A_SHARE | 000333 | 2024-12-31 | b17a9b9b84bca1d2a4e4a3cadc5dd5ba5c85e3f1fd2d758acd3315b5b040ecd9 | True |
| backend/var/samples/a-share/000858-2023-annual.pdf | A_SHARE | 000858 | 2023-12-31 | 1aab0efbe751c145990ac9652c3aff165452ee060bf22a0fe0412996a55e8566 | True |
| backend/var/samples/a-share/000858-annual.pdf | A_SHARE | 000858 | 2024-12-31 | b737191a758994a35e9442d46847de771fe48b758feb9a7f35601def922435e7 | True |
| backend/var/samples/a-share/002594-2023-annual.pdf | A_SHARE | 002594 | 2023-12-31 | 959b00a12055470a63962303d90557dca90e84d104d92025aeb70805aa7cc036 | True |
| backend/var/samples/a-share/002594-annual.pdf | A_SHARE | 002594 | 2024-12-31 | e9c2d7fdd088e151ccb6c8ad3d95587b2b014b10f2c9731508d23ce07fde4de3 | True |
| backend/var/samples/a-share/300750-2023-annual.pdf | A_SHARE | 300750 | 2023-12-31 | 6081f0377617dddb82f900569d6458c278a7ab26697b34c87684188eac083471 | True |
| backend/var/samples/a-share/300750-annual.pdf | A_SHARE | 300750 | 2024-12-31 | b4f1713d7b821eb076c102711d177fe942ccc2bc8dd171ae5d7a95799a65b0ad | True |
| backend/var/samples/a-share/600031-2023-annual.pdf | A_SHARE | 600031 | 2023-12-31 | 4cab0da4413e97becc91cac969d4cd19dc0fb87d8645d750424e1bdf600ebee9 | True |
| backend/var/samples/a-share/600031-annual.pdf | A_SHARE | 600031 | 2024-12-31 | 09b21df2cef24fd85b4efa625579138241ae1de4fa7ad4f2c9fcef0c694a0d1a | True |
| backend/var/samples/a-share/600036-2023-annual.pdf | A_SHARE | 600036 | 2023-12-31 | 948a390b579a8d46f281d3f88a346b4388f1bb6b82a90db61d5cd48b4627598a | True |
| backend/var/samples/a-share/600036-annual.pdf | A_SHARE | 600036 | 2024-12-31 | 44a8759c94e1ba92f1d96897ca3778592d9a7eb33b53420c19268f0b140d81c3 | True |
| backend/var/samples/a-share/600276-2023-annual.pdf | A_SHARE | 600276 | 2023-12-31 | 4fe601137654acbb46898486bb61501678ba952426e66e7b0efbbd8fa48639cc | True |
| backend/var/samples/a-share/600276-annual.pdf | A_SHARE | 600276 | 2024-12-31 | 7fad40fef23755f81ce5322f45483ea257ef026ebf1f7f5655c8d5998d7049fc | True |
| backend/var/samples/a-share/600519-2023-annual.pdf | A_SHARE | 600519 | 2023-12-31 | 2125ff97a452ea79b0d784e2432f7d224b6aecc330b644b593477d69e22f4ed1 | True |
| backend/var/samples/a-share/600519-annual.pdf | A_SHARE | 600519 | 2024-12-31 | 5299f4940e2ce4e91084b73dc457d558b9d335fa76fbfee6227e4254eb7f4a30 | True |
| backend/var/samples/a-share/601318-2023-annual.pdf | A_SHARE | 601318 | 2023-12-31 | f55538814200d77a61492ba216e45508f487064207bca6a4d90c7b55add43823 | True |
| backend/var/samples/a-share/601318-annual.pdf | A_SHARE | 601318 | 2024-12-31 | 6ffff1cade59c64c8178494c083cac8a4011ef5ae2fed32f85dd488a64a809b2 | True |

没有既存 hash 的旧 sidecar 只能核对本次原文身份，不能倒推下载当时字节未变。
P1 holdout 已有消费记录；旧 samples/holdout 已进入 P2 评测。两者均不能作为当前未见保留集。
