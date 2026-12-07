"use strict";

const app = document.querySelector("#app");
const account = document.querySelector("#account");
const errorBox = document.querySelector("#error");
const notice = document.querySelector("#notice");
const statusLabels = {
  submitted: "접수", reviewed: "검토 완료", approved: "구매 승인", cancelled: "철회",
  draft: "초안", queued: "발송 대기", failed: "처리 실패", accepted: "로컬 접수", ordered: "발주 완료",
};
const roles = {requester: "요청자", buyer: "구매 담당자", approver: "승인자"};
const number = new Intl.NumberFormat("ko-KR", {maximumFractionDigits: 3});
const edits = new Map();
let user, rfqId, request, rfq;
let selected = new URLSearchParams(location.search).get("request");
let requests = [], items = [], suppliers = [], quotes = [], messages = [], handoffs = [], orders = [], rfqs = [];
let formMode = null, busy = false;

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
}
const enc = encodeURIComponent;
const qty = milli => number.format(milli / 1000);
const money = (minor, currency) => number.format(minor) + (currency === "KRW" ? "원" : ` ${esc(currency)} 최소 단위`);
const quantityStep = unit => unit === "EA" ? 1 : 0.001;
const unitLabel = unit => ({EA:"개", M:"m"})[unit] ?? unit;
const option = (value, label) => `<option value="${esc(value)}">${esc(label)}</option>`;
const pill = state => `<span class="pill ${esc(state)}">${esc(statusLabels[state] ?? state)}</span>`;
const supplierName = code => suppliers.find(item => item.vendor === code)?.name ?? code;
const itemName = code => items.find(item => item.code === code)?.name ?? code;
const rp = () => `/requests/${enc(selected)}`;
const fp = () => `/rfqs/${enc(rfqId)}`;
const mp = (vendor, step) => `${fp()}/mail/${enc(vendor)}/${step}`;
const url = id => id ? `/?request=${enc(id)}` : "/";

