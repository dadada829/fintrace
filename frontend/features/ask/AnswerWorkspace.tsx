"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import { AnswerEvidence, EvidenceReader, type Answer, type EvidenceSelection } from "./AnswerEvidence";
import { MemoryPreferences } from "./MemoryPreferences";
import { ProductError, productApi } from "./product-api";
import styles from "./workspace.module.css";

type Material = { doc_id: string; filename: string | null };
type Conversation = { session_id: string; title: string; selected_doc_ids: string[]; scope_valid: boolean };
type Turn = {
  turn_id: string;
  question: string;
  execution_status: string;
  answer: Answer | null;
  content_hidden: boolean;
  clarification_turn_id: string | null;
  clarification: { answer_options: string[] } | null;
};
type TurnPage = { items: Turn[]; next_cursor: number | null; context_version: number; active_turn_id: string | null; scope_valid: boolean };
type ConversationPage = { items: Conversation[]; next_cursor: string | null };
type Question = { client_request_id: string; expected_context_version: number; question: string; clarification?: { clarification_of_turn_id: string; answer: string } };

const turnMessages: Record<string, string> = {
  pending: "问题已受理。", running: "正在核验证据。", failed: "本轮处理失败。", unknown: "本轮结果未知，请先核对会话记录。",
};

async function loadHistory(session: string): Promise<TurnPage> {
  const path = `/conversations/${session}/turns?limit=100`;
  let page = await productApi<TurnPage>(path);
  const items = [...page.items];
  while (page.next_cursor !== null) {
    page = await productApi<TurnPage>(`${path}&after=${page.next_cursor}`);
    items.push(...page.items);
  }
  return { ...page, items };
}

export function AnswerWorkspace({ preferencesEnabled = false }: { preferencesEnabled?: boolean }) {
  const [state, setState] = useState<{ materials: Material[]; epoch: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    productApi<{ documents: Material[] }>("/product-documents").then(({ documents }) => {
      if (current) setState({ materials: documents, epoch: Date.now() });
    }).catch((cause: unknown) => {
      if (current && !(cause instanceof ProductError && cause.status === 401)) setError(String(cause));
    }).finally(() => { if (current) setLoading(false); });
    const channel = new BroadcastChannel("fintrace-product-identity");
    channel.onmessage = () => {
      current = false;
      setState(null);
      setLoading(false);
      setError("浏览器中的产品身份已变化，请重新登录。");
    };
    return () => { current = false; channel.close(); };
  }, []);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const token = new FormData(form).get("token");
    form.reset();
    setLoading(true);
    setError("");
    try {
      await productApi("/product-session", "POST", { token });
      const channel = new BroadcastChannel("fintrace-product-identity");
      channel.postMessage("changed");
      channel.close();
      const { documents } = await productApi<{ documents: Material[] }>("/product-documents");
      setState({ materials: documents, epoch: Date.now() });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "登录失败。");
    } finally {
      setLoading(false);
    }
  }

  return <main id="main" className={styles.workspace}>
    <header className={styles.top}>
      <div><Link href="/tasks">FinTrace</Link><h1>财报问答</h1></div>
      {state && <button type="button" className="button button--quiet" onClick={() => { setState(null); setError(""); }}>切换身份</button>}
    </header>
    {state ? <SignedIn key={state.epoch} materials={state.materials} preferencesEnabled={preferencesEnabled} onExpired={() => { setState(null); setError("产品会话已失效，请重新登录。"); }} /> :
      <form className={`${styles.panel} ${styles.signIn}`} onSubmit={signIn}>
        <h2>登录产品工作台</h2>
        <label className="ask-field">访问令牌<input name="token" type="password" autoComplete="off" required disabled={loading} /></label>
        <button type="submit" className="button button--primary" disabled={loading}>{loading ? "正在连接…" : "登录"}</button>
        {error && <p role="alert">{error}</p>}
      </form>}
  </main>;
}

