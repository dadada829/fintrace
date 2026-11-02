"use client";

import { createContext, useContext, useState, useSyncExternalStore, type ReactNode } from "react";

import { SessionStore, type SessionSnapshot } from "./session-store";

const SessionContext = createContext<SessionStore | null>(null);

const SIGNED_OUT: SessionSnapshot = { signedIn: false, epoch: 0, notice: null };

export function SessionProvider({ children }: { children: ReactNode }) {
  // 每个浏览器标签页一份内存会话；刷新即丢失，需要重新认证（已知取舍）。
  const [store] = useState(() => new SessionStore());
  return <SessionContext.Provider value={store}>{children}</SessionContext.Provider>;
}

export function useSessionStore(): SessionStore {
  const store = useContext(SessionContext);
  if (!store) throw new Error("SessionProvider 缺失");
  return store;
}

export function useSession(): SessionSnapshot {
  const store = useSessionStore();
  return useSyncExternalStore(store.subscribe, store.getSnapshot, () => SIGNED_OUT);
}
