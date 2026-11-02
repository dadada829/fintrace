"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useSession, useSessionStore } from "@/lib/auth/session";

import { SignInForm } from "./SignInForm";

/** 主导航只列出已交付的页面；报告/回放从任务进入，审批页随 F3 交付后加入。 */
const NAV_ITEMS = [{ href: "/tasks", label: "任务" }] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const session = useSession();
  const store = useSessionStore();
  const [navOpen, setNavOpen] = useState(false);

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        跳到主要内容
      </a>
      <header className="topbar">
        {session.signedIn ? (
          <button
            type="button"
            className="button topbar__menu"
            aria-expanded={navOpen}
            aria-controls="primary-nav"
            onClick={() => setNavOpen((open) => !open)}
          >
            导航
          </button>
        ) : null}
        <span className="topbar__brand">FinTrace 尽调工作台</span>
        {session.signedIn ? (
          <button type="button" className="button" onClick={() => store.signOut("user")}>
            退出
          </button>
        ) : null}
      </header>
      <nav
        id="primary-nav"
        className={`sidenav${navOpen ? " sidenav--open" : ""}`}
        aria-label="主导航"
        hidden={!session.signedIn}
      >
        <ul>
          {NAV_ITEMS.map((item) => {
            const current =
              item.href === "/tasks"
                ? pathname === "/tasks" ||
                  pathname.startsWith("/tasks/") ||
                  pathname.startsWith("/reports/")
                : pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <li key={item.href}>
                <Link
                  href={item.href}
                  aria-current={current ? "page" : undefined}
                  onClick={() => setNavOpen(false)}
                >
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <main id="main" className="workspace" tabIndex={-1}>
        {/* epoch 作 key：身份切换/退出时整棵工作区重挂载，旧数据与订阅一并释放。 */}
        {session.signedIn ? <div key={session.epoch}>{children}</div> : <SignInForm />}
      </main>
    </div>
  );
}
