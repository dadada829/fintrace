"use client";

import Link from "next/link";
import Image from "next/image";
import { useEffect, useState, type FormEvent } from "react";

import { ProductAccess, type ProductMaterial } from "@/components/ProductAccess";
import { useStudyCard } from "@/components/StudyContext";

import { AnswerEvidence, EvidenceReader, type Answer, type EvidenceSelection } from "./AnswerEvidence";
import { MemoryPreferences } from "./MemoryPreferences";
import { ProductError, productApi } from "./product-api";
import styles from "./workspace.module.css";

type Conversation = { session_id: string; title: string; selected_doc_ids: string[]; scope_valid: boolean };
type EntityChoice = { entity_id: string; name: string };
type Turn = {
  turn_id: string;
  question: string;
  execution_status: string;
  answer: Answer | null;
  content_hidden: boolean;
  clarification_turn_id: string | null;
  clarification: { reason: string; field: string | null; answer_options: string[]; entity_choices?: EntityChoice[] } | null;
};
type TurnPage = { items: Turn[]; next_cursor: number | null; context_version: number; active_turn_id: string | null; scope_valid: boolean };
type ConversationPage = { items: Conversation[]; next_cursor: string | null };
type Question = { client_request_id: string; expected_context_version: number; question: string; clarification?: { clarification_of_turn_id: string; answer: string } };

const turnMessages: Record<string, string> = {
  pending: "问题已受理。", running: "正在核验证据。", failed: "本轮处理失败。", unknown: "本轮结果未知，请先核对会话记录。",
};