async function api(path, data, method = data === undefined ? "GET" : "POST") {
  const response = await fetch("/api" + path, {
    method, headers:data === undefined ? {} : {"Content-Type":"application/json"}, body:JSON.stringify(data),
  });
  const payload = await response.json();
  if (!response.ok) throw Object.assign(new Error(payload.error), {status:response.status});
  return payload;
}
function localDate(offset = 0) {
  const date = new Date();
  date.setDate(date.getDate() + offset);
  return [date.getFullYear(), String(date.getMonth() + 1).padStart(2,"0"), String(date.getDate()).padStart(2,"0")].join("-");
}
function milli(value) {
  const parts = /^(\d+)(?:\.(\d{1,3}))?$/.exec(value);
  if (!parts) throw new Error("수량을 소수점 셋째 자리까지 입력해 주세요.");
  return Number(parts[1]) * 1000 + Number((parts[2] ?? "").padEnd(3,"0"));
}
function table(title, heads, rows, numeric) {
  return `<div class="table-wrap" role="region" aria-label="${title}" tabindex="0"><table><thead><tr>
    ${heads.map((head, index) => `<th scope="col"${numeric.includes(index) ? ' class="number"' : ""}>${head}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
}
function setRequest(id) {
  selected = id;
  history.replaceState(null, "", url(id));
}
function showError(error) {
  errorBox.textContent = error.message || "업무를 불러오지 못했습니다.";
  errorBox.hidden = false;
  errorBox.focus();
}
function signIn() {
  account.replaceChildren();
  app.innerHTML = `<section class="panel signin" aria-labelledby="login-title">
    <h1 id="login-title" tabindex="-1">나루결 ERP 로그인</h1>
    <p class="lede">시연에 사용할 계정을 선택하세요.</p>
    <form id="login-form" class="stack"><label>시연 계정<select name="account">
      ${option("C01/IC/kim","인천 · 요청자 kim")}${option("C01/IC/park","인천 · 구매 담당자 park")}
      ${option("C01/IC/choi","인천 · 승인자 choi")}${option("C01/IC/lee","인천 · 요청자 lee")}
      ${option("C01/CJ/han","청주 · 구매 담당자 han")}${option("C02/IC/yoon","별도 법인 · 구매 담당자 yoon")}
    </select></label><button id="login-button" class="primary">로그인</button></form></section>`;
}
function lineField(line) {
  const unit = line?.uom_code;
  return `<div class="line-field"><label>품목<select name="item_code" required><option value="">품목 선택</option>
    ${items.map(item => `<option value="${esc(item.code)}" ${line?.item_code === item.code ? "selected" : ""}>
      ${esc(item.name)} · ${esc(item.specification)} · ${esc(item.uom_code)}</option>`).join("")}</select></label>
    <label><span class="quantity-label">요청 수량${unit ? ` (${esc(unitLabel(unit))})` : ""}</span>
      <input name="quantity" type="number" max="1000000" ${unit ? `min="${quantityStep(unit)}" step="${quantityStep(unit)}"` : "disabled"}
        value="${line ? line.qty_milli / 1000 : ""}" required></label>
    <button type="button" data-action="remove-line" aria-label="이 품목 줄 삭제">삭제</button></div>`;
}
function requestForm(existing) {
  return `<section class="panel section"><div class="section-head">
    <div><h2 id="new-title" tabindex="-1">${existing ? "구매요청 수정" : "새 구매요청"}</h2>
      ${existing ? `<p class="document-id">${esc(existing.name)}</p>` : ""}</div>
    <button type="button" data-action="close-create">닫기</button></div>
    <form id="request-form" class="stack"><div class="fields">
      <label>요청일<input name="transaction_date" type="date" value="${esc(existing?.transaction_date ?? localDate())}" required></label>
      <label>필요일<input name="schedule_date" type="date" value="${esc(existing?.schedule_date ?? localDate(7))}" required></label></div>
      <label>요청 사유<textarea name="reason" rows="2" maxlength="1000" required>${esc(existing?.reason)}</textarea></label>
      <div id="request-lines" class="stack">${existing ? existing.lines.map(lineField).join("") : lineField()}</div>
      <div class="actions"><button type="button" data-action="add-line">품목 추가</button>
        <button id="request-submit" class="primary">${existing ? "변경사항 저장" : "구매요청 등록"}</button></div></form></section>`;
}
function requestPanel() {
  const legacyFraction = request.lines.some(line => line.uom_code === "EA" &&
    [line.qty_milli, line.ordered_milli].some(value => value % 1000));
  const action = request.status === "submitted" && user.role === "buyer" ? ["review","검토 완료"]
    : request.status === "reviewed" && user.role === "approver" ? ["approve","구매 승인"] : null;
  const canEdit = request.status === "submitted" && user.role === "requester" && request.owner === user.login;
  const rows = request.lines.map(line => `<tr data-item="${esc(line.item_code)}">
    <th scope="row">${esc(line.item_name)} <small class="muted">${esc(line.item_code)}</small></th>
    <td>${esc(unitLabel(line.uom_code))}</td><td class="number">${qty(line.qty_milli)}</td>
    <td class="number ordered">${qty(line.ordered_milli)}</td><td class="number remaining">${qty(line.remaining_milli)}</td></tr>`).join("");
  return `<section class="panel section" id="request-detail" tabindex="-1" aria-labelledby="request-title"><div class="section-head">
    <div><h2 id="request-title" tabindex="-1">원본 구매요청</h2><p class="document-id">${esc(request.name)}</p></div>
    ${action ? `<button id="request-action" type="button" class="primary" data-action="${action[0]}">${action[1]}</button>` : ""}
    ${canEdit ? `<div class="actions"><button id="edit-request" type="button" data-action="open-edit">수정</button>
      <button type="button" class="danger" data-action="open-withdrawal">요청 철회</button></div>
      <dialog id="withdrawal-dialog" aria-labelledby="withdrawal-title"><h3 id="withdrawal-title">구매요청 철회</h3>
        <p>철회한 요청은 별도 이력에서 확인할 수 있습니다.</p>
        <div class="actions"><button type="button" data-action="close-withdrawal" autofocus>닫기</button>
          <button type="button" class="danger" data-action="cancel-request">철회 확인</button></div>
      </dialog>` : ""}
    </div><dl class="document-summary">
      <div><dt>요청 상태</dt><dd>${pill(request.status)}</dd></div>
      <div><dt>요청자</dt><dd>${esc(request.owner)}</dd></div>
      <div><dt>요청일</dt><dd>${esc(request.transaction_date)}</dd></div>
      <div><dt>필요일</dt><dd>${esc(request.schedule_date)}</dd></div>
    </dl>
    <p class="reason">${esc(request.reason)}</p>${legacyFraction ? '<p class="muted row-note">기존 기록에 소수 수량이 있습니다. 새 요청과 발주는 개(EA) 단위의 정수만 입력할 수 있습니다.</p>' : ""}${table("원본 요청 수량과 잔량",["품목","단위","요청 수량","발주 수량","잔량"],rows,[2,3,4])}</section>`;
}
function rfqPanel(canBuy) {
  if (!rfqs.length && !canBuy) return "";
  return `<section class="panel section" id="rfq-detail" tabindex="-1" aria-labelledby="rfq-title"><div class="section-head"><h2 id="rfq-title">견적요청 (RFQ)</h2></div>
    ${rfqs.length ? `<label>조회할 RFQ<select id="rfq-select">${rfqs.map(row => `<option value="${esc(row.name)}"
      ${row.name === rfqId ? "selected" : ""}>${esc(row.name)}</option>`).join("")}</select></label>` : ""}
    ${canBuy ? `<details class="inline-form" ${rfqs.length ? "" : "open"}><summary>공급사를 선택해 RFQ 만들기</summary>
      ${suppliers.length ? `<form id="rfq-form" class="stack"><fieldset class="supplier-picker"><legend>대상 공급사</legend>
        ${suppliers.map((row,index) => `<label class="checkbox"><input type="checkbox" name="supplier" value="${index}">
          ${esc(row.vendor)} · ${esc(row.name)} <small>${esc(row.contact_name)}</small></label>`).join("")}</fieldset>
        <div><button id="rfq-submit" class="primary">RFQ 생성</button></div></form>` : '<p class="muted">선택할 활성 공급사가 없습니다.</p>'}</details>` : ""}
    </section>`;
}
function mailCard(supplier) {
  const message = messages.find(row => row.vendor === supplier.vendor);
  const vendor = esc(supplier.vendor), name = esc(supplierName(supplier.vendor));
  const button = (action,label,primary = false) => `<button id="${action}-${vendor}" type="button" data-action="${action}"
    data-vendor="${vendor}" ${primary ? 'class="primary"' : ""}>${label}</button>`;
  if (!message) return `<div class="mail-card mail-content"><div class="mail-head"><h3>${vendor} · ${name}</h3>
    ${button("draft","메일 초안 만들기")}</div></div>`;
  const delivery = message.delivery_status, key = `${message.id}/${message.revision}`, edit = edits.get(key);
  const attempts = message.attempts.map(row => {
    const time = new Date(row.happened_at.replace(" ","T") + "Z");
    return `<li>${esc(statusLabels[row.outcome])} · ${esc(time.toLocaleString("ko-KR"))}</li>`;
  }).join("");
  return `<details class="mail-card" open><summary><strong>${vendor} · ${name}</strong>${pill(delivery ?? "draft")}
    ${message.reply_quote ? '<span> · 회신 등록</span>' : ""}</summary>
    <div class="mail-content"><div class="meta"><span>받는 사람 ${esc(message.recipient)}</span><span>첨부 ${esc(message.filename)}</span>
      <span>버전 ${message.revision}</span></div>
    ${message.state === "draft" ? `<form class="stack mail-form" data-vendor="${vendor}" data-key="${key}">
      <label>${vendor} 메일 제목<input name="subject" maxlength="200" value="${esc(edit?.subject ?? message.subject)}" required></label>
      <label>${vendor} 메일 본문<textarea name="body" maxlength="10000" rows="5" required>${esc(edit?.body ?? message.body)}</textarea></label>
      <div class="actions"><button id="save-${vendor}">초안 저장</button>${button("send","발송 승인",true)}</div></form>`
      : `<h3>${esc(message.subject)}</h3><pre>${esc(message.body)}</pre>`}
    ${attempts ? `<ol aria-label="${vendor} 처리 이력">${attempts}</ol>` : ""}
    <div class="actions">${delivery === "queued" ? button("fail","실패 시뮬레이션") : ""}
      ${["queued","failed"].includes(delivery) ? button("process",delivery === "failed" ? "로컬 재시도" : "로컬 큐 처리",true) : ""}
      ${delivery === "accepted" && !message.reply_quote ? button("reply","모의 회신 등록",true) : ""}</div></div></details>`;
}
function quoteOptions(list) {
  return list.map(row => option(row.name, `${row.vendor} · ${supplierName(row.vendor)} · ${row.external_number}`)).join("");
}
function comparisonPanel(canBuy) {
  const comparison = quotes.flatMap(quote => quote.lines.map(line => `<tr>
    <th scope="row">${esc(quote.vendor)} · ${esc(supplierName(quote.vendor))}</th><td>${esc(itemName(line.item_code))}</td>
    <td class="number">${qty(line.offered_milli)} ${esc(unitLabel(line.uom_code))}</td><td class="number">${money(line.unit_minor,rfq.currency)}</td>
    <td>${esc(line.delivery_on)}</td><td>${esc(quote.valid_till)}</td></tr>`)).join("");
  const options = quoteOptions(quotes);
  return `<section class="panel section" id="quote-detail" tabindex="-1" aria-labelledby="quote-title"><div class="section-head"><h2 id="quote-title" tabindex="-1">공급사 견적 비교</h2></div>
    ${quotes.length ? table("공급사 견적 비교",["공급사","원본 품목","제안 수량","단가","납품일","유효일"],comparison,[2,3])
      : '<p class="muted">등록된 견적이 없습니다.</p>'}
    ${canBuy && quotes.length ? `<form id="handoff-form" class="inline-form"><h3>추천 견적 선정</h3>
      <div class="fields"><label>1순위<select name="first" required><option value="">견적 선택</option>${options}</select></label>
        ${quotes.length > 1 ? `<label>2순위<select name="second"><option value="">선택 안 함</option>${options}</select></label>` : ""}</div>
      <label>선정 사유<input name="selection_reason" maxlength="1000" required></label>
      <button id="handoff-submit" class="primary">추천 견적 전송</button></form>` : ""}
    ${handoffs.length ? `<ul class="receipts" aria-label="견적 전송 이력">${handoffs.map(receipt => `<li><strong>견적 전송 완료</strong>
      · ${receipt.offers.map(id => esc(quotes.find(quote => quote.name === id)?.vendor ?? id)).join(" → ")}
      <span class="handoff-reason"> · ${esc(receipt.selection_reason)}</span></li>`).join("")}</ul>` : ""}</section>`;
}
function orderPanel(canBuy) {
  const orderList = orders.map(order => {
    const rows = order.lines.map(line => `<tr><th scope="row">${esc(request.lines.find(item => item.idx === line.request_idx)?.item_name)}</th>
      <td class="number">${qty(line.qty_milli)}</td><td class="number">${money(line.unit_minor,order.currency)}</td>
      <td class="number">${money(line.tax_minor,order.currency)}</td><td class="number">${money(line.gross_minor,order.currency)}</td></tr>`).join("");
    return `<div class="order"><p class="document-id"><strong>${esc(order.vendor)} · ${esc(order.name)}</strong> ${pill(order.status)}</p>
      ${table("발주 라인",["원본 품목","발주 수량","단가","세액","합계"],rows,[1,2,3,4])}</div>`;
  }).join("");
  const active = quotes.filter(quote => quote.valid_till >= localDate());
  return `<section class="panel section" id="order-detail" tabindex="-1" aria-labelledby="order-title"><div class="section-head"><h2 id="order-title">발주 내역</h2></div>
    ${orderList || '<p class="muted" id="no-orders">발주 내역이 없습니다.</p>'}
    ${canBuy && active.length && request.lines.some(line => line.remaining_milli > 0) ? `<form id="order-form" class="inline-form">
      <label>발주할 견적<select id="order-quote" name="quote" required><option value="">견적 선택</option>${quoteOptions(active)}</select></label>
      <div id="order-lines" class="stack"></div><button id="order-submit" class="primary">발주 확정</button></form>` : ""}</section>`;
}
function requestLinks(rows) {
  return rows.map(row => `<a class="request-link" href="${url(row.name)}"
    data-request="${esc(row.name)}" aria-current="${!formMode && row.name === selected}"><strong>${esc(row.reason)}</strong>
    <div class="row">${pill(row.status)}<small>${esc(row.schedule_date)}</small></div></a>`).join("");
}

