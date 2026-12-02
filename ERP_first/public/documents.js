function detailLink(route, id) {
  return `<a class="row-detail" href="#${text(route)}" aria-label="${text(id)} 상세 보기">상세 보기 <span aria-hidden="true">›</span></a>`;
}

function qty(value, unit = '개') {
  return value == null ? '미기록' : `${number.format(value)}${unit || '개'}`;
}

function recorded(value) { return value ?? '미기록'; }

function documentHead(title, record, statusLabel, back) {
  return header(title, [record.project, record.site].filter(Boolean).join(' · '), back) +
    `<div class="document-meta">${badge(statusLabel, ['미입고', '검수 대기', '접수'].includes(statusLabel) ? 'wait' : 'neutral')}
      <span>담당자 <strong>${text(recorded(record.owner))}</strong></span></div>`;
}

function information(title, entries, extra = '') {
  return panel(title, `<div class="panel-body">${details(entries)}${extra}</div>`, '', true);
}

function linkedDocuments(entries) {
  return panel('연결 문서', `<div class="panel-body docs">${entries.map(([title, route, label]) =>
    `<div class="doc"><span>${text(title)}</span>${route ? link(route, label) : text(label || '생성 전')}</div>`).join('')}</div>`, '', true);
}

function deliverySummary(delivery, ordered, unit) {
  return panel('납품 진행', `<div class="panel-body">
    <div class="delivery-lead"><strong>${qty(delivery.accepted, unit)} <small>/ ${qty(ordered, unit)} 합격</small></strong>${badge(delivery.status)}</div>
    <progress class="delivery-progress" max="${ordered}" value="${delivery.accepted}" aria-label="발주 수량 대비 검수 합격 수량"></progress>
    ${details([['누적 도착', qty(delivery.received, unit)], ['검수 대기', qty(delivery.pending, unit)],
      ['미도착', qty(delivery.undelivered, unit)], ['교체 필요', qty(delivery.replacement, unit)],
      ['누적 불합격', qty(delivery.rejected, unit)], ['추가 입고 가능', qty(delivery.remaining, unit)]])}
    </div>`, '', true);
}

function receiptTable(rows) {
  return table(['입고번호', '발주번호', '품목', '도착일', '입고 수량', '검수 상태', '조회'], rows.map(gr => [
    link(`receipt/${gr.id}`, gr.id), link(`receipt/${gr.order}`, gr.order), text(gr.name), text(recorded(gr.arrived)),
    qty(gr.quantity, gr.unit), badge(gr.status, gr.accepted == null ? 'wait' : ''), detailLink(`receipt/${gr.id}`, gr.id),
  ]), '등록된 입고 문서가 없습니다.');
}

function orderTable(rows, section) {
  const buyerView = section === 'procurement';
  const columns = buyerView ? ['발주번호', '구매요청', '거래처', '수량', '발주 금액', '조회']
    : ['발주번호', '프로젝트 · 품목', '납품 창고', '약속 납기', '합격 / 발주', '납품 상태', '조회'];
  return table(columns, rows.map(po => {
    const route = `${section}/${po.id}`;
    const cells = buyerView ? [requestLink(po.request), link(`vendors/${po.supplier}`, po.supplier_name || vendorName(po.supplier)),
      qty(po.quantity, po.unit), currency(po.total)] : [
      `<span class="cell-note">${text(recorded(po.project))}</span>${text(po.name)}`, text(po.warehouse), text(recorded(po.promised)),
      `${number.format(po.delivery.accepted)} / ${qty(po.quantity, po.unit)}`, badge(po.delivery.status, po.delivery.accepted === po.quantity ? '' : 'wait')];
    return [link(route, po.id), ...cells, detailLink(route, po.id)];
  }), '조회할 발주가 없습니다.');
}

function materialPage(item) {
  return header(item.name, `${item.code} · ${item.spec}`, action('#inventory', '품목 목록', 'secondary')) +
    panel('창고별 가용재고', table(['창고', '현재고', '단위'], item.warehouses.map(row => [
      text(row.warehouse), qty(row.stock, item.unit), text(item.unit),
    ]))) +
    panel('관련 작업지시', workOrderTable(item.jobs), '', true) +
    panel('관련 구매요청', requestTable(item.requests), '', true) +
    (isIntakeOnly() ? '' : panel('입고 이력', receiptTable(item.receipts), '', true));
}

