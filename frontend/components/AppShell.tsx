"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { useSession, useSessionStore } from "@/lib/auth/session";

import { SignInForm } from "./SignInForm";

/** 报告/回放从任务进入，保留任务上下文。 */
const NAV_ITEMS = [
  { href: "/tasks", label: "任务", compactLabel: "任务", icon: "tasks" },
  {
    href: "/acquisitions",
    label: "年报获取",
    compactLabel: "年报",
    icon: "acquisitions",
  },
  {
    href: "/approvals",
    label: "审批与签核",
    compactLabel: "审批",
    icon: "approvals",
  },
] as const;

function NavIcon({
  name,
}: {
  name: "tasks" | "acquisitions" | "approvals" | "logout";
}) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {name === "tasks" ? (
        <>
          <rect x="4" y="3" width="16" height="18" rx="3" />
          <path d="m8 9 1 1 2-2M14 9h2M8 15h8" />
        </>
      ) : name === "acquisitions" ? (
        <>
          <path d="M14 3H5v18h14V8l-5-5Z" />
          <path d="M14 3v5h5M12 11v6m-3-3 3 3 3-3" />
        </>
      ) : name === "approvals" ? (
        <>
          <path d="m12 3 8 3v6c0 4-4 7-8 9-4-2-8-5-8-9V6l8-3Z" />
          <path d="m8.5 12 2.5 2.5 4.5-5" />
        </>
      ) : (
        <>
          <path d="M10 4H5v16h5M9 12h12m-4-4 4 4-4 4" />
        </>
      )}
    </svg>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const session = useSession();
  const store = useSessionStore();

  if (pathname === "/ask") return children;

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        跳到主要内容
      </a>
      <aside className="sidebar" aria-label="工作台侧栏">
        <header className="sidebar__brand" aria-label="FinTrace 尽调工作台">
          <span className="sidebar__mark" aria-hidden="true">
            F
          </span>
          <span className="sidebar__identity" aria-hidden="true">
            <strong>FinTrace</strong>
            <span>尽调工作台</span>
          </span>
        </header>
        <nav
          id="primary-nav"
          className="sidenav"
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
                  : pathname === item.href ||
                    pathname.startsWith(`${item.href}/`);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={current ? "page" : undefined}
                    aria-label={item.label}
                    title={item.label}
                  >
                    <NavIcon name={item.icon} />
                    <span className="sidenav__label">{item.label}</span>
                    <span className="sidenav__compact-label" aria-hidden="true">
                      {item.compactLabel}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <footer className="sidebar__footer">
          {session.signedIn ? (
            <button
              type="button"
              className="sidebar__logout"
              onClick={() => store.signOut("user")}
            >
              <NavIcon name="logout" />
              <span>退出</span>
            </button>
          ) : null}
        </footer>
      </aside>
      <main id="main" className="workspace" tabIndex={-1}>
        {/* epoch 作 key：身份切换/退出时整棵工作区重挂载，旧数据与订阅一并释放。 */}
        {session.signedIn ? (
          <div key={session.epoch}>{children}</div>
        ) : (
          <SignInForm />
        )}
      </main>
    </div>
  );
}
