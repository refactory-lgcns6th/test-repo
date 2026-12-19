"use strict";

const app = document.querySelector("#app");
const account = document.querySelector("#account");
const errorBox = document.querySelector("#error");
const notice = document.querySelector("#notice");
const statusLabels = {
  "Draft": "작성 중", "Pending Review": "검토 대기", "Reviewed": "검토 완료", "Rejected": "반려",
  "Approved": "구매 승인", "Cancelled": "취소", "Submitted": "제출",
  "Pending": "발주 대기", "Partially Ordered": "부분 발주", "Ordered": "발주 완료", "Stopped": "중지",
  "To Receive and Bill": "입고·정산 대기", "On Hold": "보류", "Closed": "종료",
  draft: "초안", queued: "발송 대기", failed: "처리 실패", accepted: "로컬 접수",
};
const actionLabels = {
  "Submit for Review": "검토 요청", "Review": "검토 완료", "Reject": "반려", "Approve": "구매 승인",
  "Revise": "다시 작성", "Cancel": "요청 취소",
};
const docState = doc => ["Draft","Submitted","Cancelled"][doc.docstatus];
const roles = {requester: "요청자", buyer: "구매 담당자", approver: "승인자"};
const number = new Intl.NumberFormat("ko-KR", {maximumFractionDigits: 3});
const edits = new Map();
const stages = {request:"requests", rfq:"rfqs", quotes:"quotes", order:"orders"};
const views = {requests:"구매요청", rfqs:"견적요청", quotes:"공급사 견적", orders:"발주서"};
const documents = {
  rfqs: {columns:["RFQ 번호","원본 요청번호","대상 공급사","통화","견적요청일"], numeric:[2]},
  quotes: {columns:["견적번호","공급사 견적번호","공급사","견적요청 번호","원본 요청번호","견적 유효일","상태"], numeric:[]},
  orders: {columns:["발주번호","공급사","출처 견적번호","원본 요청번호","발주 합계","상태"], numeric:[4]},
};
const dirtyForms = new Set();
let user, rfqId, request, rfq, selected, documentId;
let section = stages.request;
let pendingHistory = false;
let documentRows = [];
const documentQueries = {};
let requests = [], items = [], suppliers = [], quotes = [], messages = [], orders = [], rfqs = [];
let formMode = null, busy = false;
let requestQuery = "", requestStatus = "active";

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
}
const enc = encodeURIComponent;
const qty = milli => number.format(milli / 1000);
const money = (minor, currency) => number.format(minor) + (currency === "KRW" ? "원" : ` ${esc(currency)} 최소 단위`);
const quantityStep = unit => unit === "EA" ? 1 : 0.001;
const unitLabel = unit => ({EA:"개", M:"m"})[unit] ?? unit;
const option = (value, label) => `<option value="${esc(value)}">${esc(label)}</option>`;
const pill = state => `<span class="pill ${esc(String(state).toLowerCase().replace(/[^a-z]+/g,"-"))}">${esc(statusLabels[state] ?? state)}</span>`;
const supplierName = code => suppliers.find(item => item.supplier === code)?.name ?? code;
const orderable = doc => doc.docstatus === 1 && ["Pending","Partially Ordered"].includes(doc.status);
const itemName = code => items.find(item => item.code === code)?.name ?? code;
const rp = () => `/requests/${enc(selected)}`;
const fp = () => `/rfqs/${enc(rfqId)}`;
const mp = (vendor, step) => `${fp()}/mail/${enc(vendor)}/${step}`;
const url = (id, view = stages.request, selectedRfq = null, doc = null, form = null) => {
  const params = new URLSearchParams();
  if (view !== stages.request) params.set("view",view);
  if (id) params.set("request",id);
  if (selectedRfq && view !== stages.request) params.set("rfq",selectedRfq);
  if (doc) params.set("doc",doc);
  if (form) params.set("form",form);
  return params.size ? `/?${params}` : "/";
};
const link = (href, label, className = "") =>
  `<a href="${esc(href)}" data-route class="${className}">${esc(label)}</a>`;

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
function writeRoute(push = false) {
  const target = url(selected,section,rfqId,documentId,formMode);
  if (location.pathname + location.search !== target) {
    if (push) history.pushState(null, "", target);
    else history.replaceState(null, "", target);
  }
}

function readRoute(search = location.search) {
  const params = new URLSearchParams(search);
  const view = params.get("view"), oldStage = params.get("stage");
  const panel = Object.hasOwn(views,view) ? view : Object.hasOwn(stages,oldStage) ? stages[oldStage] : stages.request;
  const id = params.get("request"), form = params.get("form");
  return {id, panel, rfq:params.get("rfq"), doc:params.get("doc"),
    form:panel === stages.request && (form === "new" || (form === "edit" && id)) ? form
      : panel === stages.quotes && id && (form === "quote" || form === "amend") ? form : null};
}

function useRoute(route) {
  selected = route.id;
  section = route.panel;
  rfqId = route.rfq;
  documentId = route.doc;
  formMode = route.form;
}
useRoute(readRoute());

async function navigate(href, focus = "page-title") {
  if (!confirmDiscard()) return;
  edits.clear();
  useRoute(readRoute(new URL(href,location.href).search));
  writeRoute(true);
  await render();
  return {focus};
}

function hasUnsaved(except = "", includeMail = true) {
  return [...dirtyForms].some(id => id !== except) || (includeMail && edits.size > 0);
}

function confirmDiscard(except, includeMail = true) {
  return !hasUnsaved(except, includeMail) || window.confirm("저장하지 않은 입력이 있습니다. 화면을 이동하시겠습니까?");
}

