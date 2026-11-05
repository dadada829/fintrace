import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api/errors";
import {
  actionAvailability,
  cancelAcceptedMessage,
  commandFailureMessage,
  resumeAcceptedMessage,
} from "@/lib/tasks/command-state";

describe("写命令界面语义", () => {
  it("取消 202 只表示已登记，不显示已完成", () => {
    const message = cancelAcceptedMessage({
      run_id: "8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10",
      accepted: true,
      status: "running",
      duplicate: false,
      cancel_requested_at: "2026-11-04T10:00:00+00:00",
      detail: {},
    });
    expect(message).toContain("已登记");
    expect(message).not.toContain("已取消");
  });

  it("重复取消返回 duplicate 时有独立说明", () => {
    const message = cancelAcceptedMessage({
      run_id: "8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10",
      accepted: true,
      status: "running",
      duplicate: true,
      cancel_requested_at: "2026-11-04T10:00:00+00:00",
      detail: {},
    });
    expect(message).toContain("此前已登记");
  });

  it("恢复受理显示基线版本且不宣称成功", () => {
    const message = resumeAcceptedMessage(
      {
        run_id: "8a1d5f7c-0d1e-4a3b-9c2f-6b5a4d3e2f10",
        accepted: true,
        status: "running",
        duplicate: false,
        detail: { accepted_version: 8 },
      },
      7,
    );
    expect(message).toContain("v7");
    expect(message).toContain("v8");
    expect(message).toContain("不表示恢复成功");
  });

  it("响应丢失时创建/取消/恢复给出不同的恢复路径", () => {
    const network = new ApiError({ kind: "network", message: "无法连接服务" });
    const create = commandFailureMessage("create", network);
    const cancel = commandFailureMessage("cancel", network);
    const resume = commandFailureMessage("resume", network);
    expect(create).toContain("不要重复新建");
    expect(cancel).toContain("重新读取服务器状态");
    expect(resume).toContain("同一请求身份");
    expect(new Set([create, cancel, resume]).size).toBe(3);
  });

  it("409 与权限失败有可理解的原因", () => {
    expect(
      commandFailureMessage("resume", new ApiError({ kind: "conflict", message: "版本冲突" })),
    ).toContain("重新读取");
    expect(
      commandFailureMessage("cancel", new ApiError({ kind: "forbidden", message: "缺少权限" })),
    ).toContain("没有执行该命令的权限");
  });

  it("按钮可用性只来自服务端 allowed_operations", () => {
    expect(
      actionAvailability({ allowed_operations: ["cancel"], status: "running" }),
    ).toEqual({ cancel: true, resume: false, cancelRegistered: false });
    expect(
      actionAvailability({
        allowed_operations: ["cancel", "resume"],
        status: "running",
        cancel_requested_at: "2026-11-04T10:00:00+00:00",
      }),
    ).toEqual({ cancel: true, resume: true, cancelRegistered: true });
    expect(actionAvailability({ allowed_operations: [], status: "succeeded" })).toEqual({
      cancel: false,
      resume: false,
      cancelRegistered: false,
    });
  });
});
