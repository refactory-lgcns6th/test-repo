function intakeDate(value) {
  const urgent = /\bASAP\b|긴급|당장|오늘/i.test(value);
  const date = urgent ? new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul' }).format(new Date())
    : value.match(/\b\d{4}-\d{2}-\d{2}\b/)?.[0];
  if (!date || Number.isNaN(Date.parse(date)) || new Date(date).toISOString().slice(0, 10) !== date) return null;
  return { date, urgent };
}

async function intakeTurn(message, previous) {
  const draft = { ...previous };
  function reply(answer, options = []) { return { answer, options, draft }; }
  if (!draft.step || draft.step === 'done') {
    const normalized = message.replaceAll('벨브', '밸브').replace(/\s/g, '').toLowerCase();
    const { jobs } = await erpApi('erp');
    const matches = jobs.filter(job => normalized.includes(job.name.replace(/\s/g, '').toLowerCase()));
    if (!matches.length) return reply('구매하거나 수리할 ERP 품목명을 알려 주세요. 예를 들어 버터플라이 밸브라고 말씀하시면 돼요.', ['버터플라이 밸브 구매 요청', '버터플라이 밸브 수리 가능 여부 문의']);
    draft.kind = /수리/.test(message) ? 'repair' : 'purchase';
    draft.reason = message.slice(0, 300);
    draft.items = matches.map(({ id, name, spec }) => ({ id, name, spec }));
    const identified = draft.items.length === 1 ? draft.items[0] : draft.items.find(item => normalized.includes(item.spec.toLowerCase()));
    if (identified) {
      draft.item = identified;
      draft.step = 'quantity';
      return reply(`${identified.name} ${identified.spec}의 필요 수량과 희망 일정을 알려 주세요.`, ['2개 ASAP으로 필요해']);
    }
    draft.step = 'spec';
    return reply(`${matches[0].name}는 ${draft.items.map(item => item.spec).join(', ')} 규격이 있어요. 어떤 규격인가요?`, draft.items.map(item => item.spec));
  }
  if (draft.step === 'spec') {
    const item = draft.items.find(item => item.spec.toLowerCase() === message.toLowerCase().replace(/^DN\s+/i, 'DN'));
    if (!item) return reply('요청할 규격을 골라 주세요.', draft.items.map(item => item.spec));
    draft.item = item;
    draft.step = 'quantity';
    return reply(`${item.spec}로 확인했어요. 몇 개가 필요하세요? 희망 일정도 같이 알려주셔도 돼요.`, ['2개 ASAP으로 필요해']);
  }
  if (draft.step === 'quantity' || draft.step === 'date') {
    if (draft.step === 'quantity') {
      const quantity = Number(message.match(/(?:^|\s)(\d{1,6})\s*(?:개|$)/)?.[1]);
      if (!quantity || quantity > 100000) return reply('수량을 숫자로 입력해 주세요. 예를 들어 2개라고 말씀하시면 돼요.', ['2개 ASAP으로 필요해']);
      draft.quantity = quantity;
    }
    const schedule = intakeDate(message);
    if (!schedule) {
      draft.step = 'date';
      return reply('언제까지 필요하세요? 날짜는 YYYY-MM-DD로 입력해 주세요.', ['ASAP']);
    }
    Object.assign(draft, schedule, { step: 'confirm' });
    return reply(`${draft.item.name} ${draft.item.spec} ${draft.quantity}개 · ${draft.urgent ? 'ASAP' : draft.date} · ${draft.kind === 'repair' ? '수리 가능 여부' : '구매'} 요청으로 접수할까요?`, ['요청 등록', '다시 입력']);
  }
  if (/다시|취소/.test(message)) return { answer: '어떤 품목을 요청할까요?', options: ['버터플라이 밸브 구매 요청', '버터플라이 밸브 수리 가능 여부 문의'], draft: {} };
  if (!/등록|접수|확인|네/.test(message)) return reply('내용을 확인한 뒤 요청 등록 또는 다시 입력을 선택해 주세요.', ['요청 등록', '다시 입력']);
  const record = await erpApi('requests', { job: draft.item.id, quantity: draft.quantity, date: draft.date,
    urgent: draft.urgent, kind: draft.kind, reason: draft.reason });
  draft.step = 'done';
  draft.request = record.id;
  return reply(`${record.id} 요청을 접수했어요. ${record.sourcing?.notified ? '신규 후보를 확인하고 구매 담당자에게 시연 알림을 남겼어요.' : '거래처 현황을 구매 담당자가 확인할 수 있어요.'}`);
}
