"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useSessionStore } from "@/lib/auth/session";

import { initialLiveState, runLiveSession, type LiveState } from "./live";

/**
 * 把实时状态机绑定到组件生命周期：任务切换/卸载时中止在途订阅，
 * 旧会话的迟到回调被丢弃；401 由会话层清空身份。
 *
 * 首次渲染即返回该任务的初始快照状态（loading），由状态机异步推进，
 * 不在 effect 里同步 setState。
 */
export function useRunLive(runId: string | null): {
  state: LiveState | null;
  reconnect: () => void;
} {
  const store = useSessionStore();
  const [generation, setGeneration] = useState(0);
  const [entry, setEntry] = useState<{ key: string; state: LiveState } | null>(null);
  const latest = useRef<LiveState | null>(null);
  const key = runId === null ? null : `${runId}:${generation}`;

  const initial = useMemo(() => (runId === null ? null : initialLiveState(runId)), [runId]);
  const state: LiveState | null =
    runId === null || initial === null ? null : entry?.state.runId === runId ? entry.state : initial;

  useEffect(() => {
    if (runId === null || key === null) return;
    const controller = new AbortController();
    store
      .run(
        (session) =>
          runLiveSession({
            runId,
            token: session.token,
            signal: session.signal,
            previous: latest.current,
            onUpdate: (next) => {
              if (!controller.signal.aborted) {
                latest.current = next;
                setEntry({ key, state: next });
              }
            },
          }),
        controller.signal,
      )
      .catch(() => {
        // 失败原因已写入 live.failure；401 由 SessionStore 统一失效，
        // 会话中止（aborted）无需额外提示。
      });
    return () => controller.abort();
  }, [runId, key, store]);

  const reconnect = useCallback(() => setGeneration((value) => value + 1), []);
  return { state, reconnect };
}