const clarificationMessages: Record<string, string> = {
  history_reference_unavailable: "这条历史记录已不可用。请写明公司和报告期，再提一次问题。",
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

export function AnswerWorkspace({ preferencesEnabled = false, requestedDoc }: { preferencesEnabled?: boolean; requestedDoc?: string }) {
  return <section className={styles.workspace} aria-labelledby="ask-title">
    <header className={styles.welcome}>
      <Image src="/fintrace-question.svg" width={235} height={130} alt="" unoptimized priority />
      <p className="page-kicker">FINTRACE RESEARCH</p>
      <h1 id="ask-title">读懂一份年报。</h1>
      <p>先问一个问题。点开引用，就能回到年报原文。</p>
    </header>
    <ProductAccess>
      {(materials, onExpired) => <SignedIn key={requestedDoc ?? ""} materials={materials} requestedDoc={requestedDoc} preferencesEnabled={preferencesEnabled} onExpired={onExpired} />}
    </ProductAccess>
  </section>;
}

function SignedIn({ materials, preferencesEnabled, requestedDoc, onExpired }: { materials: ProductMaterial[]; preferencesEnabled: boolean; requestedDoc?: string; onExpired: () => void }) {
  const [showPreferences, setShowPreferences] = useState(false);
  const requested = materials.find((item) => item.doc_id === requestedDoc);
  const [selected, setSelected] = useState<string[]>(requested ? [requested.doc_id] : []);
  const [showSettings, setShowSettings] = useState(!requested);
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
      if (current && cause instanceof ProductError && cause.status === 401) onExpired();
      if (current && !(cause instanceof ProductError && [401, 403, 404].includes(cause.status))) {
        setError(cause instanceof Error ? cause.message : "会话列表不可读。");
      }
    });
    return () => { current = false; };
  }, [onExpired]);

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
      } catch (cause) {
        if (current && cause instanceof ProductError && cause.status === 401) onExpired();
        else if (current) setError("会话状态暂不可读，请刷新会话。");
      }
    }
    timer = setTimeout(poll, 1500);
    return () => { current = false; clearTimeout(timer); };
  }, [sessionId, activeTurn, onExpired]);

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
    if (!next && session) setSelected(session.selected_doc_ids.filter((docId) => materials.some((item) => item.doc_id === docId)));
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
  const pendingClarification = clarificationId ? lastTurn.clarification : null;
  const entityChoices = pendingClarification?.entity_choices ?? [];
  const topicChoices = pendingClarification?.reason === "choose_history_topic" && pendingClarification.field === null
    ? pendingClarification.answer_options : [];
  const hasChoices = entityChoices.length > 0 || topicChoices.length > 0;
  const canTypeClarification = !!pendingClarification?.field && !hasChoices;
  const clarificationMode = canTypeClarification && clarify;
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
      ...(clarificationMode && clarificationId ? { clarification: { clarification_of_turn_id: clarificationId, answer: query } } : {}),
    };
    sendTurn(session.session_id, body);
  }

  function chooseClarification(label: string, value: string) {
    if (!session || !history || !clarificationId || !askEnabled || retry) return;
    setSource(null);
    sendTurn(session.session_id, {
      client_request_id: crypto.randomUUID(), expected_context_version: history.context_version,
      question: label,
      clarification: { clarification_of_turn_id: clarificationId, answer: value },
    });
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
  const currentMaterials = (session?.selected_doc_ids ?? selected).map((id) => {
    const item = materials.find((material) => material.doc_id === id);
    return item ? item.filename ?? item.doc_id : "当前不可访问的财报";
  });
  const currentIds = session?.selected_doc_ids ?? selected;
  const diligenceMaterial = currentIds.length === 1 ? materials.find((item) => item.doc_id === currentIds[0]) : null;
  const diligencePath = diligenceMaterial?.source_sha256 && diligenceMaterial.source_version
    ? `/tasks/new?${new URLSearchParams({ doc: diligenceMaterial.doc_id, sha: diligenceMaterial.source_sha256, version: String(diligenceMaterial.source_version) })}`
    : "/tasks/new";
  useStudyCard(currentMaterials.length === 1 ? currentMaterials[0] : currentMaterials.length > 1 ? `${currentMaterials.length} 份财报` : null,
    currentMaterials.length ? "已选问答材料" : undefined);

  return <div className={`${styles.grid} ${source ? styles.open : ""}`}>
    <div className={styles.panel}>
      <div className={styles.scope}>
        <span>{session ? "会话材料" : "当前材料"}</span>
        {currentMaterials.length ? currentMaterials.join("、") : "尚未选择财报"}
        <button className={styles.materialButton} type="button" onClick={() => setShowSettings(!showSettings)}
          aria-expanded={showSettings} aria-controls="ask-material-settings">查看材料</button>
      </div>
      {requestedDoc && !requested ? <p role="status">当前身份的授权清单未包含所选财报。</p> : null}
      <div className={styles.modeBar} role="group" aria-label="问答方式">
        <div className={styles.modeSegment}>
          {sessionAvailable && <button className="button button--quiet" type="button" aria-pressed={!!session}
            disabled={working || (!session && (!selected.length || selected.length > 32))} onClick={() => { if (!session) newSession(); }}>开始连续问答</button>}
          <button className="button button--quiet" type="button" disabled={working} aria-pressed={!session}
            onClick={() => { if (session) chooseSession(""); }}>单次提问</button>
        </div>
        <div className="ask-actions">
          {sessionAvailable && <button className="button button--quiet" type="button" onClick={() => setShowSettings(!showSettings)}
            aria-expanded={showSettings} aria-controls="ask-material-settings">历史会话</button>}
          {preferencesEnabled &&
          <button type="button" className="button button--quiet" aria-expanded={showPreferences}
            aria-controls="memory-preferences" onClick={() => setShowPreferences(!showPreferences)}>长期偏好</button>}
        </div>
      </div>
        {showPreferences && <MemoryPreferences />}
      <section id="ask-material-settings" hidden={!showSettings} className={styles.options} aria-label="材料与会话设置">
        <div className={styles.controls}>
        {sessionAvailable && <div className="ask-actions">
          <label className="ask-field">单次／连续与历史会话<select value={session?.session_id ?? ""} onChange={(event) => chooseSession(event.target.value)} disabled={working}>
            <option value="">单次提问</option>
            {conversations.items.map((item) => <option key={item.session_id} value={item.session_id}>{item.title} · {item.session_id.slice(0, 8)}</option>)}
          </select></label>
          {conversations.next_cursor && <button className="button button--quiet" type="button" disabled={working} onClick={() => void run(async () => {
            const next = await productApi<ConversationPage>(`/conversations?after=${conversations.next_cursor}`);
            setConversations({ ...next, items: [...conversations.items, ...next.items] });
          })}>更多会话</button>}
          {session ? <button className="button button--quiet" type="button" disabled={working} onClick={() => void run(async () => {
            setSource(null); setHistory(await loadHistory(session.session_id));
          })}>刷新会话</button> : null}
        </div>}
        {!session ?
          <fieldset className={styles.materials} disabled={working}><legend>选择财报</legend>
            {!materials.length && <p>当前身份没有可查询的财报。<Link href="/acquisitions">前往财报与获取</Link></p>}
            {materials.map((document) => <label key={document.doc_id}>
              <input type="checkbox" checked={selected.includes(document.doc_id)} onChange={(event) => {
                const checked = event.target.checked;
                setSelected((ids) => checked ? [...ids, document.doc_id] : ids.filter((id) => id !== document.doc_id));
                setAnswer(null); setSource(null);
              }} /> {document.filename ?? document.doc_id}
            </label>)}
          </fieldset> : null}
        </div>
      </section>
      <section className={styles.history} aria-label={session ? "会话记录" : "问答结果"}>
        {session && history?.items.map((turn) => <article key={turn.turn_id}><h2>{turn.question}</h2>
          {turn.content_hidden ? <p>原件权限或版本已变化，历史答案已隐藏。</p> : turn.answer ? <AnswerEvidence answer={turn.answer} onSource={openSource} /> :
            turn.clarification_turn_id && hasChoices ? null :
            <p>{turn.clarification ? clarificationMessages[turn.clarification.reason] ?? "请补充问题条件。" : turnMessages[turn.execution_status] ?? "暂不支持此问题。"}</p>}
        </article>)}
        {!session && answer && <article><h2>{answer.question}</h2><AnswerEvidence answer={answer.value} onSource={openSource} /></article>}
      </section>
      <form className={styles.composer} onSubmit={ask}>
        {session && history && !history.scope_valid && <p role="status">会话部分材料已失去访问权限。可选择当前有权的财报新建会话。</p>}
        {entityChoices.length > 0 && <fieldset className={styles.clarificationChoices} disabled={!askEnabled || !!retry}>
          <legend>你要查哪家公司？</legend>
          {entityChoices.map((choice) => <button type="button" key={choice.entity_id} className="button button--quiet"
            onClick={() => chooseClarification(choice.name, choice.entity_id)}>{choice.name}</button>)}
        </fieldset>}
        {topicChoices.length > 0 && <fieldset className={styles.clarificationChoices} disabled={!askEnabled || !!retry}>
          <legend>你要继续哪个主题？</legend>
          {topicChoices.map((topic) => <button type="button" key={topic} className="button button--quiet"
            onClick={() => chooseClarification(topic, topic)}>{topic}</button>)}
        </fieldset>}
        {canTypeClarification && <label><input type="checkbox" checked={clarify} onChange={(event) => { setClarify(event.target.checked); setQuestion(""); }} /> 回答本轮澄清</label>}
        {clarificationMode && lastTurn?.clarification?.answer_options.map((option) => <button type="button" key={option} className="button button--quiet" onClick={() => setQuestion(option)}>{option}</button>)}
        <div className={styles.questionRow}>
          <label className="ask-field"><span className="visually-hidden">{clarificationMode ? "澄清答复" : "问题"}</span><textarea rows={2} placeholder={clarificationMode ? "输入澄清答复…" : session ? "继续提问…" : "输入关于当前财报的问题…"} value={question} onChange={(event) => setQuestion(event.target.value)} maxLength={clarificationMode ? 120 : undefined} disabled={working || !!retry} required /></label>
          <button className="button button--primary" type="submit" disabled={!askEnabled || !question.trim() || !!retry}>{working ? "处理中…" : "提问"}</button>
        </div>
        <div className="ask-actions">
          {retry && session && <button className="button button--quiet" type="button" disabled={working} onClick={() => sendTurn(session.session_id, retry)}>核对原请求</button>}
          {activeTurn && <span role="status">正在核验证据…</span>}
        </div>
        {error && <p role="alert">{error}</p>}
      </form>
      <p className={styles.handoff}>需要核查整份年报？ <Link href={diligencePath}>创建尽调任务</Link></p>
    </div>
    {source && <EvidenceReader key={source.key} selection={source.selection} onExpired={onExpired} onClose={() => { source.trigger.focus(); setSource(null); }} />}
  </div>;
}
