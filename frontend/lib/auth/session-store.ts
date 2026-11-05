/**
 * 内存会话（方案 §6.1）：
 * - 令牌只存在于本对象的内存字段；不写 URL、Web Storage、Cookie 或日志；
 * - 每次登录/退出/失效都推进 epoch，并中止旧 epoch 的全部在途请求；
 * - 旧 epoch 迟到的响应一律丢弃（以 aborted 失败），不能污染新身份的视图；
 * - 401 立即清空会话并停止自动重试，由用户重新认证。
 */
import { ApiError, isApiError } from "../api/errors";

export const MIN_TOKEN_LENGTH = 32;
export const MAX_TOKEN_LENGTH = 512;
const TOKEN_RE = /^[A-Za-z0-9_\-.=+/]+$/;

export type SignOutReason = "user" | "expired";

export interface SessionSnapshot {
  readonly signedIn: boolean;
  readonly epoch: number;
  readonly notice: SignOutReason | null;
}

export interface SessionCall {
  token: string;
  signal: AbortSignal;
}

/** 与后端 identity.token_digest 一致的格式预检；真伪只由服务端判定。 */
export function tokenFormatError(token: string): string | null {
  if (token.length < MIN_TOKEN_LENGTH) return `令牌至少 ${MIN_TOKEN_LENGTH} 个字符`;
  if (token.length > MAX_TOKEN_LENGTH) return `令牌不得超过 ${MAX_TOKEN_LENGTH} 个字符`;
  if (!TOKEN_RE.test(token)) return "令牌包含不允许的字符";
  return null;
}

export class SessionStore {
  #token: string | null = null;
  #snapshot: SessionSnapshot = { signedIn: false, epoch: 0, notice: null };
  #inflight = new Set<AbortController>();
  #listeners = new Set<() => void>();

  subscribe = (listener: () => void): (() => void) => {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  };

  getSnapshot = (): SessionSnapshot => this.#snapshot;

  get inflightCount(): number {
    return this.#inflight.size;
  }

  signIn(rawToken: string): void {
    const token = rawToken.trim();
    const problem = tokenFormatError(token);
    if (problem) throw new Error(problem);
    this.#reset(token, null);
  }

  signOut(reason: SignOutReason = "user"): void {
    this.#reset(null, reason);
  }

  /** 在当前身份下执行请求；身份切换时中止，并丢弃迟到结果。 */
  async run<T>(call: (session: SessionCall) => Promise<T>, outer?: AbortSignal): Promise<T> {
    const token = this.#token;
    if (token === null) {
      throw new ApiError({ kind: "unauthorized", status: 401, message: "尚未认证" });
    }
    const epoch = this.#snapshot.epoch;
    const controller = new AbortController();
    const onOuterAbort = () => controller.abort();
    if (outer?.aborted) controller.abort();
    outer?.addEventListener("abort", onOuterAbort, { once: true });
    this.#inflight.add(controller);
    try {
      const result = await call({ token, signal: controller.signal });
      if (controller.signal.aborted || epoch !== this.#snapshot.epoch) {
        throw new ApiError({ kind: "aborted", message: "身份或视图已变化，结果已丢弃" });
      }
      return result;
    } catch (error) {
      if (controller.signal.aborted || epoch !== this.#snapshot.epoch) {
        throw new ApiError({ kind: "aborted", message: "身份或视图已变化，结果已丢弃" });
      }
      if (isApiError(error) && error.kind === "unauthorized") {
        this.signOut("expired");
      }
      throw error;
    } finally {
      outer?.removeEventListener("abort", onOuterAbort);
      this.#inflight.delete(controller);
    }
  }

  #reset(token: string | null, notice: SignOutReason | null): void {
    for (const controller of this.#inflight) controller.abort();
    this.#inflight.clear();
    this.#token = token;
    this.#snapshot = {
      signedIn: token !== null,
      epoch: this.#snapshot.epoch + 1,
      notice,
    };
    for (const listener of this.#listeners) listener();
  }
}