function supplierPage(item) {
  const perf = item.performance;
  const company = item.metadata;
  const manage = `<div class="manage">${action(`#vendors/${item.id}/edit`, '거래처 수정', 'secondary', 'edit')}
    ${item.rfqs.length ? '<span class="muted">견적요청 이력이 있는 거래처입니다.</span>' : removeButton(`suppliers/${item.id}`, '거래처 삭제')}</div>`;
  const results = perf.orders ? details([
    ['발주 건수', `${perf.orders}건`], ['최근 거래일', recorded(perf.last_trade)],
    ['납기 준수', perf.assessed ? `${perf.on_time} / ${perf.assessed}건` : '평가 가능한 납품 없음'],
    ['검수 불합격 수량', qty(perf.rejected)],
  ]) : '<p class="muted">거래 이력 없음</p>';
  return header(item.name, `거래처 ${item.id}`, action('#vendors', '거래처 목록', 'secondary')) +
    `<div class="grid"><div>${information('거래처 정보', [['거래처 코드', item.id], ['견적 수신 이메일', item.email],
      ['영업 담당자', recorded(item.contact)], ['결제 조건', recorded(item.terms)], ['지역', company.region || '미확인'],
      ['웹사이트', company.website || '미확인'], ['자료 출처', company.source_label || '미확인'],
      ['자료 기준일', company.observed_at || '미확인'], ['업력', '미확인'], ['인증', '미확인'], ['공식 확인', '미확인']], manage)}</div>
      ${panel('거래 실적', `<div class="panel-body">${results}</div>`)}</div>` +
    panel('공급 품목', table(['품목코드', '품목명', '규격', '참고 단가', '최근 발주 단가', '최근 거래일'], item.materials.map(row => [
      text(row.code), text(row.name), text(row.spec), row.reference_price == null ? '미등록' : currency(row.reference_price),
      row.price == null ? '거래 이력 없음' : currency(row.price), text(row.last_trade || '—'),
    ]), '등록한 공급 품목이 없습니다.'), '', true) +
    panel('관련 발주', orderTable(item.orders, 'procurement'), '', true) +
    panel('관련 견적요청', table(['견적요청 번호', '원 구매요청', '발송일', '조회'], item.rfqs.map(rfq => [
      link(`procurement/${rfq.id}`, rfq.id), requestLink(rfq.request), text(recorded(rfq.created)), detailLink(`procurement/${rfq.id}`, rfq.id),
    ])), '', true);
}

function manualProcurement(item) {
  const back = action(`#procurement/${item.id}`, '구매요청 상세', 'secondary');
  const rfq = item.manualRfq;
  const heading = documentHead(`${item.id} 수동 처리`, item, statuses[item.status][0], back);
  const request = information('요청 품목', [['품목', `${item.name} (${item.code})`], ['규격', item.spec],
    ['구매 수량', qty(item.quantity, item.unit)], ['요청 납기', item.date]]);
  if (!rfq) {
    const choices = item.suppliers.map(vendor => `<label class="supplier-choice">
      <input type="checkbox" name="suppliers" value="${text(vendor.id)}">
      <span><strong>${text(vendor.name)}</strong><small>${text(vendor.email)}</small></span>
    </label>`).join('');
    const { quantity, date, reason } = item;
    const snapshot = text(JSON.stringify({ quantity, date, reason }));
    const list = choices ? `<form class="form" data-manual-action="send_rfq" data-id="${item.id}" data-request="${snapshot}">
      ${item.manualFallback ? '<p class="muted">이 품목에 연결된 거래처가 없습니다. 공급 가능 여부를 문의할 ERP 등록 거래처를 직접 선택하세요.</p>' : ''}
      <fieldset class="supplier-choices"><legend>견적요청 수신 거래처</legend>${choices}</fieldset>
      <p class="muted">선택한 거래처의 발송 기록은 테스트 수신함에 남습니다.</p>
      <div class="form-actions">${submitButton('견적요청 발송')}</div>
    </form>` : '<p class="muted">이 품목의 등록 거래처가 없습니다. 벤핏에서 신규 업체를 찾을 수 있습니다.</p>';
    return heading + request + panel('거래처 선택', `<div class="panel-body">${list}</div>`, '', true);
  }
  const rows = rfq.recipients.map(vendor => {
    const quote = rfq.quotes.find(entry => entry.supplier === vendor.supplier);
    const order = quote && !vendor.prospect ? `<form data-manual-action="create_order" data-id="${item.id}" data-supplier="${text(vendor.supplier)}"
        data-price="${quote.price}" data-days="${quote.days}" data-vendor="${text(vendor.name)}" data-quantity="${item.quantity}">
        ${submitButton('이 견적으로 발주')}
      </form>` : '–';
    return [vendor.prospect ? text(vendor.name) : link(`vendors/${vendor.supplier}`, vendor.name), quote ? currency(quote.price)
      : badge(vendor.received ? '회신 도착 · 미입력' : '회신 대기', 'wait'),
      quote ? `${quote.days}일` : '–', quote ? currency(quote.price * item.quantity) : '–',
      action(`#procurement/${rfq.id}/${vendor.supplier}`, rfq.transfer ? '견적 보기' : quote ? '견적 수정' : '견적 입력', 'secondary'), order];
  });
  return heading + request + panel('업체별 견적', table(['거래처', '견적 단가', '예상 납기', '합계', '견적', '발주'], rows),
    quoteEntryControls(rfq), true);
}