function SignedIn({ materials, preferencesEnabled, onExpired }: { materials: Material[]; preferencesEnabled: boolean; onExpired: () => void }) {
  const [showPreferences, setShowPreferences] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [conversations, setConversations] = useState<ConversationPage>({ items: [], next_cursor: null });
  const [session, setSession] = useState<Conversation | null>(null);
  const [sessionAvailable, setSessionAvailable] = useState(false);
  const [history, setHistory] = useState<TurnPage | null>(null);
  const [answer, setAnswer] = useState<{ question: string; value: Answer } | null>(null);
  const [question, setQuestion] = useState("");
  const [clarify, setClarify] = useState(false);
  const [retry, setRetry] = useState<Question | null>(null);
  const [source, setSource] = useState<{ selection: EvidenceSelection; key: number; trigger: HTMLButtonElement } | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    productApi<ConversationPage>("/conversations").then((page) => {
      if (current) { setConversations(page); setSessionAvailable(true); }
    }).catch((cause: unknown) => {
      if (current && !(cause instanceof ProductError && [403, 404].includes(cause.status))) {
        setError(cause instanceof Error ? cause.message : "会话列表不可读。");
      }
    });
    return () => { current = false; };
  }, []);

  const sessionId = session?.session_id;
  const activeTurn = history?.active_turn_id;
  useEffect(() => {
    if (!sessionId || !activeTurn) return;
    let current = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const refreshed = await loadHistory(sessionId!);
        if (current) setHistory(refreshed);
        if (current && refreshed.active_turn_id) timer = setTimeout(poll, 1500);
      } catch {
        if (current) setError("会话状态暂不可读，请刷新会话。");
      }
    }
    timer = setTimeout(poll, 1500);
    return () => { current = false; clearTimeout(timer); };
  }, [sessionId, activeTurn]);

  async function run(task: () => Promise<void>) {
    setError("");
    setWorking(true);
    try { await task(); }
    catch (cause) {
      if (cause instanceof ProductError && cause.status === 401) onExpired();
      else setError(cause instanceof Error ? cause.message : "请求失败。");
    } finally { setWorking(false); }
  }

  function chooseSession(id: string) {
    setSource(null);
    setHistory(null);
    setRetry(null);
    setClarify(false);
    const next = conversations.items.find((item) => item.session_id === id) ?? null;
    setSession(next);
    if (next) void run(async () => setHistory(await loadHistory(next.session_id)));
  }

  function newSession() {
    void run(async () => {
      const next = await productApi<Conversation>("/conversations", "POST", { selected_doc_ids: selected, title: "财报问答" });
      setConversations((previous) => ({ ...previous, items: [next, ...previous.items] }));
      setSession(next);
      setSource(null);
      setHistory(await loadHistory(next.session_id));
    });
  }

  const lastTurn = history?.items.at(-1);
  const clarificationId = lastTurn?.clarification_turn_id;
  const askEnabled = !working && (session ? !!history?.scope_valid && !activeTurn : selected.length > 0);

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = question.trim();
    if (!query || !askEnabled) return;
    setSource(null);
    if (!session || !history) {
      void run(async () => {
        const value = await productApi<Answer>("/answers", "POST", { query, allowed_doc_ids: selected });
        setAnswer({ question: query, value });
        setQuestion("");
      });
      return;
    }
    const body: Question = {
      client_request_id: crypto.randomUUID(), expected_context_version: history.context_version, question: query,
      ...(clarify && clarificationId ? { clarification: { clarification_of_turn_id: clarificationId, answer: query } } : {}),
    };
    sendTurn(session.session_id, body);
  }

  function sendTurn(id: string, body: Question) {
    void run(async () => {
      try {
        await productApi<Turn>(`/conversations/${id}/turns`, "POST", body);
        setRetry(null);
        setQuestion("");
        setClarify(false);
      } catch (cause) {
        setRetry(!(cause instanceof ProductError) || cause.status >= 500 ? body : null);
        throw cause;
      } finally {
        setHistory(await loadHistory(id));
      }
    });
  }

  function openSource(selection: EvidenceSelection, trigger: HTMLButtonElement) {
    setSource({ selection, key: Date.now(), trigger });
  }

  return <div className={`${styles.grid} ${source ? styles.open : ""}`}>
    <div className={styles.panel}>
      <section className={styles.controls} aria-label="问答范围">
        {preferencesEnabled && <div className="ask-actions">
          <button type="button" className="button button--quiet" aria-expanded={showPreferences}
            aria-controls="memory-preferences" onClick={() => setShowPreferences(!showPreferences)}>长期偏好</button>
        </div>}
        {showPreferences && <MemoryPreferences />}
        {sessionAvailable && <div className="ask-actions">
          <label className="ask-field">会话<select value={session?.session_id ?? ""} onChange={(event) => chooseSession(event.target.value)} disabled={working}>
            <option value="">单次提问</option>
            {conversations.items.map((item) => <option key={item.session_id} value={item.session_id}>{item.title} · {item.session_id.slice(0, 8)}</option>)}
          </select></label>
          {conversations.next_cursor && <button className="button button--quiet" type="button" disabled={working} onClick={() => void run(async () => {
            const next = await productApi<ConversationPage>(`/conversations?after=${conversations.next_cursor}`);
            setConversations({ ...next, items: [...conversations.items, ...next.items] });
          })}>更多会话</button>}
          {session ? <button className="button button--quiet" type="button" disabled={working} onClick={() => void run(async () => {
            setSource(null); setHistory(await loadHistory(session.session_id));
          })}>刷新会话</button> : <button className="button button--quiet" type="button" disabled={working || !selected.length || selected.length > 32} onClick={newSession}>新建会话</button>}
        </div>}
        {session ? <p>会话材料 · {session.selected_doc_ids.map((id) => materials.find((item) => item.doc_id === id)?.filename ?? "已授权财报").join("、")}</p> :
          <fieldset className={styles.materials} disabled={working}><legend>选择财报</legend>
            {!materials.length && <p>当前身份没有可查询的财报。</p>}
            {materials.map((document) => <label key={document.doc_id}>
              <input type="checkbox" checked={selected.includes(document.doc_id)} onChange={(event) => {
                const checked = event.target.checked;
                setSelected((ids) => checked ? [...ids, document.doc_id] : ids.filter((id) => id !== document.doc_id));
                setAnswer(null); setSource(null);
              }} /> {document.filename ?? document.doc_id}
            </label>)}
          </fieldset>}
      </section>
      <section className={styles.history} aria-label={session ? "会话记录" : "问答结果"}>
        {session && history?.items.map((turn) => <article key={turn.turn_id}><h2>{turn.question}</h2>
          {turn.content_hidden ? <p>原件权限或版本已变化，历史答案已隐藏。</p> : turn.answer ? <AnswerEvidence answer={turn.answer} onSource={openSource} /> :
            <p>{turn.clarification ? "请补充问题条件。" : turnMessages[turn.execution_status] ?? "暂不支持此问题。"}</p>}
        </article>)}
        {!session && answer && <article><h2>{answer.question}</h2><AnswerEvidence answer={answer.value} onSource={openSource} /></article>}
      </section>
      <form className={styles.composer} onSubmit={ask}>
        {session && history && !history.scope_valid && <p role="status">会话部分材料已失去访问权限。可选择当前有权的财报新建会话。</p>}
        {clarificationId && <label><input type="checkbox" checked={clarify} onChange={(event) => { setClarify(event.target.checked); setQuestion(""); }} /> 回答本轮澄清</label>}
        {clarify && lastTurn?.clarification?.answer_options.map((option) => <button type="button" key={option} className="button button--quiet" onClick={() => setQuestion(option)}>{option}</button>)}
        <label className="ask-field">{clarify ? "澄清答复" : "问题"}<textarea rows={3} value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={clarify ? 120 : undefined} disabled={working || !!retry} required /></label>
        <div className="ask-actions">
          <button className="button button--primary" type="submit" disabled={!askEnabled || !question.trim() || !!retry}>{working ? "处理中…" : "提问"}</button>
          {retry && session && <button className="button button--quiet" type="button" disabled={working} onClick={() => sendTurn(session.session_id, retry)}>核对原请求</button>}
          {activeTurn && <span role="status">正在核验证据…</span>}
        </div>
        {error && <p role="alert">{error}</p>}
      </form>
    </div>
    {source && <EvidenceReader key={source.key} selection={source.selection} onClose={() => { source.trigger.focus(); setSource(null); }} />}
  </div>;
}