function markDirty(form) {
  if (form?.id && ["request-form","rfq-form","quote-form","order-form"].includes(form.id)) dirtyForms.add(form.id);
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
    <p class="lede">업무 계정을 선택하세요.</p>
    <form id="login-form" class="stack"><label>업무 계정<select name="account">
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
    ${link(url(existing?.name), "닫기", "action-link")}</div>
    <form id="request-form" class="stack"><div class="fields">
      <label>요청일<input name="transaction_date" type="date" value="${esc(existing?.transaction_date ?? localDate())}" required></label>
      <label>필요일<input name="schedule_date" type="date" value="${esc(existing?.schedule_date ?? localDate(7))}" required></label></div>
      <label>요청 사유<textarea name="reason" rows="2" maxlength="1000" required>${esc(existing?.reason)}</textarea></label>
      <div id="request-lines" class="stack">${existing ? existing.items.map(lineField).join("") : lineField()}</div>
      <div class="actions"><button type="button" data-action="add-line">품목 추가</button>
        <button id="request-submit" class="primary">${existing ? "변경사항 저장" : "구매요청 등록"}</button></div></form></section>`;
}
function requestActions() {
  const buttons = request.transitions.map(({action}, index) => `<button id="${index ? `workflow-${index}` : "request-action"}"
    type="button" class="${["Reject","Cancel"].includes(action) ? "danger" : "primary"}" data-action="workflow"
    data-workflow="${esc(action)}">${esc(actionLabels[action] ?? action)}</button>`).join("");
  const manager = ["buyer","approver"].includes(user.role) && request.docstatus === 1;
  const stop = manager && orderable(request) ? '<button id="request-stop" type="button" data-action="stop">중지</button>'
    : manager && request.status === "Stopped" ? '<button id="request-stop" type="button" data-action="reopen">다시 열기</button>' : "";
  const edit = request.can_edit && user.role === "requester" ? `${link(url(request.name,stages.request,null,null,"edit"), "수정", "action-link")}
    <button type="button" class="danger" data-action="open-withdrawal">요청 삭제</button>
    <dialog id="withdrawal-dialog" aria-labelledby="withdrawal-title"><h3 id="withdrawal-title">구매요청 삭제</h3>
      <p>작성 중이거나 반려된 요청만 삭제할 수 있습니다. 삭제 기록은 감사 이력에 남습니다.</p>
      <div class="actions"><button type="button" data-action="close-withdrawal" autofocus>닫기</button>
        <button type="button" class="danger" data-action="cancel-request">삭제 확인</button></div>
    </dialog>` : "";
  return buttons || stop || edit ? `<div class="actions">${buttons}${stop}${edit}</div>` : "";
}

function requestPanel() {
  const legacyFraction = request.items.some(line => line.uom_code === "EA" &&
    [line.qty_milli, line.ordered_milli].some(value => value % 1000));
  const rows = request.items.map(line => `<tr data-item="${esc(line.item_code)}">
    <th scope="row">${esc(line.item_name)} <small class="muted">${esc(line.item_code)}</small></th>
    <td>${esc(unitLabel(line.uom_code))}</td><td class="number">${qty(line.qty_milli)}</td>
    <td class="number ordered">${qty(line.ordered_milli)}</td><td class="number remaining">${qty(line.remaining_milli)}</td></tr>`).join("");
  return `<section class="panel section" id="request-detail" tabindex="-1" aria-labelledby="request-title"><div class="section-head">
    <h2 id="request-title" tabindex="-1">원본 구매요청</h2>
    </div><p class="reason">${esc(request.reason)}</p>
    ${legacyFraction ? '<p class="muted row-note">기존 기록에 소수 수량이 있습니다. 새 요청과 발주는 개(EA) 단위의 정수만 입력할 수 있습니다.</p>' : ""}
    ${table("원본 요청 수량과 잔량",["품목","단위","요청 수량","발주 수량","잔량"],rows,[2,3,4])}</section>`;
}
function rfqPanel(canBuy) {
  if (!rfqs.length && !canBuy) return `<section class="panel section" aria-labelledby="rfq-title">
    <h2 id="rfq-title" tabindex="-1">견적요청</h2><p class="lede">${request.docstatus === 1 ? "등록된 견적요청이 없습니다." : "구매 승인 후 견적을 요청할 수 있습니다."}</p>
    </section>`;
  const lines = rfqId ? rfq.items.map(line => `<tr>
    <th scope="row">${esc(itemName(line.item_code))} <small class="muted">${esc(line.item_code)}</small></th>
    <td class="number">${qty(line.qty_milli)} ${esc(unitLabel(line.uom_code))}</td>
    <td>${esc(line.material_request)} / ${line.material_request_item}</td></tr>`).join("") : "";
  return `<section class="panel section" id="rfq-detail" tabindex="-1" aria-labelledby="rfq-title"><div class="section-head"><h2 id="rfq-title">견적요청 (RFQ)</h2></div>
    ${rfqId ? `<p class="rfq-suppliers">${pill(docState(rfq))} <strong>대상 공급사</strong> ${rfq.suppliers.map(({supplier, quote_status}) =>
      `${esc(supplier)} · ${esc(supplierName(supplier))} (${quote_status === "Received" ? "견적 받음" : "대기"})`).join(" / ")}</p>
      ${rfq.material_requests.length > 1 ? `<p class="meta">이 견적요청에 묶인 구매요청 ${rfq.material_requests.map(esc).join(", ")}</p>` : ""}
      ${table("견적요청 품목",["품목","요청 수량","원본 요청 / 행"],lines,[1])}` : ""}
    ${canBuy ? `<details class="inline-form" ${rfqs.length ? "" : "open"}><summary>공급사를 선택해 RFQ 만들기</summary>
      ${suppliers.length ? `<form id="rfq-form" class="stack"><fieldset class="supplier-picker"><legend>대상 공급사</legend>
        ${suppliers.map((row,index) => `<label class="checkbox"><input type="checkbox" name="supplier" value="${index}">
          ${esc(row.supplier)} · ${esc(row.name)} <small>${esc(row.contact_name)}</small></label>`).join("")}</fieldset>
        <div><button id="rfq-submit" class="primary">RFQ 생성</button></div></form>` : '<p class="muted">선택할 활성 공급사가 없습니다.</p>'}</details>` : ""}
    </section>`;
}
function mailCard(supplier) {
  const message = messages.find(row => row.vendor === supplier.supplier);
  const vendor = esc(supplier.supplier), name = esc(supplierName(supplier.supplier));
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
  return list.map(row => option(row.name, `${row.supplier} · ${supplierName(row.supplier)} · ${row.external_number}`)).join("");
}
function comparisonPanel() {
  const comparison = (rfq?.items ?? []).flatMap(item => quotes.flatMap(quote => quote.items
    .filter(line => line.request_for_quotation === rfqId && line.request_for_quotation_item === item.idx)
    .map(line => `<tr class="${quote.docstatus === 2 ? "muted" : ""}"><th scope="row">${esc(itemName(line.item_code))} <small class="muted">${esc(line.item_code)}</small></th>
      <td>${esc(quote.supplier)} · ${esc(supplierName(quote.supplier))}</td>
      <td>${link(url(selected,stages.quotes,rfqId,quote.name),quote.name)}</td>
      <td class="number">${qty(line.qty_milli)} ${esc(unitLabel(line.uom_code))}</td>
      <td class="number">${money(line.unit_minor,quote.currency)}</td>
      <td>${esc(line.delivery_on)}</td><td>${esc(quote.valid_till)}</td><td>${pill(docState(quote))}</td></tr>`))).join("");
  return `<section class="panel section" id="quote-detail" tabindex="-1" aria-labelledby="quote-title"><div class="section-head"><div><h2 id="quote-title" tabindex="-1">공급사 견적 비교</h2><p class="document-id">${esc(rfqId ?? "RFQ 미등록")}</p></div></div>
    ${quotes.length ? table("공급사 견적 비교",["원본 품목","공급사","견적번호","제안 수량","단가","납품일","유효일","상태"],comparison,[3,4])
      : '<p class="muted">등록된 견적이 없습니다.</p>'}</section>`;
}
function orderPanel(canBuy, orderDocument = null) {
  const displayed = orderDocument ? [orderDocument] : [];
  const orderList = displayed.map(order => {
    const total = order.items.reduce((sum, line) => sum + line.gross_minor, 0);
    const rows = order.items.map(line => `<tr><th scope="row">${esc(line.item_name)} <small class="muted">${esc(line.material_request)} / ${line.material_request_item}</small></th>
      <td class="number">${qty(line.qty_milli)}</td><td class="number">${money(line.unit_minor,order.currency)}</td>
      <td class="number">${money(line.tax_minor,order.currency)}</td><td class="number">${money(line.gross_minor,order.currency)}</td></tr>`).join("");
    return `<div class="order"><div class="order-header"><p><strong>${esc(order.name)}</strong> · ${esc(supplierName(order.supplier))} ${pill(order.status)}</p>
      <p class="number">발주 합계 <strong>${money(total,order.currency)}</strong></p></div>
      <p class="meta order-source">출처 견적 ${order.supplier_quotations.map(name =>
        link(url(selected,stages.quotes,order.request_for_quotations[0],name),name)).join(", ")}
        · 원본 요청 ${order.material_requests.map(name => link(url(name),name)).join(", ")}</p>
      ${user.role === "buyer" && order.docstatus === 1 ? '<div class="actions"><button id="order-cancel" type="button" class="danger" data-action="cancel-order">발주 취소</button></div>' : ""}
      ${table("발주 라인",["원본 품목","발주 수량","단가","세액","합계"],rows,[1,2,3,4])}</div>`;
  }).join("");
  const active = quotes.filter(quote => quote.docstatus === 1 && quote.valid_till >= localDate());
  return `<section class="panel section" id="order-detail" tabindex="-1" aria-labelledby="order-title"><div class="section-head"><h2 id="order-title">발주 내역</h2></div>
    ${orderDocument ? orderList : `<p class="meta order-count">이 요청의 발주 ${orders.length}건</p>`}
    ${!orderDocument && !active.length ? '<p class="lede">발주에 사용할 유효 견적이 없습니다.</p>' : ""}
    ${!orderDocument && active.length && !request.items.some(line => line.remaining_milli > 0)
      ? '<p class="lede">발주할 요청 잔량이 없습니다.</p>' : ""}
    ${!orderDocument && canBuy && rfqId && active.length && request.items.some(line => line.remaining_milli > 0) ? `<form id="order-form" class="inline-form">
      <label>발주할 견적<select id="order-quote" name="quote" required><option value="">견적 선택</option>${quoteOptions(active)}</select></label>
      <div id="order-lines" class="stack"></div><button id="order-submit" class="primary">발주 확정</button></form>` : ""}</section>`;
}
function renderRequestRows() {
  const query = requestQuery.trim().toLowerCase();
  const filtered = requests.filter(row =>
    (requestStatus === "active" ? row.workflow_state !== "Cancelled" : row.workflow_state === requestStatus)
    && (!query || row.name.toLowerCase().includes(query) || row.reason.toLowerCase().includes(query)));
  const rows = filtered.map(row => `<tr class="${row.name === selected ? "current-request" : ""}">
    <th scope="row">${link(url(row.name),row.name,"request-link")}</th>
    <td class="request-reason" title="${esc(row.reason)}">${esc(row.reason)}</td>
    <td class="wide-column">${esc(row.owner)}</td><td class="wide-column">${esc(row.transaction_date)}</td><td class="wide-column">${esc(row.schedule_date)}</td>
    <td>${pill(row.workflow_state)}${row.docstatus === 1 ? " "+pill(row.status) : ""}</td></tr>`).join("");
  document.querySelector("#request-results").innerHTML = table("구매요청 목록",
    ["요청번호","요청 사유","요청자","요청일","필요일","상태"],
    rows || '<tr><td class="empty" colspan="6">조건에 맞는 구매요청이 없습니다.</td></tr>',[]);
  document.querySelector("#request-count").textContent = `조회 ${filtered.length}건`;
  const queue = app.querySelector("[data-queue]");
  if (queue) queue.setAttribute("aria-pressed", String(requestStatus === queue.dataset.queue));
}

function worklist() {
  const queue = {buyer:["Pending Review","검토 대기"],approver:["Reviewed","승인 대기"]}[user.role];
  return `<section class="panel worklist" aria-labelledby="worklist-title">
    <div class="worklist-head"><h2 id="worklist-title" tabindex="-1">구매요청 목록</h2>
      ${queue ? `<button type="button" id="queue-filter" data-action="filter-queue" data-queue="${queue[0]}">${queue[1]}</button>` : ""}
    </div>
    <div class="worklist-filters">
      <label for="request-query">검색어</label><input id="request-query" name="query" type="search" placeholder="요청번호 또는 사유" value="${esc(requestQuery)}">
      <label for="request-status">상태</label><select id="request-status" name="status">
        ${Object.entries({active:"취소 제외",...Object.fromEntries(["Draft","Pending Review","Reviewed","Rejected","Approved","Cancelled"]
          .map(state => [state,statusLabels[state]]))}).map(([value,label]) =>
            `<option value="${value}" ${value === requestStatus ? "selected" : ""}>${label}</option>`).join("")}
      </select>
    </div>
    <p class="result-count" id="request-count" role="status"></p>
    <div id="request-results"></div>
  </section>`;
}

function documentList() {
  const query = (documentQueries[section] ?? "").trim().toLowerCase();
  const filtered = documentRows.filter(row => [row.name,row.rfq,...row.material_requests,row.external_number,row.supplier,
    row.supplier && supplierName(row.supplier)].some(value => value?.toLowerCase().includes(query)));
  const {columns,numeric} = documents[section];
  const rows = filtered.map(row => {
    const ref = link(url(row.request_name),row.request_name);
    const rfqLink = link(url(row.request_name,stages.rfq,row.rfq),row.rfq);
    const doc = link(url(row.request_name,section,row.rfq,section === stages.rfq ? null : row.name),row.name);
    const supplier = row.supplier ? esc(`${row.supplier} · ${supplierName(row.supplier)}`) : "";
    const cells = section === stages.rfq
      ? [row.material_requests.map(name => link(url(name),name)).join(", "),`${row.supplier_count}곳`,esc(row.currency),esc(row.transaction_date)]
      : section === stages.quotes
        ? [esc(row.external_number),supplier,rfqLink,ref,esc(row.valid_till),pill(docState(row))]
        : [supplier,link(url(row.request_name,stages.quotes,row.rfq,row.quote),row.quote),ref,
           money(row.total_minor,row.currency),pill(row.status)];
    return `<tr><th scope="row">${doc}</th>${cells.map((cell,i) =>
      `<td${numeric.includes(i+1) ? ' class="number"' : ""}>${cell}</td>`).join("")}</tr>`;
  }).join("");
  document.querySelector("#document-count").textContent = `조회 ${filtered.length}건`;
  document.querySelector("#document-results").innerHTML = table(`${views[section]} 조회`,columns,
    rows || `<tr><td class="empty" colspan="${columns.length}">조건에 맞는 전표가 없습니다.</td></tr>`,numeric);
}

function documentWorklist() {
  return `<section class="panel worklist document-list" aria-labelledby="page-title">
    <div class="worklist-filters document-filter"><label for="document-query">검색어</label>
    <input id="document-query" type="search" placeholder="전표번호, 원본 요청번호 또는 공급사" value="${esc(documentQueries[section] ?? "")}"></div>
    <p id="document-count" class="result-count" role="status"></p><div id="document-results"></div>
  </section>`;
}

function relatedDocuments() {
  const rows = [
    ...rfqs.map(row => ["견적요청",link(url(selected,stages.rfq,row.name),row.name)]),
    ...orders.map(row => ["발주서",link(url(selected,stages.order,row.request_for_quotations[0],row.name),row.name)]),
  ];
  return `<section class="panel section" aria-labelledby="related-title"><div class="section-head"><h2 id="related-title">관련 전표</h2></div>
    ${rows.length ? table("관련 전표",["전표 종류","전표번호"],rows.map(([type,ref]) =>
      `<tr><th scope="row">${type}</th><td>${ref}</td></tr>`).join(""),[])
      : '<p class="muted">연결된 견적요청이나 발주서가 없습니다.</p>'}</section>`;
}

function supplierQuote(offer) {
  const rows = offer.items.map(line => `<tr><th scope="row">${esc(itemName(line.item_code))}</th>
    <td>${esc(line.material_request)} / ${line.material_request_item}</td>
    <td class="number">${qty(line.qty_milli)} ${esc(unitLabel(line.uom_code))}</td>
    <td class="number">${money(line.unit_minor,offer.currency)}</td><td>${esc(line.delivery_on)}</td></tr>`).join("");
  const history = [offer.amended_from && `수정 전 견적 ${link(url(selected,stages.quotes,rfqId,offer.amended_from),offer.amended_from)}`,
    offer.amended_to && `수정본 ${link(url(selected,stages.quotes,rfqId,offer.amended_to),offer.amended_to)}`].filter(Boolean);
  return `<section class="panel section" aria-label="공급사 견적 품목">
    <dl class="document-summary">
      <div><dt>상태</dt><dd>${pill(docState(offer))}</dd></div>
      <div><dt>공급사</dt><dd>${esc(supplierName(offer.supplier))}</dd></div>
      <div><dt>공급사 견적번호</dt><dd>${esc(offer.external_number)}</dd></div>
      <div><dt>유효일</dt><dd>${esc(offer.valid_till)}</dd></div>
      <div><dt>통화</dt><dd>${esc(offer.currency)}</dd></div>
    </dl>
    ${history.length ? `<p class="meta">${history.join(" · ")}</p>` : ""}
    ${table("공급사 견적 품목",["품목","원본 요청 / 행","제안 수량","단가","납품일"],rows,[2,3])}</section>`;
}

function supplierQuoteForm(original = null) {
  const offered = idx => original?.items.find(line => line.request_for_quotation === rfqId && line.request_for_quotation_item === idx);
  const rows = rfq.items.map(line => {
    const prior = offered(line.idx);
    return `<tr data-rfq-line="${line.idx}">
    <th scope="row">${esc(itemName(line.item_code))} · ${esc(unitLabel(line.uom_code))}</th>
    <td><input aria-label="품목 ${line.idx} 제안 수량" name="offered" type="number" min="${quantityStep(line.uom_code)}" step="${quantityStep(line.uom_code)}" value="${prior ? prior.qty_milli / 1000 : ""}"></td>
    <td><input aria-label="품목 ${line.idx} 단가" name="price" type="number" min="0" max="1000000000" step="1" value="${prior?.unit_minor ?? ""}"></td>
    <td><input aria-label="품목 ${line.idx} 세율" name="tax" type="number" min="0" max="100" step=".01" value="${prior ? prior.tax_bp / 100 : 10}"></td>
    <td><input aria-label="품목 ${line.idx} 납품일" name="delivery" type="date" value="${esc(prior?.delivery_on ?? line.schedule_date)}"></td></tr>`;
  }).join("");
  return `<section class="panel section"><form id="quote-form" class="stack">
    ${original ? `<p class="lede">${esc(original.name)}을(를) 취소하고 수정본(Amend)을 제출합니다. 첨부를 고르지 않으면 원래 첨부를 그대로 씁니다.</p>` : ""}
    <div class="fields"><label>공급사<select name="supplier" required ${original ? "disabled" : ""}><option value="">선택</option>
      ${rfq.suppliers.map(({supplier}) => `<option value="${esc(supplier)}" ${original?.supplier === supplier ? "selected" : ""}>${esc(supplierName(supplier))}</option>`).join("")}</select></label>
    <label>공급사 견적번호<input name="external_number" maxlength="200" value="${esc(original?.external_number ?? "")}" required></label>
    <label>유효일<input name="valid_till" type="date" value="${esc(original?.valid_till ?? localDate(7))}" required></label>
    <label>견적 첨부<input name="attachment" type="file" ${original ? "" : "required"}></label></div>
    ${table("공급사 견적 등록 품목",["원본 품목","제안 수량","단가 (최소 단위)","세율 (%)","납품일"],rows,[1,2,3])}
    <div class="actions"><button type="submit" class="primary">${original ? "수정본 제출" : "견적 저장"}</button>
    ${link(url(selected,stages.quotes,rfqId,original?.name ?? null),"닫기","action-link")}</div></form></section>`;
}

function documentHeader(title, actions = "") {
  return `<div class="page-head">
    <div><p class="breadcrumbs">${link(url(null,section),`${views[section]} 조회`)}
      ${section !== stages.request && selected ? ` / 원본 요청 ${link(url(selected),selected)}` : ""}
      ${rfqId && section !== stages.request && section !== stages.rfq
        ? ` / RFQ ${link(url(selected,stages.rfq,rfqId),rfqId)}` : ""}</p>
      <h1 id="page-title" tabindex="-1">${esc(title)}</h1></div>
    ${actions ? `<div class="actions">${actions}</div>` : ""}
  </div>`;
}

function transaction() {
  const canBuy = user.role === "buyer" && orderable(request);
  if (section === stages.request) {
    const next = canBuy ? link(url(selected,stages.rfq),rfqs.length ? "견적요청 열기" : "견적요청 등록","action-link primary") : "";
    return `${documentHeader(request.name, requestActions()+next)}
      <div class="panel section transaction-head"><dl class="document-summary">
        <div><dt>상태</dt><dd>${pill(request.workflow_state)}${request.docstatus === 1 ? " "+pill(request.status) : ""}</dd></div>
        <div><dt>요청 유형</dt><dd>${esc(request.material_request_type)}</dd></div>
        <div><dt>요청자</dt><dd>${esc(request.owner)} · ${esc(request.plant_code)}</dd></div>
        <div><dt>요청일</dt><dd>${esc(request.transaction_date)}</dd></div>
        <div><dt>필요일</dt><dd>${esc(request.schedule_date)}</dd></div>
      </dl></div><div class="stack">${requestPanel()}${relatedDocuments()}</div>`;
  }
  if (section === stages.rfq) {
    const mail = rfq && user.role === "buyer" ? `<section class="panel section" aria-labelledby="mail-title">
      <div class="section-head"><div><h2 id="mail-title" tabindex="-1">공급사 메일</h2>
      <p class="lede">로컬 발송 큐 · 모의 회신</p></div></div>
      <div class="stack">${rfq.suppliers.map(mailCard).join("")}</div></section>` : "";
    const quoteRows = quotes.map(offer => `<tr><th scope="row">${link(url(selected,stages.quotes,rfqId,offer.name),offer.name)}</th>
        <td>${esc(offer.external_number)}</td><td>${esc(supplierName(offer.supplier))}</td><td>${pill(docState(offer))}</td></tr>`).join("");
    const switches = rfqs.length > 1 ? `<div class="rfq-chooser"><label for="rfq-select">연결된 견적요청</label>
      <select id="rfq-select" name="rfq">${rfqs.map(row => `<option value="${esc(row.name)}"
        ${row.name === rfqId ? "selected" : ""}>${esc(row.name)}</option>`).join("")}</select></div>` : "";
    return `${documentHeader(rfqId ?? "견적요청 등록", rfq ? link(url(selected,stages.quotes,rfqId),"견적 비교","action-link primary") : "")}
      <div class="stack">${switches}${rfqPanel(canBuy)}${mail}
      ${quoteRows ? `<section class="panel section"><h2>등록된 공급사 견적</h2>
        ${table("등록된 공급사 견적",["견적번호","공급사 견적번호","공급사","상태"],quoteRows,[])}</section>` : ""}</div>`;
  }
  if (section === stages.quotes) {
    if (formMode === "quote" && canBuy && rfq) return documentHeader("공급사 견적 등록")+supplierQuoteForm();
    const offer = quotes.find(row => row.name === documentId);
    if (formMode === "amend" && offer && user.role === "buyer" && rfq && offer.docstatus === 1)
      return documentHeader("공급사 견적 수정본")+supplierQuoteForm(offer);
    if (documentId && !offer) return documentHeader("공급사 견적")+'<p class="panel empty">견적을 찾을 수 없습니다.</p>';
    if (offer) {
      const order = orders.filter(row => row.supplier_quotations.includes(offer.name));
      const buyer = user.role === "buyer" && offer.docstatus === 1;
      const actions = link(url(selected,stages.quotes,rfqId),"견적 비교","action-link")
        + (canBuy && offer.docstatus === 1 && offer.valid_till >= localDate() ? link(url(selected,stages.order,rfqId,offer.name),"이 견적으로 발주서 작성","action-link primary") : "")
        + (buyer && !order.some(row => row.docstatus === 1) ? link(url(selected,stages.quotes,rfqId,offer.name,"amend"),"취소 후 수정본","action-link")
          + '<button id="quote-cancel" type="button" class="danger" data-action="cancel-quote">견적 취소</button>' : "");
      return `${documentHeader(offer.name,actions)}${supplierQuote(offer)}
        ${order.length ? `<section class="panel section quote-related"><h2>연결 발주서</h2>
          ${order.map(row => link(url(selected,stages.order,row.request_for_quotations[0],row.name),row.name,"action-link")).join("")}</section>` : ""}`;
    }
    const actions = canBuy && rfq ? link(url(selected,stages.quotes,rfqId,null,"quote"),"공급사 견적 등록","action-link") : "";
    return documentHeader("공급사 견적 비교",actions)+comparisonPanel();
  }
  const order = orders.find(row => row.name === documentId);
  if (documentId && !order && !quotes.some(row => row.name === documentId)) {
    return documentHeader("구매발주서")+'<p class="panel empty">발주서 또는 출처 견적을 찾을 수 없습니다.</p>';
  }
  return documentHeader(order?.name ?? "발주서 작성",rfqId
    ? link(url(selected,stages.quotes,rfqId),"견적 비교","action-link") : "")+orderPanel(canBuy,order);
}

async function render() {
  if (!user) { signIn(); return; }
  account.innerHTML = `<div class="identity"><strong>${esc(roles[user.role])} · ${esc(user.login)}</strong><small>${esc(user.company_id)} / ${esc(user.plant_code)}</small></div>
    <button id="change-account" type="button" data-action="logout">계정 전환</button>`;
  let content;
  if (formMode === "new" && user.role === "requester") {
    content = documentHeader("구매요청 등록")+requestForm();
  } else if (selected) {
    try {
      [request, rfqs, orders] = await Promise.all([api(rp()),api(rp()+"/rfqs"),api(rp()+"/orders")]);
    } catch (error) {
      if (error.status !== 404) throw error;
      useRoute(readRoute(new URL(url(null,section),location.href).search));
      await render();
      notice.textContent = "이 계정에서 열 수 없는 전표입니다.";
      return;
    }
    const order = section === stages.order ? orders.find(row => row.name === documentId) : null;
    if (section !== stages.request) rfqId = order?.request_for_quotations[0] ?? (rfqs.some(row => row.name === rfqId) ? rfqId : rfqs[0]?.name ?? null);
    else rfqId = null;
    rfq = null;
    quotes = [];
    messages = [];
    if (rfqId) {
      [rfq,quotes,messages] = await Promise.all([
        api(fp()),api(fp()+"/quotes"),section === stages.rfq && user.role === "buyer" ? api(fp()+"/mail") : [],
      ]);
    }
    if (formMode === "edit") {
      if (request.can_edit && user.role === "requester") {
        content = documentHeader("구매요청 수정")+requestForm(request);
      } else formMode = null;
    }
    content ??= transaction();
  } else {
    formMode = null;
    documentId = null;
    rfqId = null;
    const action = section === stages.request && user.role === "requester"
      ? link(url(null,stages.request,null,null,"new"),"구매요청 등록","action-link primary") : "";
    if (section === stages.request) requests = await api("/requests");
    else documentRows = await api("/documents/"+section);
    content = documentHeader(`${views[section]} 조회`,action)+(section === stages.request ? worklist() : documentWorklist());
  }
  app.innerHTML = `<div class="erp-layout"><aside class="erp-menu"><p>구매관리</p>
    <nav aria-label="구매관리 메뉴">${Object.entries(views).map(([view,label]) => `<a href="${url(null,view)}" data-route
      ${section === view ? 'aria-current="page"' : ""}>${label} 조회</a>`).join("")}</nav></aside>
    <div class="erp-content">${content}</div></div>`;
  dirtyForms.clear();
  if (document.getElementById("request-results")) renderRequestRows();
  if (document.getElementById("document-results")) documentList();
  const chooser = document.getElementById("order-quote");
  if (chooser && documentId && quotes.some(row => row.name === documentId && row.docstatus === 1 && row.valid_till >= localDate())) {
    chooser.value = documentId;
    chooser.dispatchEvent(new Event("change",{bubbles:true}));
    dirtyForms.delete("order-form");
  }
  writeRoute();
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
    if (error.status === 401 && user) {
      user = null; formMode = null; edits.clear(); dirtyForms.clear(); signIn();
    }
    if (disable) control.disabled = false;
    showError(error);
  } finally {
    if (disable) control.disabled = false;
    busy = false;
    if (pendingHistory) {
      pendingHistory = false;
      syncFromHistory();
    }
  }
}
document.addEventListener("click", event => {
  const target = event.target.closest("[data-action], [data-route]");
  if (!target) return;
  if (target.hasAttribute("data-route") && (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey)) return;
  event.preventDefault();
  const action = target.dataset.action;
  if (busy) return;
  if (action === "filter-queue") {
    requestStatus = requestStatus === target.dataset.queue ? "active" : target.dataset.queue;
    document.getElementById("request-status").value = requestStatus;
    renderRequestRows();
    return;
  }
  if (action === "add-line") {
    const list = document.querySelector("#request-lines");
    list.insertAdjacentHTML("beforeend",lineField());
    dirtyForms.add("request-form");
    list.lastElementChild.querySelector("select").focus();
    return;
  }
  if (action === "remove-line") {
    const row = target.closest(".line-field"), other = row.previousElementSibling ?? row.nextElementSibling;
    if (other) {
      row.remove();
      dirtyForms.add("request-form");
      other.querySelector("select").focus();
    }
    return;
  }
  run(target,async () => {
    if (target.hasAttribute("data-route")) return navigate(target.href);
    if (action === "logout") {
      if (!confirmDiscard()) return;
      await api("/auth/logout",{}); user = null; formMode = null; edits.clear(); dirtyForms.clear(); requestQuery = ""; requestStatus = "active";
      for (const view of Object.keys(documentQueries)) delete documentQueries[view];
      signIn(); return {focus:"login-title"};
    }
    if (action === "open-withdrawal") {
      if (!confirmDiscard("", false)) return;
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
      useRoute(readRoute(new URL(url(null),location.href).search));
      writeRoute(true); await render();
      return {focus:"page-title",notice:"구매요청을 삭제했습니다."};
    }
    if (action === "workflow") {
      if (!confirmDiscard("", false)) return;
      const step = target.dataset.workflow;
      if (["Reject","Cancel"].includes(step) && !window.confirm(`${actionLabels[step]} 처리할까요?`)) return;
      const changed = await api(rp()+"/workflow",{action:step});
      await render(); return {focus:"page-title",notice:statusLabels[changed.workflow_state]};
    }
    if (action === "stop" || action === "reopen") {
      const changed = await api(rp()+"/status",{status:action === "stop" ? "Stopped" : "Submitted"});
      await render(); return {focus:"page-title",notice:statusLabels[changed.status]};
    }
    if (action === "cancel-quote" || action === "cancel-order") {
      const quote = action === "cancel-quote";
      if (!window.confirm(quote ? "이 공급사 견적을 취소할까요?" : "이 발주서를 취소할까요? 구매요청 잔량이 되돌아갑니다.")) return;
      await api(`/${quote ? "quotes" : "orders"}/${enc(documentId)}/cancel`,{});
      await render(); return {focus:"page-title",notice:quote ? "공급사 견적을 취소했습니다." : "발주서를 취소했습니다."};
    }
    if (!confirmDiscard("", false)) return;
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
    const focus = {draft:`save-${vendor}`,send:`process-${vendor}`,fail:`process-${vendor}`,process:`reply-${vendor}`,reply:"mail-title"};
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
    if (!confirmDiscard(form.id, false)) return;
    if (form.id === "request-form") {
      const values = data.getAll("quantity");
      const editing = formMode === "edit";
      const payload = {
        transaction_date:data.get("transaction_date"),schedule_date:data.get("schedule_date"),reason:data.get("reason"),
        items:data.getAll("item_code").map((item,index) => ({item_code:item,qty_milli:milli(values[index])})),
      };
      if (editing) payload.version = request.version;
      const saved = await api(editing ? rp() : "/requests",payload,editing ? "PATCH" : "POST");
      useRoute(readRoute(new URL(url(saved.name),location.href).search));
      writeRoute(true); await render();
      return {focus:"request-title",notice:editing ? "변경사항을 저장했습니다." : "구매요청 등록 완료"};
    }
    if (form.id === "rfq-form") {
      if (!data.getAll("supplier").length) throw new Error("공급사를 선택해 주세요.");
      const added = await api(rp()+"/rfqs",{suppliers:data.getAll("supplier").map(index => ({
        supplier:suppliers[index].supplier,contact:suppliers[index].contact,
      }))});
      rfqId = added.name; section = stages.rfq; writeRoute(true); await render();
      return {focus:"page-title",notice:"RFQ가 생성되었습니다."};
    }
    if (form.id === "quote-form") {
      const file = data.get("attachment"), amending = formMode === "amend";
      if ((!amending || file?.size) && (!file?.size || file.size > 600000 || file.name.length > 200)) {
        throw new Error("600,000바이트 이하의 견적 첨부를 선택해 주세요.");
      }
      const lines = [...form.querySelectorAll("[data-rfq-line]")].flatMap(row => {
        const field = name => row.querySelector(`[name="${name}"]`).value;
        if (!field("offered")) return [];
        if (!field("price") || !field("tax") || !field("delivery")) {
          throw new Error("수량을 입력한 품목의 단가, 세율, 납품일을 입력해 주세요.");
        }
        return [{request_for_quotation_item:Number(row.dataset.rfqLine),qty_milli:milli(field("offered")),
          unit_minor:Number(field("price")),tax_bp:Math.round(Number(field("tax"))*100),delivery_on:field("delivery")}];
      });
      if (!lines.length) throw new Error("한 품목 이상에 제안 수량을 입력해 주세요.");
      const payload = {external_number:data.get("external_number"),valid_till:data.get("valid_till"),items:lines};
      if (file?.size) {
        const bytes = new Uint8Array(await file.arrayBuffer());
        const chunks = [];
        for (let start = 0; start < bytes.length; start += 16384) {
          chunks.push(String.fromCharCode(...bytes.subarray(start,start+16384)));
        }
        payload.attachment = {filename:file.name,mime_type:file.type || "application/octet-stream",content_base64:btoa(chunks.join(""))};
      }
      const saved = amending ? await api(`/quotes/${enc(documentId)}/amend`,payload)
        : await api(fp()+"/quotes",{...payload,supplier:data.get("supplier")});
      documentId = saved.name;
      formMode = null;
      writeRoute(true);
      await render();
      return {focus:"page-title",notice:amending ? "수정본을 제출했습니다." : "공급사 견적을 등록했습니다."};
    }
    if (form.matches(".mail-form")) {
      const message = messages.find(row => row.vendor === form.dataset.vendor);
      await api(mp(message.vendor,"draft"),{revision:message.revision,subject:data.get("subject"),body:data.get("body")});
      edits.delete(form.dataset.key); await render(); return {notice:"메일 초안이 저장되었습니다."};
    }
    if (form.id === "order-form") {
      const lines = [...form.querySelectorAll("[data-quote-idx]")].filter(input => !input.disabled && Number(input.value) > 0);
      if (!lines.length) throw new Error("한 품목 이상의 발주 수량을 입력해 주세요.");
      const saved = await api("/orders",{supplier_quotation:data.get("quote"),items:lines.map(input => ({
        supplier_quotation_item:Number(input.dataset.quoteIdx),qty_milli:milli(input.value),
      }))});
      documentId = saved.name;
      writeRoute(true);
      await render();
      return {notice:"발주를 확정했습니다. 원본 요청번호에서 잔량을 확인할 수 있습니다.",focus:"page-title"};
    }
  });
});
function syncFromHistory() {
  if (busy) {
    pendingHistory = true;
    return;
  }
  if (!confirmDiscard()) {
    writeRoute(true);
    return;
  }
  edits.clear();
  useRoute(readRoute());
  if (user) run(null, async () => { await render(); return {focus:"page-title"}; });
}
window.addEventListener("popstate", syncFromHistory);
window.addEventListener("beforeunload", event => {
  if (!hasUnsaved()) return;
  event.preventDefault();
  event.returnValue = "";
});
app.addEventListener("input", event => {
  if (event.target.id === "request-query") {
    requestQuery = event.target.value;
    renderRequestRows();
  }
  if (event.target.id === "document-query") {
    documentQueries[section] = event.target.value;
    documentList();
  }
  const form = event.target.closest("form");
  markDirty(form);
  if (form?.matches(".mail-form")) {
    const data = new FormData(form);
    const message = messages.find(row => row.vendor === form.dataset.vendor);
    const subject = data.get("subject"), body = data.get("body");
    if (message && subject === message.subject && body === message.body) edits.delete(form.dataset.key);
    else edits.set(form.dataset.key,{subject,body});
  }
});
app.addEventListener("change", event => {
  if (event.target.id === "request-status") {
    requestStatus = event.target.value;
    renderRequestRows();
  }
  if (event.target.id === "rfq-select") {
    if (busy || !confirmDiscard()) {
      event.target.value = rfqId;
      return;
    }
    run(event.target, async () => {
      edits.clear();
      rfqId = event.target.value;
      documentId = null;
      writeRoute(true);
      await render();
      return {focus:"rfq-select"};
    });
  }
  markDirty(event.target.closest("form"));
  if (event.target.name === "item_code") {
    const item = items.find(row => row.code === event.target.value);
    const row = event.target.closest(".line-field"), input = row.querySelector('input[name="quantity"]');
    input.disabled = !item;
    input.min = input.step = quantityStep(item?.uom_code);
    row.querySelector(".quantity-label").textContent = item ? "요청 수량 (" + unitLabel(item.uom_code) + ")" : "요청 수량";
  }
  if (event.target.id === "order-quote") {
    const quote = quotes.find(row => row.name === event.target.value);
    document.querySelector("#order-lines").innerHTML = (quote?.items ?? []).map(line => {
      const own = line.material_request === request.name;
      const remaining = own ? request.items.find(item => item.idx === line.material_request_item)?.remaining_milli ?? 0
        : line.qty_milli - line.ordered_milli;
      const step = quantityStep(line.uom_code), stepMilli = step * 1000;
      const available = Math.max(0, Math.min(remaining, line.qty_milli - line.ordered_milli));
      const max = Math.floor(available / stepMilli) * stepMilli;
      return `<label>${esc(itemName(line.item_code))} 발주 수량 · ${own ? "요청 잔량" : esc(line.material_request)+" 견적 잔량"} ${qty(remaining)} ${esc(unitLabel(line.uom_code))}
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
