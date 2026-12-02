const dashboardDate = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'full',
});
const dashboardDay = new Intl.DateTimeFormat('en', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
});

function dashboardToday() {
  const { year, month, day } = Object.fromEntries(dashboardDay.formatToParts().map(part => [part.type, part.value]));
  return `${year}-${month}-${day}`;
}

function isOverdueDelivery(order, today) {
  return Boolean(order.promised && order.promised < today && order.delivery.remaining > 0);
}

function dashboardMetrics(items) {
  return `<section class="dashboard-metrics" aria-label="주요 지표">${items.map(([label, count, route, glyph, detail, attention]) =>
    `<a class="dashboard-metric${attention && count ? ' needs-attention' : ''}" href="#${route}">
      <span class="dashboard-metric-label">${icon(glyph)}${label}</span>
      <strong>${number.format(count)}<small>건</small></strong>
      <span class="dashboard-metric-detail">${detail}</span>
    </a>`).join('')}</section>`;
}

function dashboardTable(title, columns, rows, empty, route, label, compact = false) {
  const register = table(columns, rows, empty);
  return panel(title, compact ? `<div class="dashboard-compact-table">${register}</div>` : register, link(route, label));
}

function dashboardRegisters(primary, secondary) {
  return `<div class="dashboard-registers"><div class="dashboard-column">${primary}</div>
    <div class="dashboard-column">${secondary}</div></div>`;
}

function dashboardRequests(requests, limit = 4) {
  return requests.slice(0, limit).map(item => {
    const quantity = qty(item.quantity, item.unit);
    const due = `<time datetime="${text(item.date)}">${text(item.date)}</time>`;
    return [
      `${requestLink(item.id)}<span class="cell-note dashboard-mobile-detail">${due}</span>`,
      `${text(item.name)}${item.site ? `<span class="cell-note">${text(item.site)}</span>` : ''}
      <span class="cell-note dashboard-mobile-detail">요청 ${quantity}</span>`,
      quantity, due, status(item),
    ];
  });
}

function procurementChart(requests) {
  const stages = [
    ['접수', 'submitted', 'procurement/review', 'wait'],
    ['검토 완료', 'reviewed', 'procurement', 'neutral'],
    ['견적요청 발송', 'quoted', 'procurement/sourcing', 'progress'],
    ['발주 완료', 'ordered', 'procurement/orders', 'ready'],
  ];
  const rows = stages.map(([label, key, route, tone]) => {
    const count = requests.filter(item => item.status === key).length;
    const share = requests.length ? count / requests.length * 100 : 0;
    return `<li class="dashboard-bar-row">
      <div>${link(route, label)}<strong>${number.format(count)}건</strong></div>
      <span class="dashboard-bar" aria-hidden="true"><i class="${tone}" style="width:${share}%"></i></span>
    </li>`;
  }).join('');
  return panel('구매 진행 현황', `<ul class="dashboard-bars">${rows}</ul>`,
    `<span class="dashboard-panel-total">전체 ${number.format(requests.length)}건</span>`);
}

function readinessChart(jobs) {
  const sites = new Map();
  for (const job of jobs) {
    const site = job.site || '현장 미지정';
    const count = sites.get(site) || { ready: 0, total: 0 };
    if (job.stock >= job.need) count.ready++;
    count.total++;
    sites.set(site, count);
  }
  if (!sites.size) return panel('현장별 자재 준비', '<p class="empty">등록된 작업지시가 없습니다.</p>');
  const rows = Array.from(sites, ([site, { ready, total }]) => {
    const share = ready / total * 100;
    return `<li class="dashboard-bar-row">
      <div><span>${text(site)}</span><strong>${ready} / ${total}건</strong></div>
      <span class="dashboard-bar readiness" aria-hidden="true"><i class="ready" style="width:${share}%"></i></span>
    </li>`;
  }).join('');
  return panel('현장별 자재 준비', `<ul class="dashboard-bars">${rows}</ul>`,
    '<span class="dashboard-panel-total">준비 완료 / 전체 작업</span>');
}

