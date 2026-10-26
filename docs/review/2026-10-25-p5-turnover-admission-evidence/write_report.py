"""仅从已验最终结果生成精确实施记录，不以进行中的观察充当验收。"""

# ruff: noqa: E501 -- 生成 Markdown 的完整中文段落与表格行，保留展示字节。

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from source import BASE, ROOT, write_new


def main():
    result = json.loads((BASE / "summary.json").read_bytes())
    if result["status"] != "actual_engineering_admission_and_independent_readback_passed":
        raise ValueError("仅生成最终有效结果")
    count = result["counts"]
    lines = [
        "# P5 五项周转的真实工程输入准入",
        "",
        "日期：2026-10-26。本批沿用 2026-10-25 的准备标识，不替换旧批次或冻结文件。",
        "",
        f"已以真实工程账户完成十原件摄取、十九条事实、三份快照及五组周转重放，负责人用独立 reader 逐字回查通过。产品版本 `{result['producer_commit']}` 的完整后端门禁通过；本批关闭固定五案的事实与快照输入子项，业务阈值和正式阶段仍开放。",
        "",
        "| 验收项 | 最终有效结果 |",
        "| --- | --- |",
        f"| 新专用库 | `{result['database']}`，原生来源／事实保留，未借用旧库 |",
        f"| 实际原生摄取 | {count['ingest_jobs']} 成功作业、{count['documents']} 原件、{count['tables']} 表、{count['table_cells']} 格、{count['blocks']} 块、{count['chunks']} 切片 |",
        f"| 事实裁决 | 三主体、{result['committer_written']} 写入、{result['committer_duplicates']} 同值重复；缺口／未解源格／冲突拒收／替换均 0 |",
        "| 快照与算式 | Microsoft 7、Oracle 5、Walmart 7 条事实；3 快照、0 快照缺口，5 组公式及共享身份通过 |",
        f"| 实际工程身份 | `{result['actual_engineering_actor']['name']}`，SID 后缀 1011，两个真实 Python 进程核验，退出码 0 |",
        "| 独立回查 | 负责人 SID 后缀 1003，限定 reader 无 INSERT 权限，只读事务；原件及三快照逐字匹配，环境指纹一致 |",
        f"| 定向验收 | {result['tests']['preflight-tests']['tests']} 预检＋{result['tests']['snapshot-tests']['tests']} 快照检查；失败、错误和跳过各 0 |",
        f"| 运行包 | {result['transfer_files']} 个传输文件，逐项摘要绑定；原件及受限凭证在 private，维护凭证未复制 |",
        "",
        "| 案例 | 规则 | 前期→本期周转天数 | 变化（天） |",
        "| --- | --- | ---: | ---: |",
    ]
    for record in result["calculation"]["comparisons"]:
        lines.append(
            f"| {record['display_id']} | {record['rule_code']} | {Decimal(record['prior_days']):.4f}→{Decimal(record['current_days']):.4f} | {Decimal(record['delta_days']):+.4f} |"
        )
    lines.extend(
        [
            "",
            "金额按原始百万 USD 值和倍率保存，平均余额使用真实三时点，两期分母使用准确完整年度及实际天数。Decimal28 与独立 Fraction 均从真实快照复算，顺序舍入差额逐案保存，不作为业务容差。相邻年度共用余额和收入／成本时使用相同 fact_id；Oracle 同值余额按固定顺序保留较早原件，后一处计一次重复。",
            "",
            "来源绑定沿 Fact.source_cell_id→TableCell→Table→Document 实际关联核验；没有添加平行事实写入口。本批只选择固定案例需要的 20 个原生候选，不是整报自动抽取覆盖率成绩，也未执行完整业务规则报告或签核。",
            "",
            "工程准备的首份预检发现脚本误用 Fact.document_id，已在建库前拦住；修正真实关联并补三项源格误配回归，最终 32 项预检通过，首次失败报告保留 private。启动命令只提交一次，等待工程目录收据后再验包放行；没有重建库或重复摄取。",
            "",
            "重启中断后，钩子保存的五个跟踪文件和八个隔离文件均已恢复，13 项哈希逐一一致；随后完成新的完整产品门禁。此前换行修正及中断日志保留，不作为最终成功。产品源码及依赖在本批工程验收期间未变，复用该门禁，不再重复全量后端测试。",
            "",
            "原五项“值得提醒 已核对原文”意见按实际原话绑定；新事实及快照映射单列，旧签收没有迁移。Gold 保持 74（36 正／38 负），本批新增 Gold 0；T2/T4 的下降提醒仍暂缓单侧标签，不转负例。新增来源家族、向量和模型发送均为 0，阈值未选。",
            "",
            "本次不抵扣原 M4 默认口径来源台账的 7 项未评估，不把六公司旧 36／17 台账与三目标 18／7 子集混合。R10 画像／政策、B1 明确解冻、P3/P4、M4/M5 和生产仍开放；其他并行修改完整保留，阶段提交仅本地、未 push。",
            "",
            "证据与复跑入口：[证据说明](../review/2026-10-25-p5-turnover-admission-evidence/README.md)、[机器汇总](../review/2026-10-25-p5-turnover-admission-evidence/summary.json)、[输入身份映射](../review/2026-10-25-p5-turnover-admission-evidence/input-identity-map.json)。",
            "",
        ]
    )
    target = ROOT / "docs/implementation/2026-10-26-p5-turnover-admission.md"
    write_new(target, "\n".join(lines).encode())
    sys.stdout.write(str(target) + "\n")


if __name__ == "__main__":
    main()
