"use client";

import { useEffect, useState, type FormEvent } from "react";

import { ProductError, productApi } from "./product-api";
import styles from "./workspace.module.css";

type Scope = "consolidated" | "parent";
type Preferences = {
  enabled: boolean;
  settings_revision: number;
  preferred_scope: Scope | null;
  scope_active: boolean;
  scope_revision: number;
};
const path = "/memory-preferences";
const scopeNames: Record<Scope, string> = { consolidated: "合并报表", parent: "母公司报表" };

export function MemoryPreferences() {
  const [view, setView] = useState<Preferences | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("");
  const [scope, setScope] = useState<Scope>("consolidated");
  const [active, setActive] = useState(true);
  const [confirmed, setConfirmed] = useState(false);

  function show(next: Preferences) {
    setView(next);
    setScope(next.preferred_scope ?? "consolidated");
    setActive(next.preferred_scope === null || next.scope_active);
    setConfirmed(false);
  }

  useEffect(() => {
    let mounted = true;
    productApi<Preferences>(path).then((next) => {
      if (mounted) show(next);
    }).catch((cause: unknown) => {
      if (mounted) setError(cause instanceof Error ? cause.message : "无法读取长期偏好。");
    }).finally(() => { if (mounted) setBusy(false); });
    return () => { mounted = false; };
  }, []);

  async function update(url: string, method: string, message: string, body?: unknown) {
    setBusy(true);
    setError("");
    setStatus("");
    try {
      show(await productApi<Preferences>(url, method, body));
      setStatus(message);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "无法更新长期偏好。");
      if (cause instanceof ProductError && cause.status === 409) {
        try {
          show(await productApi<Preferences>(path));
        } catch {
          setView(null);
        }
      }
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!view || !confirmed || busy) return;
    void update(`${path}/scope`, "PUT", "偏好已保存。", {
      value: scope, active, confirmed,
      settings_revision: view.settings_revision, scope_revision: view.scope_revision,
    });
  }

  return <section id="memory-preferences" className={styles.preferences} aria-labelledby="memory-preferences-title" aria-busy={busy}>
    <h2 id="memory-preferences-title">跨会话记忆</h2>
    <p>仅使用你确认的默认报表口径。关闭后暂停使用，删除会话仍保留偏好，可在这里单独删除。</p>
    {view && <>
      <div className="ask-actions">
        <p>跨会话记忆{view.enabled ? "已启用" : "已关闭"}。</p>
        <button type="button" className="button button--quiet" disabled={busy}
          onClick={() => void update(path, "PATCH", view.enabled ? "跨会话记忆已关闭。" : "跨会话记忆已启用。", {
            enabled: !view.enabled, settings_revision: view.settings_revision,
          })}>{view.enabled ? "关闭跨会话记忆" : "启用跨会话记忆"}</button>
      </div>
      <p>默认口径 {view.preferred_scope ? `${scopeNames[view.preferred_scope]}${view.scope_active ? "" : "（已停用）"}` : "未设置"}</p>
      {(view.enabled || view.preferred_scope !== null) && <form className={styles.controls} onSubmit={save}>
        <label className="ask-field">默认报表口径<select value={scope}
          onChange={(event) => { setScope(event.target.value as Scope); setConfirmed(false); }} disabled={busy}>
          <option value="consolidated">合并报表</option><option value="parent">母公司报表</option>
        </select></label>
        <label><input type="checkbox" checked={active} disabled={busy}
          onChange={(event) => { setActive(event.target.checked); setConfirmed(false); }} /> 启用这项偏好</label>
        <label><input type="checkbox" checked={confirmed} disabled={busy}
          onChange={(event) => setConfirmed(event.target.checked)} /> 我确认保存以上设置</label>
        <div className="ask-actions">
          <button type="submit" className="button button--primary" disabled={busy || !confirmed}>保存偏好</button>
          {view.preferred_scope && <button type="button" className="button button--quiet" disabled={busy}
            onClick={() => {
              if (window.confirm("删除已保存的默认报表口径？")) {
                void update(`${path}/scope?revision=${view.scope_revision}`, "DELETE", "偏好已删除。");
              }
            }}>删除偏好</button>}
        </div>
      </form>}
    </>}
    {busy && <p role="status">正在处理偏好设置…</p>}
    {!busy && status && <p role="status">{status}</p>}
    {error && <p role="alert">{error}</p>}
  </section>;
}