function buyerOverview(state, receiving, today) {
  const review = state.requests.filter(item => item.status === 'submitted');
  const quoted = state.requests.filter(item => item.status === 'quoted' && !item.transfer);
  const stage = { submitted: 0, reviewed: 1, quoted: 2 };
  const queue = state.requests.filter(item => item.status !== 'ordered' && !item.transfer).sort((a, b) =>
    stage[a.status] - stage[b.status] || a.date.localeCompare(b.date));
  const outstanding = receiving.orders.filter(item => item.delivery.accepted < item.quantity);
  const overdue = outstanding.filter(item => isOverdueDelivery(item, today));
  const schedule = [...outstanding].sort((a, b) => (a.promised || '\uffff').localeCompare(b.promised || '\uffff'));
  const metrics = dashboardMetrics([
    ['검토 대기', review.length, 'procurement/review', 'requests', '접수된 구매요청', true],
    ['견적 진행', quoted.length, 'procurement/sourcing', 'mail', '견적요청 발송 후 ERP 전달 전'],
    ['납품 진행', outstanding.length, 'receipt/open', 'receipt', '발주 수량 검수 완료 전'],
    ['납기 경과', overdue.length, 'receipt/overdue', 'stock', '입고·교체할 수량 있음', true],
  ]);
  const requests = dashboardTable('구매요청 업무함', ['구매요청', '품목·현장', '요청 수량', '요청 납기', '상태'],
    dashboardRequests(queue, 5), '처리할 구매요청이 없습니다.', 'procurement', '전체 구매요청', true);
  const deliveries = dashboardTable('납품 일정', ['발주번호', '품목', '약속 납기', '납품 상태'], schedule.slice(0, 5).map(order => [
    link(`receipt/${order.id}`, order.id), text(order.name), text(order.promised || '미등록'),
    isOverdueDelivery(order, today) ? badge('납기 경과', 'late') :
      order.promised === today && order.delivery.remaining > 0 ? badge('오늘 납기', 'wait')
        : badge(order.delivery.status, order.delivery.pending ? 'wait' : 'neutral'),
  ]), '진행 중인 납품이 없습니다.', 'receipt/open', '납품 목록');
  const orders = dashboardTable('최근 발주', ['발주번호', '거래처', '발주 금액'], receiving.orders.slice(0, 5).map(order => [
    link(`procurement/${order.id}`, order.id), text(order.supplier_name), currency(order.total),
  ]), '생성된 발주가 없습니다.', 'procurement/orders', '발주 목록');
  return metrics + dashboardRegisters(requests + deliveries, procurementChart(state.requests) + orders);
}

function operatorOverview(state, receiving, department) {
  const shortages = state.jobs.filter(job => job.stock < job.need).sort((a, b) => (b.need - b.stock) - (a.need - a.stock));
  const openRequests = state.requests.filter(item => item.status !== 'ordered' && !item.transfer);
  const inspections = receiving.receipts.filter(receipt => receipt.inspected === null);
  const metrics = dashboardMetrics([
    ['작업지시', state.jobs.length, 'production', 'work', '등록된 작업 기준'],
    ['자재 부족 작업', shortages.length, 'production/shortages', 'stock', '필요 수량이 현재고보다 많음', true],
    ['진행 중 구매요청', openRequests.length, 'my-requests/open', 'requests', '아직 처리 중인 내 요청'],
    ...(department ? [] : [['검수 대기', inspections.length, 'receipt/inspect', 'receipt', '도착 후 검수를 기다리는 자재', true]]),
  ]);
  const work = dashboardTable('자재 부족 작업', ['작업지시', '품목·창고', '필요 수량', '현재고', '부족 수량'],
    shortages.slice(0, 5).map(job => [
      link(`production/${job.id}`, job.id), `${text(job.name)}<span class="cell-note">${text(job.warehouse)}</span>
        <span class="cell-note dashboard-mobile-detail">필요 ${qty(job.need, job.unit)} · 재고 ${qty(job.stock, job.unit)}</span>`,
      qty(job.need, job.unit), qty(job.stock, job.unit), badge(qty(job.need - job.stock, job.unit), 'wait'),
    ]), '자재가 부족한 작업이 없습니다.', 'production/shortages', '부족 작업 목록', true);
  const pending = dashboardTable('입고·검수 대기', ['입고번호', '품목·창고', '입고 수량', '상태'], inspections.slice(0, 4).map(receipt => [
    link(`receipt/${receipt.id}`, receipt.id), `${text(receipt.name)}<span class="cell-note">${text(receipt.warehouse)}</span>`,
    qty(receipt.quantity, receipt.unit), badge(receipt.status, 'wait'),
  ]), '검수를 기다리는 입고 건이 없습니다.', 'receipt/inspect', '검수 목록');
  const requests = dashboardTable('최근 구매요청', ['구매요청', '품목·현장', '상태'],
    state.requests.slice(0, 4).map(item => [
      `${requestLink(item.id)}<span class="cell-note">납기 ${text(item.date)}</span>`,
      `${text(item.name)}${item.site ? `<span class="cell-note">${text(item.site)}</span>` : ''}`, status(item),
    ]), '접수된 구매요청이 없습니다.', 'my-requests', '요청 목록');
  return metrics + dashboardRegisters(work + (department ? '' : pending), readinessChart(state.jobs) + requests);
}

function renderDashboard(state, receiving, buyer, department) {
  const today = dashboardToday();
  const title = buyer ? '구매 운영 대시보드' : `${department || '공정 운영'} 대시보드`;
  const description = buyer ? '구매요청 검토부터 발주와 납품까지 확인하세요.'
    : department ? '작업 자재와 내가 접수한 요청을 확인하세요.' : '작업에 필요한 자재와 현장 검수 현황을 확인하세요.';
  return `<div class="erp-dashboard"><header class="dashboard-head">
    <div><h1>${title}</h1><p>${description}</p></div>
    <time datetime="${today}">${icon('calendar')}${dashboardDate.format()}</time>
  </header>${buyer ? buyerOverview(state, receiving, today) : operatorOverview(state, receiving, department)}</div>`;
}
