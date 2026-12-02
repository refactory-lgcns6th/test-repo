const view = document.getElementById('view');
const notice = document.getElementById('notice');
const chatLauncher = document.getElementById('chat-launcher');
const chatCaption = document.getElementById('chat-launcher-caption');
const chatDialog = document.getElementById('chat-dialog');
const chatFrame = document.getElementById('chat-frame');
const chatDock = document.getElementById('chat-dock');
const chatClose = document.getElementById('chat-close');
const chatTabs = chatDialog.querySelector('.chat-tabs');
const chatPanel = document.getElementById('venfit-chat-panel');
const workPanel = document.getElementById('venfit-work-panel');
const chatLog = document.getElementById('venfit-chat-log');
const chatForm = document.getElementById('venfit-chat-form');
const chatMessage = document.getElementById('venfit-message');
const legalComposerTools = document.getElementById('legal-composer-tools');
const legalModeToggle = document.getElementById('legal-mode-toggle');
const legalChatProgress = document.getElementById('legal-chat-progress');
const historyToggle = document.getElementById('chat-history-toggle');
const historyPanel = document.getElementById('chat-history-panel');
const historyList = document.getElementById('chat-history-list');
const historyEmpty = document.getElementById('chat-history-empty');
const newConversation = document.getElementById('chat-new-conversation');
const historyDialog = document.getElementById('chat-history-dialog');
const historyForm = document.getElementById('chat-history-form');
const historyName = historyForm.elements.title;
const historyDescription = document.getElementById('chat-history-action-description');
const historyCancel = document.getElementById('chat-history-cancel');
const historySubmit = document.getElementById('chat-history-submit');
const roleArea = document.getElementById('role-area');
const accountActions = document.getElementById('account-actions');
const accountMenu = document.getElementById('account-menu');
const accountToggle = accountMenu.querySelector('summary');
const switchAccounts = document.getElementById('switch-accounts');
const logoutButton = document.getElementById('logout');
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
const narrowChat = matchMedia('(max-width: 560px)');
const historyDate = new Intl.DateTimeFormat('ko-KR', { month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric' });
const labels = {
  home: '대시보드', production: '생산·공정', inventory: '자재·재고', 'my-requests': '구매요청 현황',
  procurement: '구매·조달', vendors: '거래처', receipt: '납품 현황', mail: '테스트 수신함',
};
const roleMenus = {
  operator: new Set(['home', 'production', 'inventory', 'my-requests', 'receipt']),
  buyer: new Set(['home', 'procurement', 'vendors', 'receipt', 'mail']),
};
const statuses = {
  submitted: ['접수', 'wait'], reviewed: ['검토 완료', 'neutral'],
  quoted: ['견적요청 발송', 'progress'], ordered: ['발주 완료', ''],
};
const number = new Intl.NumberFormat('ko-KR');
const numericColumns = new Set(['구매 수량', '요청 수량', '필요 수량', '현재고', '부족', '부족 수량', '수신처', '수량', '발주 금액', '입고 예정 수량', '입고 수량', '매입 금액']);
let chatOpener;
let chatEntrance;
let chatResumeFocus;
let chatIsDocked = false;
let focusAfterChatNavigation = false;
let chatMode = 'chat';
let legalModeEnabled = false;
let chatOpeningMessage;
let historyStores;
let historyPanelInitialized = false;
const activeConversations = { chat: null, work: null };
let state;
let noticeTimer;
let renderVersion = 0;
let renderedData;
let liveRefresh = false;
let currentUser;

function text(value) { return escapeHtml(value ?? ''); }
function isBuyer() { return currentUser?.role === 'buyer'; }
function isIntakeOnly() { return Boolean(currentUser?.department); }
function requestPage() { return isBuyer() ? 'procurement' : 'my-requests'; }
function link(route, label) { return `<a href="#${text(route)}">${text(label)}</a>`; }
function icon(name) { return `<svg class="icon" aria-hidden="true"><use href="#i-${name}"/></svg>`; }
function action(route, label, style = 'primary', glyph = '') {
  return `<a class="button ${style}" href="${text(route)}">${glyph ? icon(glyph) : ''}${text(label)}</a>`;
}
function badge(label, style = '') { return `<span class="badge ${style}">${text(label)}</span>`; }
function status(item) { if (!isBuyer() && item.workflow_stage) return badge(item.workflow_stage, statuses[item.status]?.[1]); return item.transfer && item.status !== 'ordered' ? badge('ERP 전달 완료') : badge(...statuses[item.status]); }
function header(title, description, control = '') {
  return `<header class="page-head"><div><h1>${text(title)}</h1><p>${text(description)}</p></div>${control}</header>`;
}
function panel(title, content, more = '', stack = false) {
  return `<section class="panel${stack ? ' stack' : ''}"><div class="panel-head"><h2>${title}</h2>${more}</div>${content}</section>`;
}
function table(headers, rows, empty = '표시할 내역이 없습니다.') {
  if (!rows.length) return `<p class="empty">${text(empty)}</p>`;
  const cells = headers.map(label => numericColumns.has(label) ? ' class="num"' : '');
  return `<div class="table-wrap"><table><thead><tr>${headers.map((label, i) => `<th scope="col"${cells[i]}>${text(label)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row => `<tr>${row.map((cell, i) => `<td${cells[i]}>${cell}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
function details(entries) {
  return `<dl class="details">${entries.map(([key, value]) => `<div><dt>${text(key)}</dt><dd>${text(value)}</dd></div>`).join('')}</dl>`;
}
function requestLink(id) { return link(`${requestPage()}/${id}`, id); }
function vendorName(id) { return state?.candidates?.find(item => item.id === id)?.name || id; }
function currency(value) { return `${number.format(value)}원`; }
function requestFields({ quantity, date, reason }) {
  return `<label>구매 수량 <input name="quantity" type="number" min="1" max="100000" value="${quantity}" required></label>
    <label>요청 납기 <input name="date" type="date" value="${text(date)}" required></label>
    <label>요청 사유 <textarea name="reason" maxlength="300" required>${text(reason)}</textarea></label>`;
}
function submitButton(label) { return `<button class="button primary" type="submit">${icon('check')}${label}</button>`; }
function removeButton(path, label) { return `<button class="button danger" type="button" data-remove="${path}">${icon('remove')}${label}</button>`; }

function requestTable(items, empty) {
  const source = item => [item.department, item.requester].filter(Boolean).join(' · ') || '미기록';
  return table(['요청번호', ...(isBuyer() ? ['요청 부서·담당자'] : []), '품목', '요청 수량', '희망 일정', '상태', '조회'], items.map(item => [
    requestLink(item.id), ...(isBuyer() ? [text(source(item))] : []), text(item.name), `${number.format(item.quantity)}개`,
    item.urgent ? badge('긴급', 'wait') : `<time datetime="${text(item.date)}">${text(item.date)}</time>`, status(item), detailLink(`${requestPage()}/${item.id}`, item.id),
  ]), empty);
}

function dashboard() {
  return renderDashboard(state, state.dashboardReceiving, isBuyer(), currentUser.department);
}

function workOrderTable(jobs) {
  return table(['작업지시', '라인', '작업', '투입 자재', '상태', '조회'], jobs.map(job => [
    link(`production/${job.id}`, job.id), text(job.line), text(job.process), text(job.name), badge(job.status, job.stock < job.need ? 'wait' : ''), detailLink(`production/${job.id}`, job.id),
  ]));
}

function production(id, mode, job) {
  if (!id || id === 'shortages') {
    const shortages = id === 'shortages';
    const jobs = shortages ? state.jobs.filter(item => item.stock < item.need) : state.jobs;
    const back = shortages ? action('#production', '전체 작업지시', 'secondary') : '';
    return header('작업지시', '라인별 작업지시와 작업에 필요한 자재를 확인하세요.', back) +
      listPanel(shortages ? '자재 부족 작업' : '작업지시 목록', workOrderTable(jobs), '작업지시 · 라인 · 품목 검색');
  }
  const shortage = Math.max(0, job.need - job.stock);
  const today = new Date();
  today.setDate(today.getDate() + 7);
  const due = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  const requestForm = `<form class="form" id="new-request" data-job="${job.id}">
      ${requestFields({ quantity: shortage || job.need, date: due, reason: shortage ? `작업지시 ${job.id}의 ${job.name} 재고 ${shortage}개 부족` : '' })}
      <div class="form-actions">${submitButton('구매요청 제출')}</div></form>`;
  return documentHead(`${job.id} 작업지시`, job, job.status, action('#production', '작업지시 목록', 'secondary')) +
    `<div class="grid"><div>${panel('작업 자재', `<div class="panel-body">${details([
      ['공정·라인', job.line], ['작업', job.process], ['품목', `${job.name} (${job.code})`], ['규격', job.spec], ['필요 수량', `${job.need}개`],
      ['현재고', `${job.stock}개`], ['부족 수량', `${shortage}개`], ['창고', job.warehouse],
    ])}<div class="manage">${link(`inventory/${job.code}`, '품목 재고 상세')}</div></div>`)}${panel('이 작업의 구매요청', requestTable(job.requests), '', true)}</div>
    ${job.archived ? '' : panel('구매요청 작성', `<div class="panel-body">${requestForm}</div>`)}</div>` +
    (isIntakeOnly() ? '' : panel('작업지시 입고 이력', receiptTable(job.receipts), '', true));
}

function listPanel(title, content, hint) {
  const key = `${currentUser.role}/${location.hash.slice(1)}`;
  const search = sessionStorage.getItem(`erp-filter/${key}`) || '';
  const input = `<input class="list-search" type="search" data-list-filter="${text(key)}" aria-label="${text(hint)}" placeholder="${text(hint)}" value="${text(search)}">`;
  return panel(title, `${content}<p class="empty" data-no-matches hidden>검색 결과가 없습니다.</p>`, input);
}

function filterRows(input) {
  const section = input.closest('.panel');
  const rows = section.querySelectorAll('tbody tr');
  const search = input.value.trim().toLocaleLowerCase();
  let matches = 0;
  for (const row of rows) {
    row.hidden = !row.textContent.toLocaleLowerCase().includes(search);
    if (!row.hidden) matches++;
  }
  section.querySelector('[data-no-matches]').hidden = !rows.length || matches > 0;
}

function inventory(id, mode, material) {
  if (id) return materialPage(material);
  const rows = state.inventory.map(item => [
    link(`inventory/${item.code}`, item.code), `${text(item.name)}<span class="cell-note">${text(item.spec)}</span>`,
    text(item.warehouse), qty(item.stock, item.unit), detailLink(`inventory/${item.code}`, item.code),
  ]);
  return header('자재·재고', '창고별 가용재고와 입고 이력을 조회합니다.') +
    listPanel('품목 목록', table(['품목코드', '품목명·규격', '창고', '현재고', '조회'], rows), '품목명 · 품목코드 · 창고 검색');
}

function myRequests(id, mode, item) {
  if (id?.startsWith('PR-')) return requestDetail(item, mode);
  const open = id === 'open';
  const requests = open ? state.requests.filter(request => request.status !== 'ordered' && !request.transfer) : state.requests;
  const control = open ? action('#my-requests', '전체 구매요청', 'secondary') : action('#production', '작업지시에서 구매요청 등록', 'primary', 'add');
  return header('구매요청 현황', '공정에서 제출한 자재 요청의 진행 상태를 확인하세요.', control) +
    listPanel(open ? '진행 중 구매요청' : '내 구매요청', requestTable(requests), '요청번호 · 품목 · 상태 검색');
}

function procurement(tab, mode, item) {
  if (tab?.startsWith('PR-')) {
    return mode === 'manual' && !item.order && ['reviewed', 'quoted'].includes(item.status)
      ? manualProcurement(item) : requestDetail(item, mode);
  }
  if (tab?.startsWith('RFQ-')) return rfqPage(item, mode);
  if (tab?.startsWith('QT-')) return quoteTransferPage(item);
  if (tab?.startsWith('PO-')) return orderPage(item, 'procurement');
  const tabs = [['', '구매·수리 요청'], ['rfqs', '견적요청'], ['transfers', 'ERP 견적 전달'], ['orders', '발주']];
  const filter = { review: ['submitted', '검토 대기 구매요청'], sourcing: ['quoted', '견적 진행 구매요청'] }[tab];
  const requests = filter ? state.requests.filter(document => document.status === filter[0] && !document.transfer) : state.requests;
  const activeTab = filter ? '' : tab || '';
  const section = tab === 'rfqs'
    ? table(['견적요청 번호', '구매요청', '수신처', '상태', '조회'], state.rfqs.map(rfq => [
      link(`procurement/${rfq.id}`, rfq.id), requestLink(rfq.request), `${state.mail.filter(mail => mail.rfq === rfq.id).length}곳`,
      badge('발송 완료'), detailLink(`procurement/${rfq.id}`, rfq.id)]))
    : tab === 'transfers' ? table(['전달번호', '구매요청', '품목·규격', '조회'], state.requests.filter(item => item.transfer).map(item => [
      link(`procurement/${item.transfer}`, item.transfer), requestLink(item.id), text(`${item.name} ${item.spec}`), detailLink(`procurement/${item.transfer}`, item.transfer),
    ]))
    : tab === 'orders' ? orderTable(state.orders, 'procurement') : requestTable(requests);
  return header('구매·조달', '구매요청을 검토하고 견적요청과 발주 결과를 확인하세요.') +
    `<div class="tabs" aria-label="구매 문서">${tabs.map(([key, label]) => `<a href="#procurement${key ? `/${key}` : ''}" ${key === activeTab ? 'aria-current="page"' : ''}>${label}</a>`).join('')}</div>` +
    listPanel(filter?.[1] || tabs.find(([key]) => key === tab)?.[1] || '구매요청함', section, '문서번호 · 목록 내용 검색');
}

function requestDetail(item, mode) {
  const id = item.id;
  const route = requestPage();
  const back = action(`#${route}`, '구매요청 목록', 'secondary');
  const rfq = item.rfq;
  const order = item.order;
  const approvalLabels = { register_suppliers: '신규 거래처 등록', send_rfq: '견적요청 발송', record_quote: '견적 저장',
    demo_receive_replies: '더미 회신 수신', demo_record_quotes: '데모 견적 일괄 입력', create_order: '발주 생성', send_negotiation: '협상 메일 발송', demo_receive_revision: '수정 견적 회신', transfer_quotes: 'ERP 견적 전달' };
  const history = isBuyer() ? panel('구매 처리 이력', table(['작업', '처리 방식', '담당자', '처리 시각'], item.approvals.map(entry => [
    text(approvalLabels[entry.action] || entry.action), text(entry.source === 'manual' ? '수동' : '벤핏'),
    text(recorded(entry.actor)), text(recorded(entry.created)),
  ]), '기록된 구매 처리 이력이 없습니다.'), '', true) : '';
  const editable = !rfq && ['submitted', 'reviewed'].includes(item.status);
  if (mode === 'edit' && editable) {
    return header(`${item.id} 구매요청 수정`, '수정한 요청은 구매 담당자가 다시 검토합니다.', action(`#${route}/${id}`, '수정 취소', 'secondary')) +
      panel('구매요청 수정', `<div class="panel-body"><form class="form" id="edit-request" data-id="${id}">${requestFields(item)}<div class="form-actions">${submitButton('변경사항 저장')}</div></form></div>`);
  }
  const manage = editable
    ? `<div class="manage">${action(`#${route}/${id}/edit`, '구매요청 수정', 'secondary', 'edit')}${removeButton(`requests/${id}`, '구매요청 삭제')}</div>`
    : '<p class="muted">견적요청 발송 이후에는 구매 이력을 보존하기 위해 수정하거나 삭제할 수 없습니다.</p>';
  const summary = panel('요청 상세', `<div class="panel-body">${details([
      ['작업지시', item.job], ['요청 유형', item.kind === 'repair' ? '수리 가능 여부 문의' : '구매'],
      ['요청 부서', recorded(item.department)], ['요청자', recorded(item.requester)],
      ['품목코드', item.code], ['품목·규격', `${item.name} / ${item.spec}`], ['희망 일정', item.urgent ? '긴급 요청' : item.date],
      ['작업 필요 수량', `${item.need}개`], ['현재고', `${item.stock}개`], ['재고 부족', `${Math.max(0, item.need - item.stock)}개`],
      ['구매요청 수량', `${item.quantity}개`], ['요청 사유', item.reason],
      ['벤핏 진행 상태', item.workflow_stage], ['접수 시각', recorded(item.created)], ['검토 담당자', recorded(item.reviewer)], ['검토 시각', recorded(item.reviewed_at)],
    ])}${manage}</div>`, status(item));
  const heading = documentHead(`${item.id} ${item.kind === 'repair' ? '수리요청' : '구매요청'}`, item, item.transfer && !order ? 'ERP 전달 완료' : statuses[item.status][0], back);
  if (!isBuyer()) return heading + `<div class="grid">${summary}<div>${linkedDocuments([
    ['작업지시', `production/${item.job}`, item.job], ...(isIntakeOnly() ? [] : [['입고 예정 발주', order && `receipt/${order}`, order || '발주 대기']])])}
    ${item.delivery ? deliverySummary(item.delivery, item.quantity, item.unit) : ''}</div></div>`;
  const guide = order
    ? '<p class="muted">발주가 완료됐습니다. 아래 연결 문서에서 발주 내역을 확인하세요.</p>'
    : `<div class="action-group"><button class="button primary" type="button" data-chat-request="${text(item.id)}">${icon('chat')}${item.transfer ? '벤핏에서 전달 확인' : '벤핏에서 처리'}</button>
        ${item.status === 'submitted' ? `<button class="button secondary" type="button" data-review="${item.id}">${icon('check')}검토 완료</button>`
          : action(`#procurement/${id}/manual`, 'ERP에서 수동 처리', 'secondary', 'edit')}</div>`;
  return heading + `<div class="grid">${summary}
    <div>${panel('구매 담당자 작업', `<div class="panel-body">${guide}</div>`)}
    ${linkedDocuments([['견적요청', rfq && `procurement/${rfq}`, rfq || '발송 대기'], ['견적 전달', item.transfer && `procurement/${item.transfer}`, item.transfer || '전달 대기'],
      ['발주서', order && `procurement/${order}`, order || '생성 대기']])}
    ${item.delivery ? deliverySummary(item.delivery, item.quantity, item.unit) : ''}${history}</div></div>`;
}

function vendors(id, mode, vendor) {
  if (id === 'new' || (vendor && mode === 'edit')) {
    const title = vendor ? '거래처 수정' : '거래처 등록';
    const back = vendor ? `#vendors/${id}` : '#vendors';
    return header(title, '거래처명과 견적요청 수신 이메일을 입력하세요.', action(back, '취소', 'secondary')) +
      panel(title, `<div class="panel-body"><form class="form" id="supplier-form" data-id="${vendor?.id || ''}">
        <label>거래처명 <input name="name" maxlength="80" value="${text(vendor?.name)}" required></label>
        <label>이메일 <input name="email" type="email" maxlength="254" value="${text(vendor?.email)}" required></label>
        <div class="form-actions">${submitButton(vendor ? '변경사항 저장' : '거래처 등록')}</div></form></div>`);
  }
  if (vendor) return supplierPage(vendor);
  const registered = state.candidates;
  return header('거래처', '등록된 거래처의 담당자, 공급 품목과 납품 실적을 조회합니다.', action('#vendors/new', '새 거래처 등록', 'primary', 'add')) +
    listPanel('등록 거래처', table(['코드', '업체명', '견적 수신 이메일', '조회'], registered.map(v => [
      link(`vendors/${v.id}`, v.id), link(`vendors/${v.id}`, v.name), text(v.email), detailLink(`vendors/${v.id}`, v.name),
    ])), '업체명 · 코드 · 이메일 검색');
}

function receipt(id, mode, data) {
  if (id?.startsWith('PO-')) return orderPage(data, 'receipt');
  if (id?.startsWith('GR-')) return inspectionPage(data);
  return receivingPage(data, id);
}

function mail(id, supplier, item) {
  if (supplier) return mailPage(item);
  const records = state.mail.filter(row => !id || row.rfq === id);
  const request = id && records[0]?.request;
  const open = request && !state.orders.some(order => order.request === request) && !state.requests.find(item => item.id === request)?.transfer;
  const controls = id ? `<div class="action-group">${action('#mail', '전체 기록', 'secondary')}
    ${open ? action(`#procurement/${request}/manual`, 'ERP에서 견적 입력', 'secondary') : ''}
    ${open && records.some(row => !row.received) ? demoPurchaseForm('demo_receive_replies', request, '더미 회신 받기') : ''}</div>` : '';
  return header('테스트 수신함', '협력업체별 견적요청 발송과 데모 회신을 확인합니다.', controls) +
    listPanel(id ? `${text(id)} 발송·회신` : '견적요청 발송·회신', table(['견적요청 번호', '구매요청', '거래처', '협력업체 이메일', '회신', '조회'], records.map(row => [
      link(`mail/${row.rfq}`, row.rfq), requestLink(row.request), row.prospect ? text(row.name) : link(`vendors/${row.supplier}`, vendorName(row.supplier)),
      text(row.email), row.received ? badge('회신 도착') : badge('회신 없음', 'wait'),
      link(`mail/${row.rfq}/${row.supplier}`, '발송·회신 보기')])), '문서번호 · 업체 · 이메일 검색');
}

const pages = { home: dashboard, production, inventory, 'my-requests': myRequests, procurement, vendors, receipt, mail };

async function pageData(page, id, mode) {
  const key = encodeURIComponent(id || '');
  if (page === 'home') {
    if (isIntakeOnly()) return { ...await erpApi('erp'), dashboardReceiving: { receipts: [] } };
    const [workspace, receiving] = await Promise.all([erpApi('erp'), erpApi('receiving')]);
    return { ...workspace, dashboardReceiving: receiving };
  }
  if (page === 'receipt') {
    if (id?.startsWith('GR-')) return erpApi(`receipts/${key}`);
    return erpApi(id?.startsWith('PO-') ? `receiving/${key}` : 'receiving');
  }
  if (id) {
    if (page === 'production' && id !== 'shortages') return erpApi(`work-orders/${key}`);
    if (page === 'inventory') return erpApi(`materials/${key}`);
    if (page === 'vendors') return id === 'new' ? {} : erpApi(`suppliers/${key}`);
    if (page === 'mail' && mode) return erpApi(`rfqs/${key}/mail/${encodeURIComponent(mode)}`);
    if (['my-requests', 'procurement'].includes(page) && id.startsWith('PR-')) {
      const item = await erpApi(`requests/${key}`);
      if (page === 'procurement' && mode === 'manual' && !item.order) {
        if (item.status === 'reviewed') {
          const sourcing = await erpApi(`requests/${key}/sourcing`);
          item.manualFallback = sourcing.existing_count === 0;
          item.suppliers = item.manualFallback ? (await erpApi('erp')).candidates : sourcing.existing_suppliers;
        } else if (item.rfq) item.manualRfq = await loadRfq(item.rfq);
      }
      return item;
    }
    if (page === 'procurement' && id.startsWith('PO-')) return erpApi(`orders/${key}`);
    if (page === 'procurement' && id.startsWith('RFQ-')) return loadRfq(id);
    if (page === 'procurement' && id.startsWith('QT-')) return erpApi(`quote-transfers/${key}`);
  }
  return erpApi('erp');
}

async function loadRfq(id) {
  const rfq = await erpApi(`rfqs/${encodeURIComponent(id)}`);
  rfq.quotes = await erpApi(`requests/${rfq.request}/quotes`);
  return rfq;
}

function editingPage() {
  return view.querySelector('form[data-dirty], form[data-sending]') || view.contains(document.activeElement) &&
    document.activeElement.matches('input, textarea, select');
}

async function render(quiet = false) {
  if (!currentUser) return;
  const [entry, detail, mode] = location.hash.slice(1).split('/');
  const allowed = new Set(roleMenus[currentUser.role]);
  if (isIntakeOnly()) allowed.delete('receipt');
  const requestRoute = (entry === 'my-requests' || entry === 'procurement') && detail?.startsWith('PR-');
  const fieldOrderRoute = !isBuyer() && !isIntakeOnly() && entry === 'procurement' && detail?.startsWith('PO-');
  const page = fieldOrderRoute ? 'receipt' : requestRoute ? requestPage() : allowed.has(entry) ? entry : 'home';
  if (quiet && (liveRefresh || view.getAttribute('aria-busy') === 'true' || editingPage())) return;
  const version = ++renderVersion;
  if (quiet) liveRefresh = true;
  if (entry && page !== entry) {
    const hash = fieldOrderRoute || requestRoute ? `#${page}/${detail}${requestRoute && mode === 'edit' ? '/edit' : ''}` : '#home';
    history.replaceState(null, '', hash);
  }
  roleArea.textContent = isBuyer() ? '구매 운영' : currentUser.department || '공정 운영';
  const receivingLabel = isBuyer() ? '납품 현황' : '현장 입고·검수';
  document.getElementById('receipt-menu').textContent = receivingLabel;
  document.getElementById('crumb').textContent = page === 'receipt' ? receivingLabel : labels[page];
  document.querySelectorAll('[data-page]').forEach(item => {
    item.hidden = !allowed.has(item.dataset.page);
    if (item.dataset.page === page) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  if (!quiet) view.setAttribute('aria-busy', 'true');
  try {
    const id = page === entry || requestRoute || fieldOrderRoute ? detail : undefined;
    const data = await pageData(page, id, mode);
    if (version !== renderVersion) return;
    const signature = JSON.stringify(data);
    if (quiet && (signature === renderedData || editingPage())) return;
    if (data.candidates) state = data;
    const record = data.candidates || (page === 'vendors' && id === 'new') ? undefined : data;
    view.innerHTML = pages[page](id, mode, record);
    renderedData = signature;
    view.querySelectorAll('[data-list-filter]').forEach(filterRows);
    document.title = `${view.querySelector('h1').textContent} | 벤핏 연동 ERP`;
  } catch (error) {
    if (!quiet && version === renderVersion) {
      renderedData = null;
      view.innerHTML = header('화면을 열 수 없습니다', error.message, action(`#${page}`, '업무 목록', 'secondary')) +
        '<button class="button secondary" type="button" data-retry>다시 불러오기</button>';
    }
  } finally {
    if (quiet) liveRefresh = false;
    else if (version === renderVersion) {
      view.setAttribute('aria-busy', 'false');
      if (focusAfterChatNavigation) {
        focusAfterChatNavigation = false;
        const heading = view.querySelector('h1');
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
      }
    }
  }
}

function notify(message, error = false) {
  clearTimeout(noticeTimer);
  notice.classList.toggle('error', error);
  notice.textContent = message;
  notice.hidden = false;
  noticeTimer = setTimeout(() => { notice.hidden = true; }, error ? 7000 : 4500);
}

function setHistoryVisible(visible) {
  historyPanel.hidden = !visible;
  historyToggle.setAttribute('aria-expanded', String(visible));
  if (visible) renderChatHistory();
}

function setActiveConversation(mode, id) {
  activeConversations[mode] = id;
  sessionStorage.setItem(`venfit-active:${currentUser.id}:${mode}`, id);
}

function renderChatHistory() {
  const focused = document.activeElement.closest('.chat-history-row')?.dataset.id;
  const expanded = historyList.querySelector('.chat-history-more[aria-expanded="true"]')?.closest('.chat-history-row').dataset.id;
  const records = historyStores[chatMode].list();
  historyEmpty.hidden = records.length > 0;
  historyList.replaceChildren();
  for (const record of records) {
    const entry = document.createElement('button');
    entry.type = 'button';
    entry.className = 'chat-history-entry';
    entry.dataset.conversation = record.id;
    if (record.id === activeConversations[chatMode]) entry.setAttribute('aria-current', 'true');
    const title = document.createElement('strong');
    title.textContent = record.title;
    title.title = record.title;
    const time = document.createElement('small');
    if (Number.isFinite(record.updated)) time.textContent = historyDate.format(record.updated);
    entry.append(title, time);
    const row = document.createElement('div');
    row.className = 'chat-history-row';
    row.dataset.id = record.id;
    const more = document.createElement('button');
    more.type = 'button';
    more.className = 'chat-window-button chat-history-more';
    more.innerHTML = icon('more');
    more.setAttribute('aria-label', `${record.title} 대화 옵션`);
    more.title = '대화 옵션';
    const options = document.createElement('div');
    options.className = 'chat-history-actions';
    options.id = `chat-options-${record.id}`;
    options.innerHTML = `
      <button class="button secondary" type="button" data-history-action="rename">이름 변경</button>
      <button class="button danger" type="button" data-history-action="delete">삭제</button>`;
    more.setAttribute('aria-controls', options.id);
    row.append(entry, more, options);
    setHistoryMenu(more, record.id === expanded);
    historyList.append(row);
    if (record.id === focused) entry.focus({ preventScroll: true });
  }
}

function setHistoryMenu(button, open) {
  button.setAttribute('aria-expanded', String(open));
  button.nextElementSibling.hidden = !open;
}

function showHistoryAction(id, action) {
  const record = historyStores[chatMode].get(id);
  if (!record) return;
  const deleting = action === 'delete';
  historyForm.dataset.id = id;
  historyForm.dataset.action = action;
  document.getElementById('chat-history-action-title').textContent = deleting ? '대화 삭제' : '대화 이름 변경';
  historyDescription.textContent = deleting
    ? `‘${record.title}’ 대화를 삭제할까요?${chatMode === 'work' ? ' 구매요청·견적·발주 기록은 ERP에 남습니다.' : ''}`
    : '대화 목록에 표시할 이름을 입력하세요.';
  historyName.value = deleting ? '' : record.title;
  historyName.closest('label').hidden = historyName.disabled = deleting;
  historyName.required = !deleting;
  historyName.setCustomValidity('');
  historySubmit.classList.toggle('primary', !deleting);
  historySubmit.classList.toggle('danger', deleting);
  historySubmit.textContent = deleting ? '삭제' : '저장';
  historyDialog.showModal();
  if (deleting) historyCancel.focus();
  else historyName.select();
}

function resetDeletedConversation(mode, id) {
  if (activeConversations[mode] !== id) return;
  setActiveConversation(mode, crypto.randomUUID());
  if (mode === chatMode && (chatDialog.open || chatIsDocked)) {
    selectChatMode(mode);
    updateChatPreview();
  }
}

function chatBubble(message) {
  const user = message.role === 'user';
  const turn = document.createElement('article');
  turn.className = user ? 'venfit-turn is-user' : 'venfit-turn';
  const bubble = document.createElement('p');
  bubble.className = user ? 'venfit-message is-user' : 'venfit-message';
  const label = document.createElement('strong');
  label.textContent = user ? '나' : message.legal ? '벤핏 · 법령' : '벤핏';
  const content = document.createElement('span');
  content.textContent = message.text;
  bubble.append(label, content);
  turn.append(bubble);
  if (!user && message.legal) turn.append(legalAnswerDetails(message.legal));
  const time = chatTimestamp(message.sentAt);
  if (time) turn.append(time);
  return turn;
}

function chatWelcome() {
  if (isIntakeOnly()) return { role: 'assistant',
    text: `안녕하세요, ${currentUser.name}님. ${currentUser.department}의 구매·수리 요청을 도와드려요. 어떤 부품이 필요하세요?`,
    sentAt: Date.now() };
  const question = legalModeEnabled ? '구매·계약 관련 법령을 물어보세요. 답변에 원문 근거를 붙여 드릴게요.'
    : isBuyer() ? '오늘 어떤 구매 업무부터 살펴볼까요?' : '구매하거나 수리할 부품이 있나요? 품목명부터 알려 주세요.';
  return { role: 'assistant', text: `안녕하세요, 벤핏입니다. ${question}`, sentAt: Date.now() };
}

function chatStarterQuestions() {
  const questions = legalModeEnabled
    ? ['하도급 계약의 서면에는 무엇을 적어야 하나요?', '견적 금액과 확정된 계약 금액은 어떻게 다른가요?']
    : isBuyer()
    ? ['검토할 구매요청이 있나요?', '이번 주 납품 일정을 보고 싶어요', '견적은 어디서 비교하나요?']
    : [({ 생산팀: '산업용 카메라 수리 가능 여부 문의', 자재팀: '광전 센서 구매 요청' })[currentUser.department] ||
      '버터플라이 밸브 구매 요청', '내 요청 상태 확인'];
  const starters = document.createElement('div');
  starters.className = 'venfit-starters';
  starters.setAttribute('role', 'group');
  starters.setAttribute('aria-label', '첫 질문 예시');
  const label = document.createElement('span');
  label.className = 'venfit-starters-label';
  label.textContent = '첫 질문 예시';
  starters.append(label);
  for (const question of questions) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'button secondary';
    button.textContent = question;
    button.addEventListener('click', () => {
      chatMessage.value = question;
      if (!isBuyer()) { chatForm.requestSubmit(); return; }
      chatMessage.focus({ preventScroll: true });
    });
    starters.append(button);
  }
  return starters;
}

function showIntakeActions(record) {
  if (isBuyer() || (!record.options?.length && !record.intake?.request)) return;
  const actions = document.createElement('div');
  actions.className = 'venfit-starters';
  for (const label of record.options || []) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'button secondary';
    button.textContent = label;
    button.onclick = () => { chatMessage.value = label; chatForm.requestSubmit(); };
    actions.append(button);
  }
  if (record.intake?.request && /^PR-\d+$/.test(record.intake.request)) {
    const route = `#my-requests/${record.intake.request}`;
    actions.insertAdjacentHTML('beforeend', action(route, 'ERP에서 접수 확인', 'secondary'));
    actions.lastElementChild.onclick = event => { event.preventDefault(); closeChat({ dock: true, destination: route }); };
  }
  chatLog.append(actions);
}

function setLegalChatMode(enabled) {
  legalModeEnabled = isBuyer() && enabled;
  legalModeToggle.setAttribute('aria-pressed', String(legalModeEnabled));
  chatMessage.placeholder = legalModeEnabled ? '구매·계약 관련 법령을 물어보세요' : '메시지를 입력하세요';
}

function loadConversation(id) {
  setActiveConversation(chatMode, id);
  if (narrowChat.matches) setHistoryVisible(false);
  selectChatMode(chatMode);
  if (historyPanel.hidden) {
    if (chatMode === 'chat') chatLog.focus({ preventScroll: true });
    else chatFrame.focus({ preventScroll: true });
  }
}

function updateChatPreview() {
  let reply = '';
  if (chatIsDocked) {
    const replies = chatMode === 'work'
      ? chatFrame.contentDocument?.querySelectorAll('#log .turn:not(.user) .reply')
      : chatLog.querySelectorAll('.venfit-message:not(.is-user) span');
    reply = replies?.[replies.length - 1]?.textContent.replace(/\s+/g, ' ').trim() || '';
  }
  if (chatCaption.textContent !== reply) chatCaption.textContent = reply;
  chatCaption.hidden = !reply;
  if (reply) chatLauncher.setAttribute('aria-describedby', chatCaption.id);
  else chatLauncher.removeAttribute('aria-describedby');
}

function setChatDocked(docked) {
  chatIsDocked = docked;
  const name = docked ? '벤핏 계속하기' : '벤핏 열기';
  chatLauncher.setAttribute('aria-label', name);
  chatLauncher.title = name;
  updateChatPreview();
}

function chatDockTransform() {
  const panel = chatDialog.getBoundingClientRect();
  const launcher = chatLauncher.getBoundingClientRect();
  const x = launcher.left + launcher.width / 2 - (panel.left + panel.width / 2);
  const y = launcher.top + launcher.height / 2 - (panel.top + panel.height / 2);
  return `translate(${x}px, ${y}px) scale(.66)`;
}

function openChat(opener, request = null) {
  if (!currentUser || chatDialog.open) return;
  const resuming = !request && chatIsDocked;
  chatOpener = opener;
  if (request && isBuyer()) {
    const previous = historyStores.work.list().find(record => record.request === request);
    setActiveConversation('work', previous?.id || crypto.randomUUID());
  }
  selectChatMode(request ? 'work' : chatMode, request);
  if (!historyPanelInitialized) {
    historyPanelInitialized = true;
    setHistoryVisible(matchMedia('(min-width: 1100px)').matches);
  }
  chatDialog.showModal();
  chatLauncher.setAttribute('aria-expanded', 'true');
  setChatDocked(false);
  if (resuming && chatResumeFocus?.isConnected) chatResumeFocus.focus({ preventScroll: true });
  chatResumeFocus = null;
  if (!reduceMotion.matches && chatDialog.animate) {
    chatEntrance = chatDialog.animate([
      { transform: resuming ? chatDockTransform() : 'translateY(12px) scale(.99)', opacity: 0 },
      { transform: 'none', opacity: 1 },
    ], { duration: resuming ? 250 : 180, easing: 'cubic-bezier(.2,.7,.3,1)' });
  }
}

async function closeChat({ dock = false, destination = null, resumeFocus = null } = {}) {
  if (!chatDialog.open || chatDialog.hasAttribute('data-closing')) return;
  const { transform, opacity } = getComputedStyle(chatDialog);
  chatEntrance?.cancel();
  chatEntrance = null;
  chatDialog.setAttribute('data-closing', '');
  let animation;
  if (!reduceMotion.matches && chatDialog.animate) {
    animation = chatDialog.animate([
      { transform, opacity },
      { transform: dock ? chatDockTransform() : 'translateY(7px) scale(.99)', opacity: 0 },
    ], { duration: dock ? 230 : 140, easing: 'ease-in-out', fill: 'forwards' });
    await animation.finished.catch(() => {});
  }
  chatDialog.close();
  animation?.cancel();
  chatDialog.removeAttribute('data-closing');
  chatLauncher.setAttribute('aria-expanded', 'false');
  setChatDocked(dock);
  chatResumeFocus = resumeFocus;
  if (destination) {
    view.focus({ preventScroll: true });
    window.scrollTo(0, 0);
    focusAfterChatNavigation = true;
    if (location.hash === destination) render();
    else location.hash = destination;
    return;
  }
  (dock || !chatOpener?.isConnected ? chatLauncher : chatOpener).focus({ preventScroll: true });
  render(true);
}

function selectChatMode(mode, request = null) {
  const buyer = isBuyer();
  chatMode = buyer ? mode : 'chat';
  sessionStorage.setItem(`venfit-mode:${currentUser.id}`, chatMode);
  const work = chatMode === 'work';
  if (!activeConversations[chatMode]) setActiveConversation(chatMode, crypto.randomUUID());
  const conversation = activeConversations[chatMode];
  chatTabs.hidden = !buyer;
  legalComposerTools.hidden = !buyer;
  chatDialog.classList.toggle('chat-only', !buyer);
  chatPanel.hidden = work;
  workPanel.hidden = !work;
  for (const tab of chatTabs.children) {
    const selected = tab.id === `venfit-${chatMode}-tab`;
    tab.setAttribute('aria-selected', String(selected));
    tab.tabIndex = selected ? 0 : -1;
  }
  if (work) {
    if (request || conversation !== chatFrame.dataset.conversation) {
      chatFrame.dataset.conversation = conversation;
      const params = new URLSearchParams({ window: erpWindow, conversation });
      if (request) params.set('request', request);
      chatFrame.src = `venfit.html?${params}`;
    }
  } else if (chatLog.dataset.conversation !== conversation) {
    chatLog.dataset.conversation = conversation;
    const record = historyStores.chat.get(conversation);
    setLegalChatMode(record ? record.legalMode === true : legalModeEnabled);
    legalChatProgress.textContent = '';
    if (record?.messages.length) {
      chatOpeningMessage = null;
      chatLog.replaceChildren(...record.messages.map(chatBubble));
      showIntakeActions(record);
    } else {
      chatOpeningMessage = chatWelcome();
      chatLog.replaceChildren(chatBubble(chatOpeningMessage), chatStarterQuestions());
    }
    chatForm.reset();
    if (!buyer) {
      chatMessage.value = pendingIntakeMessage(conversation).saved?.message || '';
      document.getElementById('intake-progress').textContent = '';
    }
    chatLog.scrollTop = chatLog.scrollHeight;
  }
  renderChatHistory();
}

legalModeToggle.addEventListener('click', () => {
  setLegalChatMode(!legalModeEnabled);
  legalChatProgress.textContent = '';
  if (chatOpeningMessage) {
    chatOpeningMessage = chatWelcome();
    chatLog.replaceChildren(chatBubble(chatOpeningMessage), chatStarterQuestions());
  }
});

chatTabs.addEventListener('click', event => {
  const tab = event.target.closest('[role="tab"]');
  if (!tab) return;
  if (narrowChat.matches) setHistoryVisible(false);
  selectChatMode(tab.id === 'venfit-work-tab' ? 'work' : 'chat');
});
chatTabs.addEventListener('keydown', event => {
  if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(event.key)) return;
  event.preventDefault();
  const work = event.key === 'End' || (event.key !== 'Home' && chatMode === 'chat');
  if (narrowChat.matches) setHistoryVisible(false);
  selectChatMode(work ? 'work' : 'chat');
  document.getElementById(`venfit-${chatMode}-tab`).focus();
});
chatForm.addEventListener('submit', async event => {
  event.preventDefault();
  const message = chatMessage.value.trim();
  if (!message || chatForm.dataset.sending) return;
  const id = activeConversations.chat;
  const previous = historyStores.chat.get(id);
  if (!previous && !chatOpeningMessage) {
    loadConversation(crypto.randomUUID());
    chatMessage.value = message;
    chatMessage.focus();
    return;
  }
  const past = previous?.messages.length ? previous.messages : [chatOpeningMessage].filter(Boolean);
  const legal = isBuyer() && legalModeEnabled;
  const send = chatForm.querySelector('button[type="submit"]');
  const intakeProgress = document.getElementById('intake-progress');
  let result = { answer: '일반 대화는 아직 준비 중이에요. 구매요청을 처리하려면 Work 탭을 열어 주세요.' };
  chatForm.dataset.sending = 'true';
  send.disabled = true;
  legalModeToggle.disabled = true;
  try {
    if (!isBuyer()) {
      intakeProgress.textContent = '요청 내용을 확인하고 있어요.';
      result = await intakeTurn(message, id);
      if (id === activeConversations.chat) intakeProgress.textContent = '';
    }
    else if (legal) {
      legalChatProgress.textContent = '관련 법령과 근거를 찾는 중이에요.';
      const history = past.filter(item => item.legal).slice(-6).map(({ role, text }) => ({ role, text: text.slice(0, 2000) }));
      result = await requestLegal('legal/chat', { message, history });
      if (id === activeConversations.chat) legalChatProgress.textContent = '';
    }
  } catch (error) {
    if (legal) {
      if (id === activeConversations.chat) legalChatProgress.textContent = error.message;
      return;
    }
    if (id === activeConversations.chat) intakeProgress.textContent = error.message;
    return;
  } finally {
    delete chatForm.dataset.sending;
    send.disabled = false;
    legalModeToggle.disabled = false;
  }
  if (previous && !historyStores.chat.get(id)) return;
  const turn = [
    { role: 'user', text: message, sentAt: Date.now(), ...(legal && { legal: true }) },
    { role: 'assistant', text: result.answer, sentAt: Date.now(), ...(legal && { legal: result }) },
  ];
  const record = historyStores.chat.save({
    id, title: previous?.title || message.replace(/\s+/g, ' ').slice(0, 70),
    request: result.draft?.request || null, messages: [...past, ...turn], intake: result.draft, options: result.options, legalMode: legal,
  });
  if (!isBuyer()) {
    sessionStorage.removeItem(pendingIntakeMessage(id).key);
    if (result.draft?.request && !/^PR-\d+$/i.test(message)) {
      erpChanges.postMessage('changed');
      render(true);
    }
  }
  if (id !== activeConversations.chat) { renderChatHistory(); return; }
  chatOpeningMessage = null;
  chatLog.querySelector('.venfit-starters')?.remove();
  chatLog.append(...turn.map(chatBubble));
  showIntakeActions(record);
  renderChatHistory();
  if (chatMessage.value.trim() === message) chatForm.reset();
  chatLog.scrollTo({ top: chatLog.scrollHeight, behavior: reduceMotion.matches ? 'auto' : 'smooth' });
  chatMessage.focus({ preventScroll: true });
});

historyToggle.addEventListener('click', () => setHistoryVisible(historyPanel.hidden));
newConversation.addEventListener('click', () => {
  loadConversation(crypto.randomUUID());
  if (chatMode === 'chat') chatMessage.focus({ preventScroll: true });
});
historyList.addEventListener('click', event => {
  const control = event.target.closest('[data-history-action]');
  if (control) {
    showHistoryAction(control.closest('.chat-history-row').dataset.id, control.dataset.historyAction);
    return;
  }
  const more = event.target.closest('.chat-history-more');
  if (more) {
    for (const other of historyList.querySelectorAll('.chat-history-more[aria-expanded="true"]')) {
      if (other !== more) setHistoryMenu(other, false);
    }
    setHistoryMenu(more, more.getAttribute('aria-expanded') !== 'true');
    return;
  }
  const entry = event.target.closest('[data-conversation]');
  if (entry) loadConversation(entry.dataset.conversation);
});
historyCancel.addEventListener('click', () => historyDialog.close());
historyName.addEventListener('input', () => historyName.setCustomValidity(''));
historyForm.addEventListener('submit', event => {
  event.preventDefault();
  const { id, action } = historyForm.dataset;
  const store = historyStores[chatMode];
  const record = store.get(id);
  const deleting = action === 'delete';
  if (record && deleting && !store.remove(id)) {
    historyDescription.textContent = '브라우저에서 대화를 삭제할 수 없습니다. 다시 시도해 주세요.';
    return;
  }
  if (record && !deleting) {
    const title = historyName.value.trim();
    if (!title) {
      historyName.setCustomValidity('대화 이름을 입력하세요.');
      historyName.reportValidity();
      return;
    }
    store.save({ ...record, title, customTitle: true });
  }
  const moreSelector = `[data-id="${CSS.escape(id)}"] .chat-history-more`;
  const more = historyList.querySelector(moreSelector);
  if (more) setHistoryMenu(more, false);
  historyDialog.close();
  if (deleting) resetDeletedConversation(chatMode, id);
  renderChatHistory();
  const focusTarget = deleting ? historyList.querySelector('[aria-current="true"]')
    : historyList.querySelector(moreSelector);
  (focusTarget || newConversation).focus({ preventScroll: true });
});
window.addEventListener('storage', event => {
  if (event.oldValue && event.newValue === null && historyStores) {
    for (const mode of ['chat', 'work']) {
      const id = activeConversations[mode];
      if (id && historyStores[mode].ownsKey(event.key) && event.key.endsWith(':' + id)) resetDeletedConversation(mode, id);
    }
  }
  if (historyStores?.[chatMode].ownsKey(event.key)) renderChatHistory();
});
chatLauncher.addEventListener('click', () => openChat(chatLauncher));
chatDock.addEventListener('click', () => closeChat({ dock: true }));
chatClose.addEventListener('click', () => closeChat());
chatDialog.addEventListener('cancel', event => {
  event.preventDefault();
  closeChat();
});
logoutButton.addEventListener('click', () => changeAccount());
switchAccounts.addEventListener('click', event => {
  const control = event.target.closest('[data-account]');
  if (control) changeAccount(control.dataset.account, control);
});
document.addEventListener('click', event => {
  if (accountMenu.open && !accountMenu.contains(event.target)) accountMenu.open = false;
});
accountMenu.querySelector('a').addEventListener('click', () => {
  accountMenu.open = false;
  accountToggle.focus();
});
accountMenu.addEventListener('keydown', event => {
  if (event.key !== 'Escape' || !accountMenu.open) return;
  accountMenu.open = false;
  accountToggle.focus();
});
const workReplies = new MutationObserver(() => {
  if (chatIsDocked && chatMode === 'work') updateChatPreview();
});
chatFrame.addEventListener('load', () => {
  workReplies.disconnect();
  const frameDocument = chatFrame.contentDocument;
  if (!frameDocument) return;
  const workLog = frameDocument.getElementById('log');
  if (workLog) workReplies.observe(workLog, { childList: true });
  if (chatIsDocked && chatMode === 'work') updateChatPreview();
  frameDocument.addEventListener('keydown', event => {
    if (event.key !== 'Escape' || event.isComposing || !chatDialog.open) return;
    event.preventDefault();
    closeChat();
  });
  frameDocument.addEventListener('click', event => {
    const anchor = event.target.closest('a[href]');
    if (!anchor || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const url = new URL(anchor.href);
    if (url.origin !== location.origin || url.pathname !== '/' || !url.hash || url.search) return;
    event.preventDefault();
    closeChat({ dock: true, destination: url.hash, resumeFocus: anchor });
  });
});

window.addEventListener('hashchange', () => render());
window.addEventListener('pageshow', event => { if (event.persisted) loadSession(); });
window.addEventListener('focus', () => render(true));
erpChanges.addEventListener('message', event => { if (event.data === 'changed') render(true); });
setInterval(() => render(true), 2000);
view.addEventListener('input', event => {
  const input = event.target;
  if (input.matches('[data-list-filter]')) {
    sessionStorage.setItem(`erp-filter/${input.dataset.listFilter}`, input.value);
    filterRows(input);
  }
  const form = input.form;
  if (!form) return;
  form.dataset.dirty = 'true';
  if (form.id === 'inspection-form') {
    form.elements.reason.required = Number(form.elements.rejected.value) > 0;
    form.elements.rejected.setCustomValidity('');
  }
});
view.addEventListener('submit', async event => {
  const form = event.target;
  if (!form.dataset.manualAction && !['new-request', 'edit-request', 'supplier-form', 'new-receipt', 'inspection-form', 'erp-event-form'].includes(form.id)) return;
  event.preventDefault();
  if (form.dataset.sending) return;
  const fields = Object.fromEntries(new FormData(form));
  if (form.id === 'inspection-form' && Number(fields.accepted) + Number(fields.rejected) !== Number(form.dataset.quantity)) {
    form.elements.rejected.setCustomValidity('합격과 불합격 수량의 합계가 도착 수량과 일치해야 합니다.');
    form.elements.rejected.reportValidity();
    return;
  }
  const control = event.submitter || form.querySelector('[type="submit"]');
  control.disabled = true;
  form.dataset.sending = 'true';
  try {
    const { id, job } = form.dataset;
    if (form.dataset.manualAction) {
      await submitManualPurchase(form, fields);
    } else if (form.id === 'erp-event-form') {
      await erpApi(`requests/${id}/erp-events`, fields);
      await render();
      notify('ERP 후속 상태를 수신했습니다.');
    } else if (form.id === 'new-receipt' || form.id === 'inspection-form') {
      const isReceipt = form.id === 'new-receipt';
      const data = isReceipt ? { quantity: Number(fields.quantity) }
        : { accepted: Number(fields.accepted), rejected: Number(fields.rejected), reason: fields.reason.trim() };
      const signature = JSON.stringify(data);
      if (signature !== form.dataset.payload) {
        form.dataset.payload = signature;
        form.dataset.key = crypto.randomUUID();
      }
      data.key = form.dataset.key;
      const gr = await erpApi(isReceipt ? `orders/${id}/receipts` : `receipts/${id}/inspection`, data);
      if (isReceipt) location.hash = `receipt/${gr.id}`;
      else await render();
      notify(isReceipt ? `${gr.id} 입고를 등록했습니다. 도착한 자재를 검수하세요.` : `검수를 확정했습니다. 합격 수량 ${qty(gr.accepted, gr.unit)}를 재고에 반영했습니다.`);
    } else if (form.id === 'supplier-form') {
      const vendor = await erpApi(id ? `suppliers/${id}` : 'suppliers', fields, id ? 'PATCH' : 'POST');
      location.hash = `vendors/${vendor.id}`;
      notify('거래처를 저장했습니다.');
    } else {
      const data = { ...fields, job, quantity: Number(fields.quantity) };
      const item = await erpApi(id ? `requests/${id}` : 'requests', data, id ? 'PATCH' : 'POST');
      location.hash = `${requestPage()}/${item.id}`;
      notify(id ? '구매요청을 수정했습니다. 구매 담당자가 다시 검토해야 합니다.' : `${item.id} 구매요청을 제출했습니다.`);
    }
  } catch (error) {
    notify(error.message, true);
  } finally {
    delete form.dataset.sending;
    control.disabled = false;
  }
});
view.addEventListener('click', async event => {
  const chatAction = event.target.closest('[data-chat-request]');
  if (chatAction) return openChat(chatAction, chatAction.dataset.chatRequest);
  if (event.target.closest('[data-retry]')) return render();
  const remove = event.target.closest('[data-remove]');
  if (remove) {
    if (!window.confirm(`${remove.textContent}를 진행할까요?`)) return;
    remove.disabled = true;
    try {
      const path = remove.dataset.remove;
      await erpApi(path, {}, 'DELETE');
      location.hash = path.startsWith('requests/') ? requestPage() : 'vendors';
      notify('삭제했습니다.');
    } catch (error) {
      notify(error.message, true);
    } finally {
      remove.disabled = false;
    }
    return;
  }
  const control = event.target.closest('[data-review]');
  if (!control) return;
  control.disabled = true;
  try {
    await erpApi(`requests/${control.dataset.review}/review`, {});
    await render();
    notify('구매요청을 검토했습니다. 벤핏에서 이어서 처리할 수 있습니다.');
  } catch (error) {
    notify(error.message, true);
  } finally {
    control.disabled = false;
  }
});
async function changeAccount(account, control = logoutButton) {
  const controls = [...switchAccounts.querySelectorAll('button'), logoutButton];
  controls.forEach(button => { button.disabled = true; });
  try {
    if (account) {
      await erpApi('auth/login', { account });
      location.replace('/');
    } else {
      await erpApi('auth/logout', {});
      location.replace('/login.html');
    }
  } catch (error) {
    notify(error.message, true);
    controls.forEach(button => { button.disabled = false; });
    control.focus();
  }
}

async function loadSession() {
  try {
    const user = await erpApi('auth/session');
    if (currentUser && currentUser.id !== user.id) {
      location.reload();
      return;
    }
    if (!currentUser) {
      historyStores = { chat: createChatHistory(user.id, 'chat'), work: createChatHistory(user.id, 'work') };
      for (const mode of ['chat', 'work']) activeConversations[mode] = sessionStorage.getItem(`venfit-active:${user.id}:${mode}`);
      if (user.role === 'buyer' && sessionStorage.getItem(`venfit-mode:${user.id}`) === 'work') chatMode = 'work';
    }
    currentUser = user;
    if (isBuyer()) {
      chatPanel.setAttribute('role', 'tabpanel');
      chatPanel.setAttribute('aria-labelledby', 'venfit-chat-tab');
    }
    const label = demoAccountLabel(user);
    document.getElementById('account-name').textContent = label;
    accountToggle.setAttribute('aria-label', `${label} 계정 전환`);
    const accounts = await erpApi('auth/accounts');
    switchAccounts.replaceChildren(...accounts.filter(account => account.id !== user.id).map(account => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'account-option';
      button.dataset.account = account.id;
      button.textContent = demoAccountLabel(account) + '로 전환';
      return button;
    }));
    document.getElementById('demo-mail-link').hidden = !isBuyer();
    accountActions.hidden = false;
    await render();
  } catch (error) {
    view.innerHTML = header('로그인 상태를 확인할 수 없습니다', error.message, action('/login.html', '로그인 화면'));
    view.setAttribute('aria-busy', 'false');
  }
}

loadSession();
