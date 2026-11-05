import { describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/errors";
import { SessionStore, tokenFormatError } from "@/lib/auth/session-store";

const TOKEN_A = "session-token-a-0123456789abcdef-0123456789";
const TOKEN_B = "session-token-b-0123456789abcdef-0123456789";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

describe("令牌格式预检（与后端 token_digest 一致）", () => {
  it.each([
    ["过短", "short", "至少"],
    ["过长", "x".repeat(513), "不得超过"],
    ["含空格", `${"a".repeat(40)} space`, "不允许"],
  ])("%s 的令牌被拒绝", (_label, token, message) => {
    expect(tokenFormatError(token)).toContain(message);
  });

  it("合法令牌通过", () => {
    expect(tokenFormatError(TOKEN_A)).toBeNull();
  });
});

describe("SessionStore 内存会话", () => {
  it("未认证时不发请求", async () => {
    const store = new SessionStore();
    const call = vi.fn();
    await expect(store.run(call)).rejects.toMatchObject({ kind: "unauthorized" });
    expect(call).not.toHaveBeenCalled();
  });

  it("请求获得当前令牌；登录推进 epoch 并通知订阅者", async () => {
    const store = new SessionStore();
    const listener = vi.fn();
    store.subscribe(listener);
    store.signIn(`  ${TOKEN_A}  `);
    expect(store.getSnapshot()).toEqual({ signedIn: true, epoch: 1, notice: null });
    expect(listener).toHaveBeenCalledTimes(1);
    await expect(store.run(async ({ token }) => token)).resolves.toBe(TOKEN_A);
  });

  it("退出时中止在途请求，迟到结果被丢弃", async () => {
    const store = new SessionStore();
    store.signIn(TOKEN_A);
    const gate = deferred<string>();
    let seen: AbortSignal | null = null;
    const pending = store.run(async ({ signal }) => {
      seen = signal;
      return gate.promise;
    });
    expect(store.inflightCount).toBe(1);
    store.signOut("user");
    expect((seen as AbortSignal | null)?.aborted).toBe(true);
    gate.resolve("late-data");
    await expect(pending).rejects.toMatchObject({ kind: "aborted" });
    expect(store.inflightCount).toBe(0);
    expect(store.getSnapshot().signedIn).toBe(false);
  });

  it("身份切换：旧身份的迟到响应不会交给新视图", async () => {
    const store = new SessionStore();
    store.signIn(TOKEN_A);
    const gate = deferred<string>();
    const old = store.run(async () => gate.promise);
    store.signIn(TOKEN_B);
    gate.resolve("A 的数据");
    await expect(old).rejects.toMatchObject({ kind: "aborted" });
    await expect(store.run(async ({ token }) => token)).resolves.toBe(TOKEN_B);
  });

  it("401 清空会话并标记 expired，不自动重试", async () => {
    const store = new SessionStore();
    store.signIn(TOKEN_A);
    const call = vi.fn(async () => {
      throw new ApiError({ kind: "unauthorized", status: 401, message: "未认证或凭证无效" });
    });
    await expect(store.run(call)).rejects.toMatchObject({ kind: "unauthorized" });
    expect(call).toHaveBeenCalledTimes(1);
    expect(store.getSnapshot()).toMatchObject({ signedIn: false, notice: "expired" });
    await expect(store.run(call)).rejects.toMatchObject({ kind: "unauthorized" });
    expect(call).toHaveBeenCalledTimes(1);
  });

  it("403 不清空会话（缺能力 ≠ 凭证失效）", async () => {
    const store = new SessionStore();
    store.signIn(TOKEN_A);
    await expect(
      store.run(async () => {
        throw new ApiError({ kind: "forbidden", status: 403, message: "缺少权限" });
      }),
    ).rejects.toMatchObject({ kind: "forbidden" });
    expect(store.getSnapshot().signedIn).toBe(true);
  });

  it("外部 signal 中止（切换视图）同样丢弃结果", async () => {
    const store = new SessionStore();
    store.signIn(TOKEN_A);
    const outer = new AbortController();
    const gate = deferred<string>();
    const pending = store.run(async () => gate.promise, outer.signal);
    outer.abort();
    gate.resolve("late");
    await expect(pending).rejects.toMatchObject({ kind: "aborted" });
    expect(store.getSnapshot().signedIn).toBe(true);
  });
});
