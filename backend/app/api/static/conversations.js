/** Conversation UI. Only the selected conversation ID is retained across refreshes. */
function createConversationWorkspace({ api, element, documents, selectedDocument }) {
  const $ = element;
  const workspace = $("conversationWorkspace");
  const stored = "fintrace-active-conversation";
  const attempts = new Map();
  let active = "";
  let session = null;
  let generation = 0;
  let poll = null;
  let listCursor = null;
  let historyCursor = null;
  let historyPages = 1;
  let editor = null;
  let sending = false;
  let loading = false;
  let latest = null;

  function show(id, visible) {
    $(id).classList.toggle("hidden", !visible);
  }

  function label(message) {
    $("sessionStatus").textContent = message;
  }

  function build(tag, content, className) {
    const node = document.createElement(tag);
    if (content) node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  function mutate(method, data) {
    return { method, ...(data ? { body: JSON.stringify(data) } : {}) };
  }

  const path = () => "/conversations/" + encodeURIComponent(active);

  function clear() {
    generation++;
    clearTimeout(poll);
    attempts.clear();
    sessionStorage.removeItem(stored);
    active = "";
    session = null;
    latest = null;
    editor = null;
    sending = loading = false;
    $("conversationList").replaceChildren();
    $("sessionTitle").textContent = "选择会话";
    $("conversationHistory").replaceChildren();
    $("conversationClarification").replaceChildren();
    $("conversationDocs").replaceChildren();
    $("conversationTitle").value = "";
    $("conversationQuestion").value = "";
    show("conversationWorkspace", false);
    show("sessionControls", false);
    show("conversationQuestionForm", false);
    show("conversationEditor", false);
    show("conversationClarification", false);
    label("");
  }

  function updateActions() {
    const busy = sending || loading || Boolean(session?.active_turn_id);
    const awaiting = attempts.has(active);
    $("sendConversation").disabled = busy || awaiting || !session?.scope_valid;
    $("editConversation").disabled = busy || awaiting;
    $("refreshConversation").disabled = loading || sending;
    $("deleteConversation").disabled = sending || loading;
    $("retryConversation").disabled = sending || loading;
    show("retryConversation", awaiting);
    show("conversationQuestionForm", Boolean(session) && !editor);
  }

  async function loadList(append = false) {
    const epoch = generation;
    const query = append && listCursor ? "?after=" + encodeURIComponent(listCursor) : "";
    const result = await api("/conversations" + query);
    if (epoch !== generation) return;
    const list = $("conversationList");
    if (!append) list.replaceChildren(new Option("选择已有会话", ""));
    for (const row of result.items) {
      const option = [...list.options].find(item => item.value === row.session_id);
      if (option) option.textContent = row.title;
      else list.add(new Option(row.title, row.session_id));
    }
    list.value = active;
    listCursor = result.next_cursor;
    show("loadConversations", Boolean(listCursor));
  }

  function renderAnswer(parent, answer) {
    parent.append(build("p", answer.answer));
    const gaps = [...(answer.gaps || answer.evidence?.gaps || []), ...(answer.warnings || [])];
    if (gaps.length) {
      const details = build("details");
      details.append(build("summary", "证据缺口与提示"), build("p", gaps.join("\n"), "muted"));
      parent.append(details);
    }
    if (answer.citations?.length) {
      const sources = build("details");
      sources.append(build("summary", `原文与来源定位（${answer.citations.length}）`));
      for (const citation of answer.citations) {
        const page = citation.locators?.find(locator => locator.page_no != null)?.page_no;
        const name = documents().find(doc => doc.doc_id === citation.doc_id)?.filename || citation.doc_id;
        sources.append(
          build("blockquote", citation.quote),
          build("small", page == null ? name : `${name} · 文件页 ${page}`, "muted"),
        );
      }
      parent.append(sources);
    }
  }

  const unavailable = {
    pending: "问题已受理，正在等待处理。",
    running: "正在查找和核验证据。",
    failed: "本轮已中断。你可以重新明确提问。",
    unknown: "本轮结果未知，原请求不会重新执行。请根据需要明确发起新问题。",
  };
  const prompts = {
    entity: "请补充公司全称或证券代码。",
    metric: "请补充一个财务指标。",
    period: "请补充报告年度或完整期间。",
    scope: "请选择合并或母公司口径。",
    currency: "请补充计价币种。",
    comparison: "你想查询该年度的单期值，还是延续比较？",
  };

  function renderHistory(turns) {
    const history = $("conversationHistory");
    const nearBottom = history.scrollHeight - history.scrollTop - history.clientHeight < 60;
    history.replaceChildren();
    for (const turn of turns) {
      const article = build("article", null, "session-turn");
      article.append(build("header", turn.question));
      if (turn.content_hidden) {
        article.append(build("p", "来源权限或版本已变化，历史答案已隐藏。", "muted"));
      } else if (turn.answer) {
        renderAnswer(article, turn.answer);
      } else if (turn.clarification) {
        article.append(build("p", prompts[turn.clarification.field] || "请重新说明完整问题。", "muted"));
      } else if (turn.resolution_status === "unsupported") {
        article.append(build("p", "暂不支持此问法。请尝试用公司、期间和单个指标重新提问。", "muted"));
      } else {
        article.append(build("p", unavailable[turn.execution_status] || "没有可显示的答案。", "muted"));
      }
      history.append(article);
    }
    if (nearBottom) history.scrollTop = history.scrollHeight;
    latest = turns.at(-1);
    renderClarification();
  }

  function renderClarification() {
    const box = $("conversationClarification");
    box.replaceChildren();
    const clarification = latest?.clarification;
    const valid = Boolean(clarification?.field && latest.clarification_turn_id
      && latest.context_version === session?.context_version && !session.active_turn_id);
    show("conversationClarification", valid && !editor);
    if (!valid) return;
    box.append(build("p", prompts[clarification.field]));
    const options = clarification.answer_options || [];
    if (options.length) {
      const actions = build("div", null, "row");
      for (const answer of options) {
        const button = build("button", answer, "secondary");
        button.type = "button";
        button.disabled = sending || loading || attempts.has(active) || !session.scope_valid;
        button.onclick = () => ask(answer, latest.clarification_turn_id).catch(handle);
        actions.append(button);
      }
      box.append(actions);
    } else {
      const form = build("form", null, "row");
      const input = build("input");
      input.setAttribute("aria-label", "澄清答复");
      input.required = true;
      input.maxLength = 120;
      const button = build("button", "提交澄清", "secondary");
      button.disabled = sending || loading || attempts.has(active) || !session.scope_valid;
      form.append(input, button);
      form.onsubmit = e => {
        e.preventDefault();
        ask(input.value.trim(), latest.clarification_turn_id).catch(handle);
      };
      box.append(form);
    }
  }

  async function refresh({ more = false, blank = false } = {}) {
    if (!active || loading || sending) return;
    clearTimeout(poll);
    if (more) historyPages++;
    const epoch = generation;
    const route = path();
    loading = true;
    updateActions();
    if (blank) {
      $("conversationHistory").replaceChildren();
      $("conversationClarification").replaceChildren();
      show("conversationClarification", false);
    }
    try {
      const current = await api(route);
      let after = null;
      const rows = [];
      for (let index = 0; index < historyPages; index++) {
        const page = await api(route + "/turns?limit=100" + (after === null ? "" : `&after=${after}`));
        rows.push(...page.items);
        after = page.next_cursor;
        current.context_version = page.context_version;
        if ("active_turn_id" in page) current.active_turn_id = page.active_turn_id;
        if ("scope_valid" in page) current.scope_valid = page.scope_valid;
        if (after === null) break;
      }
      if (epoch !== generation) return;
      // A turn can expire or finish between detail and history reads.
      if (current.active_turn_id && rows.some(turn => turn.turn_id === current.active_turn_id
        && !["pending", "running"].includes(turn.execution_status))) current.active_turn_id = null;
      session = current;
      historyCursor = after;
      $("sessionTitle").textContent = session.title;
      show("sessionControls", true);
      show("loadConversationTurns", historyCursor !== null);
      if (!session.scope_valid) label("部分财报已失去访问权限。请改选文档后再提问。");
      else if (session.active_turn_id) label("本轮仍在执行，可以刷新查看状态。");
      else if (attempts.has(active)) label("提交状态待确认，请先核对原请求。");
      else label(session.selected_doc_ids.map(id =>
        documents().find(doc => doc.doc_id === id)?.filename || "已授权文档").join("、") ||
        "请为会话选择财报。");
      loading = false;
      renderHistory(rows);
      if (session.active_turn_id && !document.hidden) poll = setTimeout(() => refresh().catch(handle), 1500);
    } catch (error) {
      if (epoch !== generation) return;
      $("conversationHistory").replaceChildren();
      $("conversationClarification").replaceChildren();
      if (error.status === 404) {
        await selectConversation("");
        await loadList();
      }
      throw error;
    } finally {
      if (epoch === generation) {
        loading = false;
        updateActions();
      }
    }
  }

  async function selectConversation(id) {
    generation++;
    clearTimeout(poll);
    active = id;
    session = null;
    latest = null;
    editor = null;
    loading = sending = false;
    historyPages = 1;
    $("conversationQuestion").value = "";
    $("conversationHistory").replaceChildren();
    $("conversationClarification").replaceChildren();
    $("sessionTitle").textContent = id ? "正在打开会话" : "选择会话";
    label(id ? "正在核对访问权限和历史记录…" : "选择已有会话，或新建会话开始提问。");
    show("sessionControls", false);
    show("conversationQuestionForm", false);
    show("conversationEditor", false);
    show("conversationClarification", false);
    show("loadConversationTurns", false);
    if (!id) {
      sessionStorage.removeItem(stored);
      $("conversationList").value = "";
      return;
    }
    if (![...$("conversationList").options].some(option => option.value === id)) {
      $("conversationList").add(new Option("当前会话", id));
    }
    $("conversationList").value = id;
    sessionStorage.setItem(stored, id);
    await refresh();
    const option = [...$("conversationList").options].find(option => option.value === id);
    if (id === active && session && option) option.textContent = session.title;
  }

  function openEditor(existing) {
    editor = { id: existing?.session_id, version: existing?.context_version };
    $("conversationTitle").value = existing?.title || "";
    const ids = existing?.selected_doc_ids || (selectedDocument() ? [selectedDocument()] : []);
    const root = $("conversationDocs");
    root.replaceChildren();
    for (const doc of documents()) {
      const choice = build("label");
      const input = build("input");
      input.type = "checkbox";
      input.value = doc.doc_id;
      input.checked = ids.includes(doc.doc_id);
      choice.append(input, build("span", doc.filename || doc.doc_id));
      root.append(choice);
    }
    if (!documents().length) root.append(build("p", "先上传或选择一份已授权财报。", "muted"));
    $("saveConversation").disabled = !documents().length;
    $("scopeChangeNote").hidden = !existing;
    show("conversationEditor", true);
    show("conversationClarification", false);
    updateActions();
    $("conversationTitle").focus();
  }

  async function saveEditor(event) {
    event.preventDefault();
    if (!editor) return;
    const snapshot = editor;
    const ids = [...$("conversationDocs").querySelectorAll("input:checked")].map(input => input.value);
    if (!ids.length) return label("至少选择一份财报。");
    const body = { title: $("conversationTitle").value.trim() || "新会话", selected_doc_ids: ids };
    if (snapshot.id) body.expected_context_version = snapshot.version;
    $("saveConversation").disabled = true;
    try {
      const row = await api(snapshot.id ? "/conversations/" + snapshot.id : "/conversations",
        mutate(snapshot.id ? "PATCH" : "POST", body));
      if (snapshot !== editor) return;
      await loadList();
      await selectConversation(row.session_id);
    } finally {
      $("saveConversation").disabled = false;
    }
  }

  function requestId() {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 15) | 64;
    bytes[8] = (bytes[8] & 63) | 128;
    const hex = [...bytes].map(byte => byte.toString(16).padStart(2, "0")).join("");
    return [hex.slice(0, 8), hex.slice(8, 12), hex.slice(12, 16), hex.slice(16, 20), hex.slice(20)].join("-");
  }

  async function ask(question, clarificationId) {
    if (!question || !session?.scope_valid || sending || loading || session.active_turn_id || attempts.has(active)) return;
    const body = { client_request_id: requestId(), expected_context_version: session.context_version, question };
    if (clarificationId) body.clarification = { clarification_of_turn_id: clarificationId, answer: question };
    attempts.set(active, body);
    await replay();
  }

  async function replay() {
    const id = active;
    const body = attempts.get(id);
    if (!body || sending || loading) return;
    const epoch = generation;
    sending = true;
    label("正在提交问题…");
    updateActions();
    renderClarification();
    let notice = "";
    try {
      await api(path() + "/turns", mutate("POST", body));
      if (epoch === generation) $("conversationQuestion").value = "";
      if (attempts.get(id) === body) attempts.delete(id);
    } catch (error) {
      const definite = error.details?.turn_id || (error.status >= 400 && error.status < 500 && error.status !== 408);
      if (definite && attempts.get(id) === body) attempts.delete(id);
      notice = definite ? error.message : "未收到提交结果。可核对原请求，系统会复用同一个请求键。";
    } finally {
      if (epoch === generation) {
        sending = false;
        await refresh();
        if (notice && epoch === generation) label(notice);
      }
    }
  }

  function handle(error) {
    if (error.status !== 401 && active !== "") label(error.message || String(error));
    else if (error.status !== 401 && !workspace.classList.contains("hidden")) label(error.message || String(error));
  }

  $("conversationList").onchange = event => selectConversation(event.target.value).catch(handle);
  $("loadConversations").onclick = () => loadList(true).catch(handle);
  $("loadConversationTurns").onclick = () => refresh({ more: true }).catch(handle);
  $("newConversation").onclick = () => openEditor(null);
  $("editConversation").onclick = () => openEditor(session);
  $("cancelConversation").onclick = () => { editor = null; show("conversationEditor", false); updateActions(); renderClarification(); };
  $("conversationEditor").onsubmit = event => saveEditor(event).catch(handle);
  $("conversationQuestionForm").onsubmit = event => { event.preventDefault(); ask($("conversationQuestion").value.trim()).catch(handle); };
  $("retryConversation").onclick = () => replay().catch(handle);
  $("refreshConversation").onclick = () => refresh({ blank: true }).catch(handle);
  $("deleteConversation").onclick = async () => {
    if (!session || !window.confirm("删除此会话及其历史记录？")) return;
    const route = path();
    try {
      await api(route, mutate("DELETE"));
      if (route === path()) await selectConversation("");
      await loadList();
    } catch (error) {
      handle(error);
    }
  };
  function revalidateVisibleHistory() {
    if (active) refresh({ blank: true }).catch(handle);
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) clearTimeout(poll);
    else revalidateVisibleHistory();
  });
  window.addEventListener("pageshow", event => {
    if (event.persisted) revalidateVisibleHistory();
  });

  return {
    clear,
    async start() {
      try {
        await loadList();
      } catch (error) {
        if (error.status === 403 || error.status === 404) {
          show("conversationWorkspace", false);
          return;
        }
        throw error;
      }
      show("conversationWorkspace", true);
      $("singleQuestion").querySelector("details").open = false;
      await selectConversation(sessionStorage.getItem(stored) || "");
    },
  };
}

conversationWorkspace = createConversationWorkspace({
  api, element: $, documents: () => productDocuments, selectedDocument: () => selected,
});
loadDocuments().then(async () => {
  const saved = sessionStorage.getItem("fintrace-ingest");
  if (saved) {
    pendingIngest = saved;
    trackIngest().catch(error);
  }
  if (CONVERSATIONS_ENABLED) await conversationWorkspace.start();
}).catch(error);