async function render() {
  if (!user) { signIn(); return; }
  account.innerHTML = `<div class="identity"><strong>${esc(roles[user.role])} · ${esc(user.login)}</strong><small>${esc(user.company_id)} / ${esc(user.plant_code)}</small></div>
    <button id="change-account" type="button" data-action="logout">계정 전환</button>`;
  requests = await api("/requests");
  const active = requests.filter(row => row.status !== "cancelled");
  const withdrawn = requests.filter(row => row.status === "cancelled");
  if (!requests.some(row => row.name === selected)) setRequest(active[0]?.name);
  let detail = formMode ? requestForm(formMode === "edit" ? request : null) : "";
  const links = [];
  if (!formMode && selected) {
    [request, rfqs, handoffs, orders] = await Promise.all([
      api(rp()), api(rp()+"/rfqs"), api(rp()+"/handoffs"), api(rp()+"/orders"),
    ]);
    const canBuy = user.role === "buyer" && request.status === "approved";
    if (!rfqs.some(row => row.name === rfqId)) rfqId = rfqs[0]?.name;
    detail = requestPanel() + rfqPanel(canBuy);
    links.push(["request-detail","구매요청"]);
    if (canBuy || rfqs.length) links.push(["rfq-detail","견적요청"]);
    if (rfqId) {
      [rfq,quotes,messages] = await Promise.all([
        api(fp()),api(fp()+"/quotes"),user.role === "buyer" ? api(fp()+"/mail") : [],
      ]);
      if (user.role === "buyer") detail += `<section class="panel section" id="mail-detail" tabindex="-1" aria-labelledby="mail-title"><div class="section-head">
        <div><h2 id="mail-title" tabindex="-1">RFQ 메일</h2><p class="lede">로컬 발송 큐와 공급사 모의 회신</p></div></div>
        <div class="stack">${rfq.suppliers.map(mailCard).join("")}</div></section>`;
      detail += comparisonPanel(canBuy) + orderPanel(canBuy);
      if (user.role === "buyer") links.push(["mail-detail","RFQ 메일"]);
      links.push(["quote-detail","견적 비교"], ["order-detail","발주 내역"]);
    }
  }
  const documentNav = links.length > 1 ? `<nav class="document-nav" aria-label="문서 내 탐색">
    ${links.map(([id,label]) => `<a href="#${id}">${label}</a>`).join("")}</nav>` : "";
  app.innerHTML = `<div class="page-head"><h1 id="page-title" tabindex="-1">구매 운영</h1>
    ${user.role === "requester" && !formMode ? '<button id="new-request" type="button" class="primary" data-action="open-create">새 구매요청</button>' : ""}
    </div><div class="workspace"><aside class="worklist" aria-labelledby="worklist-title">
    <div class="queue-title"><h2 id="worklist-title">구매요청 목록</h2><small>${active.length}건</small></div>
    <nav class="request-list" aria-label="구매요청 목록">${requestLinks(active) ||
      '<p class="empty">표시할 구매요청이 없습니다.</p>'}</nav>
    ${withdrawn.length ? `<details class="withdrawn-list" ${withdrawn.some(row => row.name === selected) ? "open" : ""}>
      <summary>철회한 요청 ${withdrawn.length}건</summary>
      <nav class="request-list" aria-label="철회한 요청">${requestLinks(withdrawn)}</nav></details>` : ""}</aside>
    <div class="document-flow stack">${documentNav}${detail || '<section class="panel empty">구매요청이 등록되면 여기에 표시됩니다.</section>'}</div></div>`;
}
async function loadAccount() {
  if (user) [items,suppliers] = await Promise.all([api("/items"),api("/suppliers")]);
  await render();
}
async function run(control, work) {
  if (busy) return;
  busy = true;
  const id = control?.id, disable = control && "disabled" in control;
  errorBox.hidden = true;
  notice.textContent = "";
  if (disable) control.disabled = true;
  try {
    const result = await work();
    if (result?.notice) notice.textContent = result.notice;
    if (result?.focus) document.getElementById(result.focus)?.focus();
    else if (id && !control.isConnected) document.getElementById(id)?.focus({preventScroll:true});
  } catch (error) {
    if (error.status === 401 && user) { user = null; edits.clear(); signIn(); }
    if (disable) control.disabled = false;
    showError(error);
  } finally {
    if (disable) control.disabled = false;
    busy = false;
  }
}
document.addEventListener("click", event => {
  const target = event.target.closest("[data-action], [data-request]");
  if (!target) return;
  event.preventDefault();
  const action = target.dataset.action;
  if (action === "add-line") {
    const list = document.querySelector("#request-lines");
    list.insertAdjacentHTML("beforeend",lineField());
    list.lastElementChild.querySelector("select").focus();
    return;
  }
  if (action === "remove-line") {
    const row = target.closest(".line-field"), other = row.previousElementSibling ?? row.nextElementSibling;
    if (other) { row.remove(); other.querySelector("select").focus(); }
    return;
  }
  run(target,async () => {
    if (target.dataset.request) {
      setRequest(target.dataset.request); rfqId = null; formMode = null;
      await render(); return {focus:"request-title"};
    }
    if (action === "logout") {
      await api("/auth/logout",{}); user = null; formMode = null; edits.clear();
      signIn(); return {focus:"login-title"};
    }
    if (action === "open-create" || action === "open-edit" || action === "close-create") {
      const previousMode = formMode;
      formMode = { "open-create": "new", "open-edit": "edit", "close-create": null }[action];
      await render();
      return {focus:formMode ? "new-title" : previousMode === "edit" ? "edit-request" : "new-request"};
    }
    if (action === "open-withdrawal") {
      document.querySelector("#withdrawal-dialog").showModal();
      return;
    }
    if (action === "close-withdrawal") {
      document.querySelector("#withdrawal-dialog").close();
      return;
    }
    if (action === "cancel-request") {
      document.querySelector("#withdrawal-dialog").close();
      await api(rp(),undefined,"DELETE");
      await render();
      return {focus:"request-title",notice:"구매요청을 철회했습니다."};
    }
    if (action === "review" || action === "approve") {
      const changed = await api(rp()+"/"+action,{});
      await render(); return {focus:"request-title",notice:statusLabels[changed.status]};
    }
    const vendor = target.dataset.vendor, message = messages.find(row => row.vendor === vendor);
    if (action === "draft") await api(mp(vendor,"draft"),{});
    if (action === "send") {
      const edited = new FormData(target.closest("form"));
      if (edited.get("subject") !== message.subject || edited.get("body") !== message.body) {
        throw new Error("수정한 내용을 저장한 뒤 발송을 승인해 주세요.");
      }
      await api(mp(vendor,"approve"),{revision:message.revision,approval_key:`mail-${message.id}-r${message.revision}`});
    }
    if (action === "process" || action === "fail") {
      await api(mp(vendor,"process"),{attempt:message.attempts.length + 1,outcome:action === "fail" ? "failed" : "accepted"});
    }
    if (action === "reply") await api(mp(vendor,"reply"),{});
    await render();
    const focus = {draft:`save-${vendor}`,send:`process-${vendor}`,fail:`process-${vendor}`,process:`reply-${vendor}`,reply:"quote-title"};
    return {focus:focus[action],notice:action === "reply" ? `${vendor} 모의 회신 등록 완료` : "메일 상태가 갱신되었습니다."};
  });
});
document.addEventListener("submit", event => {
  event.preventDefault();
  const form = event.target, data = new FormData(form);
  run(event.submitter,async () => {
    if (form.id === "login-form") {
      user = await api("/auth/login",{account:data.get("account")}); await loadAccount(); return {focus:"page-title"};
    }
    if (form.id === "request-form") {
      const values = data.getAll("quantity");
      const editing = formMode === "edit";
      const payload = {
        transaction_date:data.get("transaction_date"),schedule_date:data.get("schedule_date"),reason:data.get("reason"),
        lines:data.getAll("item_code").map((item,index) => ({item_code:item,qty_milli:milli(values[index])})),
      };
      if (editing) payload.version = request.version;
      const saved = await api(editing ? rp() : "/requests",payload,editing ? "PATCH" : "POST");
      setRequest(saved.name); formMode = null; await render();
      return {focus:"request-title",notice:editing ? "변경사항을 저장했습니다." : "구매요청 등록 완료"};
    }
    if (form.id === "rfq-form") {
      if (!data.getAll("supplier").length) throw new Error("공급사를 선택해 주세요.");
      const added = await api(rp()+"/rfqs",{suppliers:data.getAll("supplier").map(index => ({
        vendor:suppliers[index].vendor,contact_code:suppliers[index].contact_code,
      }))});
      rfqId = added.name; await render(); return {focus:"rfq-select",notice:"RFQ가 생성되었습니다."};
    }
    if (form.matches(".mail-form")) {
      const message = messages.find(row => row.vendor === form.dataset.vendor);
      await api(mp(message.vendor,"draft"),{revision:message.revision,subject:data.get("subject"),body:data.get("body")});
      edits.delete(form.dataset.key); await render(); return {notice:"메일 초안이 저장되었습니다."};
    }
    if (form.id === "handoff-form") {
      const offers = [data.get("first"),data.get("second")].filter(Boolean);
      if (new Set(offers).size !== offers.length) throw new Error("순위별로 서로 다른 견적을 선택해 주세요.");
      await api(rp()+"/handoffs",{approval_key:crypto.randomUUID(),offers,selection_reason:data.get("selection_reason")});
      await render(); return {notice:"추천 견적을 전송했습니다."};
    }
    if (form.id === "order-form") {
      const lines = [...form.querySelectorAll("[data-quote-idx]")].filter(input => !input.disabled && Number(input.value) > 0);
      if (!lines.length) throw new Error("한 품목 이상의 발주 수량을 입력해 주세요.");
      await api(rp()+"/orders",{quote:data.get("quote"),lines:lines.map(input => ({
        quote_idx:Number(input.dataset.quoteIdx),qty_milli:milli(input.value),
      }))});
      await render(); return {notice:"발주가 확정되었습니다. 원본 구매요청에서 잔량을 확인할 수 있습니다.",focus:"request-title"};
    }
  });
});
app.addEventListener("input", event => {
  const form = event.target.closest(".mail-form");
  if (form) {
    const data = new FormData(form);
    edits.set(form.dataset.key,{subject:data.get("subject"),body:data.get("body")});
  }
});
app.addEventListener("change", event => {
  if (event.target.id === "rfq-select") run(event.target,async () => {
    rfqId = event.target.value; await render();
  });
  if (event.target.name === "item_code") {
    const item = items.find(row => row.code === event.target.value);
    const row = event.target.closest(".line-field"), input = row.querySelector('input[name="quantity"]');
    input.disabled = !item;
    input.min = input.step = quantityStep(item?.uom_code);
    row.querySelector(".quantity-label").textContent = item ? "요청 수량 (" + unitLabel(item.uom_code) + ")" : "요청 수량";
  }
  if (event.target.id === "order-quote") {
    const quote = quotes.find(row => row.name === event.target.value);
    document.querySelector("#order-lines").innerHTML = (quote?.lines ?? []).map(line => {
      const remaining = request.lines.find(item => item.idx === line.request_idx)?.remaining_milli ?? 0;
      const used = orders.filter(order => order.status === "ordered" && order.quote === quote.name)
        .flatMap(order => order.lines).filter(orderLine => orderLine.quote_idx === line.idx)
        .reduce((sum, orderLine) => sum + orderLine.qty_milli, 0);
      const step = quantityStep(line.uom_code), stepMilli = step * 1000;
      const available = Math.max(0, Math.min(remaining, line.offered_milli - used));
      const max = Math.floor(available / stepMilli) * stepMilli;
      return `<label>${esc(itemName(line.item_code))} 발주 수량 · 요청 잔량 ${qty(remaining)} ${esc(unitLabel(line.uom_code))}
        <input aria-label="${esc(itemName(line.item_code))} 발주 수량" data-quote-idx="${line.idx}" type="number"
          min="0" step="${step}" max="${max / 1000}" ${max ? "" : "disabled"}></label>`;
    }).join("");
  }
});
(async () => {
  try { user = await api("/auth/me"); }
  catch (error) { if (error.status !== 401) throw error; }
  await loadAccount();
})().catch(showError);