function demoPurchaseForm(action, request, label) {
  return `<form data-manual-action="${action}" data-id="${request}">${submitButton(label)}</form>`;
}

function quoteEntryControls(rfq) {
  const unentered = !rfq.order && !rfq.transfer && rfq.recipients.some(row => row.received && !rfq.quotes.some(quote => quote.supplier === row.supplier));
  return `<div class="action-group">${action(`#mail/${rfq.id}`, '테스트 수신함', 'secondary')}
    ${rfq.transfer ? action(`#procurement/${rfq.transfer}`, 'ERP 전달 내역', 'secondary') : ''}
    ${unentered ? demoPurchaseForm('demo_record_quotes', rfq.request, '데모 견적 일괄 입력') : ''}</div>`;
}

async function submitManualPurchase(form, fields) {
  const { manualAction, id, supplier, price, days, vendor, quantity } = form.dataset;
  let details = {};
  if (manualAction === 'send_rfq') {
    const suppliers = new FormData(form).getAll('suppliers');
    if (!suppliers.length) throw new Error('견적요청을 보낼 거래처를 선택하세요.');
    details = { suppliers, request: JSON.parse(form.dataset.request) };
  } else if (manualAction === 'record_quote') {
    details = { supplier, price: Number(fields.price), days: Number(fields.days) };
  } else if (manualAction === 'create_order') {
    if (!window.confirm(`${vendor}에 ${quantity}개를 ${currency(Number(price) * Number(quantity))}에 발주하시겠습니까? 예상 납기는 ${days}일입니다.`)) return;
    details = { supplier, quote: { price: Number(price), days: Number(days) } };
  }
  const signature = JSON.stringify(details);
  if (signature !== form.dataset.payload) {
    form.dataset.payload = signature;
    form.dataset.key = crypto.randomUUID();
  }
  const result = await erpApi(`requests/${id}/manual`, { action: manualAction, key: form.dataset.key, details });
  if (manualAction === 'send_rfq') {
    await render();
    notify(`${result.data.id} 견적요청을 테스트 수신함에 기록했습니다.`);
  } else if (manualAction === 'record_quote') {
    location.hash = `procurement/${id}/manual`;
    notify('견적을 저장했습니다.');
  } else if (manualAction === 'demo_receive_replies') {
    await render();
    notify(`협력업체 더미 회신 ${result.data.received}건을 받았습니다.`);
  } else if (manualAction === 'demo_record_quotes') {
    await render();
    notify(`데모 견적 ${result.data.saved}건을 ERP에 저장했습니다.`);
  } else {
    location.hash = `procurement/${result.data.id}`;
    notify(`${result.data.id} 발주서를 생성했습니다.`);
  }
}

function rfqPage(rfq, supplier) {
  const back = action('#procurement/rfqs', '견적요청 목록', 'secondary');
  const quoteView = supplier && rfq.recipients.find(row => row.supplier === supplier);
  const quotes = rfq.quotes || [];
  if (supplier && !quoteView) throw new Error('해당 업체의 견적을 찾을 수 없습니다.');
  if (quoteView) {
    const quote = quotes.find(row => row.supplier === supplier);
    const form = rfq.order || rfq.transfer ? '' : `<form class="form" data-manual-action="record_quote" data-id="${rfq.request}" data-supplier="${text(supplier)}">
      <label>견적 단가 (원)<input name="price" type="number" min="1" max="1000000000" step="1" value="${quote?.price ?? ''}" required></label>
      <label>예상 납기 (일)<input name="days" type="number" min="1" max="365" step="1" value="${quote?.days ?? ''}" required></label>
      <div class="form-actions">${submitButton('견적 저장')}</div>
    </form>`;
    return documentHead(`${quoteView.name} 견적`, rfq, quote ? '견적 입력 완료' : quoteView.received ? '회신 도착 · 미입력' : '회신 대기', action(`#procurement/${rfq.id}`, '견적요청 상세', 'secondary')) +
      information('업체 견적', [['견적요청 번호', rfq.id], ['품목·규격', `${rfq.name} / ${rfq.spec}`],
        ['요청 수량', qty(rfq.quantity, rfq.unit)], ['견적 단가', quote ? currency(quote.price) : '미입력'],
        ['견적 합계', quote ? currency(quote.price * rfq.quantity) : '—'], ['예상 납기', quote ? `${quote.days}일` : '—']]) +
      (form ? panel('회신 견적 입력', `<div class="panel-body">${form}</div>`, '', true) : '') +
      linkedDocuments([['거래처', !quoteView.prospect && `vendors/${supplier}`, quoteView.name], ['견적 이메일', `mail/${rfq.id}/${supplier}`, '발송·회신 보기']]);
  }
  return documentHead(`${rfq.id} 견적요청`, rfq, '발송 완료', back) +
    `<div class="grid">${information('요청 품목', [['품목', `${rfq.name} (${rfq.code})`], ['규격', rfq.spec],
      ['요청 수량', qty(rfq.quantity, rfq.unit)], ['요청 납기', rfq.date], ['발송 시각', recorded(rfq.created)]])}
      ${linkedDocuments([['구매요청', `procurement/${rfq.request}`, rfq.request], ['발주서', rfq.order && `procurement/${rfq.order}`, rfq.order]])}</div>` +
    panel('업체별 견적 및 발송', table(['거래처', '견적 단가', '예상 납기', '선정 결과', '견적', '이메일'], rfq.recipients.map(row => {
      const quote = quotes.find(q => q.supplier === row.supplier);
      return [row.prospect ? text(row.name) : link(`vendors/${row.supplier}`, row.name), quote ? currency(quote.price)
        : text(row.received ? '회신 도착 · 미입력' : '회신 대기'), quote ? `${quote.days}일` : '—',
        row.selected ? badge('선정') : text(rfq.order ? '미선정' : '선정 전'),
        link(`procurement/${rfq.id}/${row.supplier}`, rfq.order || rfq.transfer ? '견적 보기' : quote ? '견적 수정' : '견적 입력'),
        link(`mail/${rfq.id}/${row.supplier}`, '발송·회신 보기')];
    })), quoteEntryControls(rfq), true);
}

