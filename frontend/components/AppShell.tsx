"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";

import { useSession, useSessionStore } from "@/lib/auth/session";

import { SignInForm } from "./SignInForm";
import { StudyContext, type Study } from "./StudyContext";

/** 报告/回放从任务进入，保留任务上下文。 */
const NAV_ITEMS = [
  { href: "/", label: "研究首页", compactLabel: "首页", icon: "home" },
  { href: "/ask", label: "财报问答", compactLabel: "问答", icon: "ask" },
  {
    href: "/acquisitions",
    label: "财报与获取",
    compactLabel: "知识库",
    icon: "acquisitions",
  },
  { href: "/tasks", label: "任务与报告", compactLabel: "任务", icon: "tasks" },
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
  name: (typeof NAV_ITEMS)[number]["icon"] | "logout";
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
      {name === "home" ? (
        <path d="m3 10 9-7 9 7v10H3zM9 20v-6h6v6" />
      ) : name === "ask" ? (
        <path d="M21 15a3 3 0 0 1-3 3H9l-6 3V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3ZM7 8h10M7 13h7" />
      ) : name === "tasks" ? (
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
  const [study, setStudy] = useState<Study | null>(null);

  const hasOwnAccess = pathname === "/" || pathname === "/ask" ||
    pathname === "/acquisitions" || pathname === "/acquisitions/import";
  const area = pathname === "/tasks/new" ? "创建尽调" : pathname.endsWith("/replay") ? "历史回放"
    : pathname === "/acquisitions/import" ? "导入财报" : pathname.startsWith("/reports/") ? "财务尽调报告"
    : NAV_ITEMS.find((item) => item.href === pathname ||
    (item.href !== "/" && pathname.startsWith(`${item.href}/`)))?.label ??
    "研究工作台";

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        跳到主要内容
      </a>
      <aside className="sidebar" aria-label="工作台侧栏">
        <header className="sidebar__brand" aria-label="FinTrace 研究工作台">
          <span className="sidebar__mark" aria-hidden="true"><svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3 19V7h18m0 0-4 5-3-2-7 6m14-9v5"/></svg></span>
          <span className="sidebar__identity" aria-hidden="true">
            <strong>FinTrace</strong>
            <span>RESEARCH STUDIO</span>
          </span>
        </header>
        <p className="sidebar__label">工作台</p>
        <nav
          id="primary-nav"
          className="sidenav"
          aria-label="主导航"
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
        {study ? (
          <section className="sidebar-study" aria-label="本次研究">
            <p className="sidebar__label">本次研究</p>
            <div><strong>{study.name}</strong>{study.detail ? <small>{study.detail}</small> : null}</div>
          </section>
        ) : null}
        <footer className="sidebar__footer">
          {session.signedIn ? (
            <button
              type="button"
              className="sidebar__logout"
              onClick={() => store.signOut("user")}
            >
              <NavIcon name="logout" />
              <span>退出任务身份</span>
            </button>
          ) : null}
          <p>A 股非金融公司<br />年度报告研究工作台</p>
        </footer>
      </aside>
      <div className="workspace-bar">
        <Link href="/">研究工作台</Link>
        <strong>{area}</strong>
      </div>
      <main id="main" className="workspace" tabIndex={-1}>
        {/* epoch 作 key：身份切换/退出时整棵工作区重挂载，旧数据与订阅一并释放。 */}
        <StudyContext.Provider value={setStudy}>
        {hasOwnAccess ? (
          <div>{children}</div>
        ) : session.signedIn ? (
          <div key={session.epoch}>{children}</div>
        ) : (
          <SignInForm />
        )}
        </StudyContext.Provider>
      </main>
    </div>
  );
}
