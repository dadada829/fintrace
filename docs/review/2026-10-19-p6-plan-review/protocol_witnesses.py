"""方案的三类逻辑反例；不是 P6 实现或数据库并发实测。"""

from __future__ import annotations

import hashlib
import json
import sys
from itertools import permutations


def chain(payloads: list[str]) -> list[str]:
    hashes = ["trusted-genesis"]
    for seq, payload in enumerate(payloads, 1):
        material = json.dumps([seq, hashes[-1], payload], separators=(",", ":"))
        hashes.append(hashlib.sha256(material.encode()).hexdigest())
    return hashes


def signer_witness() -> dict:
    original = chain(["record-a", "record-b"])
    replacement = chain(["changed-a", "record-b", "record-c"])
    old_seq = len(original) - 1
    monotonic_accepts = len(replacement) - 1 > old_seq
    extension_accepts = monotonic_accepts and replacement[old_seq] == original[-1]
    if not monotonic_accepts or extension_accepts:
        raise ValueError("未复现递增序号与可信前缀的区别")
    return {
        "sequence_only_accepts_rewritten_history": monotonic_accepts,
        "trusted_prefix_check_rejects": not extension_accepts,
    }


def resource_witness() -> dict:
    unsafe = []
    # 两个 run 的锁不共享；穷举删除检查、另一 run 加 pin、删除提交的顺序。
    for order in permutations(("check_delete", "create_pin", "commit_delete")):
        if order.index("commit_delete") < order.index("check_delete"):
            continue
        exists, pin, may_delete = True, False, False
        for action in order:
            if action == "check_delete":
                may_delete = exists and not pin
            elif action == "create_pin":
                pin = exists
            elif may_delete:
                exists = False
        if pin and not exists:
            unsafe.append(order)
    if unsafe != [("check_delete", "create_pin", "commit_delete")]:
        raise ValueError("资源竞态的枚举结果发生变化")
    outcomes = []
    # 共享资源锁将两个操作串行化：先 pin 则拒删，先删则拒 pin。
    for order in permutations(("pin_transaction", "delete_transaction")):
        exists, pin = True, False
        for action in order:
            if action == "pin_transaction":
                pin = exists
            elif not pin:
                exists = False
        if pin and not exists:
            raise ValueError("共享资源锁顺序仍存在删除冲突")
        outcomes.append({"order": order, "resource_exists": exists, "pin": pin})
    return {"run_locks_only_counterexample": unsafe, "resource_lock_orders": outcomes}


def lineage_witness() -> dict:
    business, rejected_child, sibling = "business", "rejected-child", "new-sibling"
    immediate_parent = {rejected_child: business, sibling: business}
    local_denials = {(rejected_child, "report-delivery")}
    parent_only_blocked = any(
        (scope, "report-delivery") in local_denials
        for scope in (sibling, immediate_parent[sibling])
    )
    authority = {business: business, rejected_child: business, sibling: business}
    inherited_denials = {(authority[rejected_child], "report-delivery")}
    authority_blocked = (authority[sibling], "report-delivery") in inherited_denials
    if parent_only_blocked or not authority_blocked:
        raise ValueError("未复现直接父关系与权威来源范围的区别")
    return {
        "immediate_parent_only_misses_rejected_sibling": not parent_only_blocked,
        "server_authority_scope_blocks": authority_blocked,
    }


if __name__ == "__main__":
    sys.stdout.write(
        json.dumps(
            {
                "scope": "abstract_protocol_witnesses_only",
                "audit_extension": signer_witness(),
                "resource_serialization": resource_witness(),
                "denial_lineage": lineage_witness(),
                "p6_runtime_executed": False,
                "model_send_attempts": 0,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