function mailPage(mail) {
  const reply = mail.reply;
  return header('견적 이메일', `${mail.rfq} · ${mail.name}`, action(`#mail/${mail.rfq}`, '발송·회신 목록', 'secondary')) +
    information('보낸 견적요청', [['수신 업체', mail.name], ['받는 사람', mail.email], ['발송 시각', recorded(mail.created)], ['제목', mail.subject]]) +
    panel('요청 메일 본문', `<p class="mail-body">${text(mail.body)}</p>`, '', true) +
    (reply ? information('받은 견적 회신 · 데모', [['보낸 사람', mail.email], ['회신 시각', recorded(reply.received)],
      ['제목', `Re: ${mail.subject}`], ['회신 내용', `요청하신 품목은 개당 ${currency(reply.price)}이며, 예상 납기는 ${reply.days}일입니다.`]])
      : panel('협력업체 회신', '<p class="mail-body">아직 받은 회신이 없습니다.</p>', '', true)) +
    (reply && !mail.order && !mail.transfer ? `<div class="action-group">${action(`#procurement/${mail.rfq}/${mail.supplier}`, '이 업체 견적 입력', 'primary')}</div>` : '') +
    linkedDocuments([['견적요청', `procurement/${mail.rfq}`, mail.rfq], ['구매요청', `procurement/${mail.request}`, mail.request]]);
}

function quoteTransferPage(item) {
  const labels = { registered: '업체 등록', ordered: '발주', received: '입고' };
  return header(`${item.id} ERP 견적 전달`, 'ERP 테스트 수신 기록입니다. 전달 당시의 업체별 견적을 확인할 수 있습니다.',
    action(`#procurement/${item.request}`, '구매요청 상세', 'secondary')) +
    information('전달 정보', [['견적요청', item.rfq], ['요청 수량', item.quantity], ['전달 시각', recorded(item.created)]]) +
    (item.selection_reason ? information('선정 사유', [['구매 담당자 기록', item.selection_reason]]) : '') +
    panel(item.selection_reason ? '최종 선정 견적' : '전달 당시 견적', table(['업체', '이메일', '단가', '합계', '예상 납기'], item.quotes.map(quote => [text(quote.name), text(quote.email),
      currency(quote.price), currency(quote.price * item.quantity), `${quote.days}일`])), '', true) +
    panel('ERP 후속 상태 수신', table(['종류', 'ERP 참조번호', '수신 시각'], item.erp_events.map(event => [text(labels[event.kind]), text(event.reference),
      text(recorded(event.created))]), 'ERP에서 수신한 후속 상태가 없습니다.') +
      `<div class="panel-body"><form class="form" id="erp-event-form" data-id="${item.request}">
      <label>시연 결과<select name="kind">${Object.entries(labels).map(([kind, label]) => `<option value="${kind}">${label}</option>`).join('')}</select></label>
      <label>ERP 참조번호<input name="reference" required maxlength="80" pattern="[A-Za-z0-9_\\-]+" placeholder="예: ERP-PO-0010"></label>
      <div class="form-actions">${submitButton('시연 상태 수신')}</div></form></div>`, '', true);
}

function receivingPage(data, tab) {
  const inspections = tab === 'inspect';
  const receipts = tab === 'history' || inspections;
  const overdue = tab === 'overdue';
  const outstanding = tab === 'open';
  const today = overdue ? dashboardToday() : '';
  const orders = overdue ? data.orders.filter(item => isOverdueDelivery(item, today))
    : outstanding ? data.orders.filter(item => item.delivery.accepted < item.quantity) : data.orders;
  const documents = inspections ? data.receipts.filter(item => item.inspected === null) : data.receipts;
  const tabs = `<div class="tabs" aria-label="입고 문서">
    <a href="#receipt" ${receipts ? '' : 'aria-current="page"'}>입고 예정·납품 현황</a>
    <a href="#receipt/history" ${receipts ? 'aria-current="page"' : ''}>입고 문서</a></div>`;
  return header(isBuyer() ? '납품 현황' : '현장 입고·검수', isBuyer() ? '발주별 납품 수량과 현장 검수 결과를 확인하세요.' : '도착한 자재를 발주에 연결하고 검수 결과를 기록하세요.') +
    tabs + (receipts ? listPanel(inspections ? '검수 대기 입고 문서' : '입고 문서', receiptTable(documents), '입고번호 · 발주번호 · 품목 검색')
      : listPanel(overdue ? '납기 경과 발주' : outstanding ? '납품 진행 발주' : '발주별 납품',
        orderTable(orders, 'receipt'), '발주번호 · 프로젝트 · 품목 검색'));
}

function orderPage(po, section) {
  const isReceiving = section === 'receipt';
  const back = isReceiving ? action('#receipt', '납품 목록', 'secondary') : action('#procurement/orders', '발주 목록', 'secondary');
  const entries = [['품목', `${po.name} (${po.code})`], ['규격', po.spec], ['발주 수량', qty(po.quantity, po.unit)],
    ['약속 납기', recorded(po.promised)], ['납품 창고', po.warehouse], ['발주 시각', recorded(po.created)]];
  if (isBuyer()) entries.push(['거래처', po.supplier_name], ['단가', currency(po.price)], ['발주금액', currency(po.total)]);
  const docs = [['구매요청', `${requestPage()}/${po.request}`, po.request]];
  if (isBuyer()) docs.push(['원 견적요청', `procurement/${po.rfq}`, po.rfq], ['거래처', `vendors/${po.supplier}`, po.supplier_name]);
  else docs.push(['작업지시', `production/${po.job}`, po.job], ['품목 재고', `inventory/${po.code}`, po.code]);
  const receive = !isBuyer() && po.delivery.remaining > 0 ? panel('입고 등록', `<div class="panel-body">
    <form class="form" id="new-receipt" data-id="${po.id}">
    <label>실제 도착 수량<input type="number" name="quantity" min="1" max="${po.delivery.remaining}" value="${po.delivery.remaining}" required></label>
    <p class="muted">등록한 자재는 검수 대기로 보관하고, 합격 수량을 가용재고에 반영합니다.</p>
    <div class="form-actions">${submitButton('입고 등록')}</div></form></div>`, '', true) : '';
  return documentHead(`${po.id} ${isReceiving && !isBuyer() ? '현장 입고' : '발주서'}`, po, po.delivery.status, back) +
    `<div class="grid"><div>${information('발주 내용', entries)}${linkedDocuments(docs)}</div>
      <div>${deliverySummary(po.delivery, po.quantity, po.unit)}${receive}</div></div>` +
    panel('입고·검수 이력', receiptTable(po.receipts), '', true);
}

function inspectionPage(gr) {
  const done = gr.accepted != null;
  const showForm = !isBuyer() && !done;
  const form = `<form class="form" id="inspection-form" data-id="${gr.id}" data-quantity="${gr.quantity}">
    <div class="quantity-pair"><label>합격 수량<input name="accepted" type="number" min="0" max="${gr.quantity}" value="${gr.quantity}" required></label>
    <label>불합격 수량<input name="rejected" type="number" min="0" max="${gr.quantity}" value="0" required></label></div>
    <label>불합격 사유<textarea name="reason" maxlength="300" placeholder="불합격 자재가 있으면 사유를 입력하세요"></textarea></label>
    <div class="form-actions">${submitButton('검수 확정')}</div></form>`;
  const inspection = done ? details([['합격 수량', qty(gr.accepted, gr.unit)], ['불합격 수량', qty(gr.rejected, gr.unit)],
    ['불합격 사유', gr.reason || '해당 없음'], ['검수 담당자', recorded(gr.inspector)], ['검수 시각', recorded(gr.inspected)]]) :
    showForm ? form : '<p class="muted">현장 공정 담당자의 검수를 기다리고 있습니다.</p>';
  return documentHead(`${gr.id} 입고 문서`, gr, gr.status, action('#receipt/history', '입고 문서 목록', 'secondary')) +
    `<div class="grid"><div>${information('도착 기록', [['품목', `${gr.name} (${gr.code})`], ['납품 창고', gr.warehouse],
      ['실제 도착', recorded(gr.arrived)], ['도착 수량', qty(gr.quantity, gr.unit)], ['입고 담당자', recorded(gr.receiver)]])}
      ${linkedDocuments([['원 발주서', `${isBuyer() ? 'procurement' : 'receipt'}/${gr.order}`, gr.order],
        ['구매요청', `${requestPage()}/${gr.request}`, gr.request]])}</div>
      ${panel('현장 검수', `<div class="panel-body">${inspection}</div>`)}</div>`;
}
