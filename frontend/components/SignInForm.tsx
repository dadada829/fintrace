"use client";

import { useId, useState, type FormEvent } from "react";

import { useSession, useSessionStore } from "@/lib/auth/session";
import { tokenFormatError } from "@/lib/auth/session-store";

export function SignInForm() {
  const store = useSessionStore();
  const { notice } = useSession();
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const inputId = useId();
  const errorId = useId();
  const titleId = useId();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = value.trim();
    const problem = tokenFormatError(token);
    if (problem) {
      setError(problem);
      return;
    }
    setValue("");
    setError(null);
    store.signIn(token);
  }

  return (
    <section className="signin" aria-labelledby={titleId}>
      <h1 id={titleId}>操作者认证</h1>
      <p>
        使用运维登记的操作者令牌。令牌只保存在当前标签页内存中，刷新或关闭页面后需要重新认证；
        权限以服务器判定为准。
      </p>
      {notice === "expired" ? (
        <p className="status status--warning" role="alert">
          会话失效：服务器拒绝了当前令牌，已清除页面数据。
        </p>
      ) : null}
      <form onSubmit={submit} noValidate autoComplete="off">
        <label htmlFor={inputId}>操作者令牌</label>
        <input
          id={inputId}
          name="operator-token"
          type="password"
          autoComplete="off"
          spellCheck={false}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          required
        />
        {error ? (
          <p id={errorId} className="field-error" role="alert">
            {error}
          </p>
        ) : null}
        <button type="submit" className="button button--primary">
          认证
        </button>
      </form>
    </section>
  );
}
