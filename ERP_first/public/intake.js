function pendingIntakeMessage(conversation) {
  const key = `venfit-intake-pending:${currentUser.id}:${conversation}`;
  const saved = sessionStorage.getItem(key);
  return { key, saved: saved ? JSON.parse(saved) : null };
}

async function intakeTurn(message, conversation) {
  const number = message.match(/^PR-\d{4,10}$/i)?.[0].toUpperCase();
  if (number) {
    const item = await erpApi(`requests/${number}`);
    return {
      answer: `${item.id} · ${item.name} ${item.spec} ${item.quantity}개 · 현재 단계는 ${item.workflow_stage}입니다.`,
      options: ['내 요청 상태 확인'], draft: { request: item.id },
    };
  }
  if (message === '내 요청 상태 확인') {
    const { requests } = await erpApi('erp');
    if (!requests.length) return { answer: '접수한 요청이 아직 없어요.' };
    const recent = requests.slice(0, 5);
    return {
      answer: `내 요청 ${requests.length}건 중 최근 ${recent.length}건입니다.\n` +
        recent.map(item => `${item.id} · ${item.name} ${item.spec} · ${item.workflow_stage}`).join('\n'),
      options: recent.map(item => item.id),
    };
  }

  const { key, saved } = pendingIntakeMessage(conversation);
  const messageId = saved?.message === message ? saved.id : crypto.randomUUID();
  sessionStorage.setItem(key, JSON.stringify({ message, id: messageId }));
  return erpApi('intake/chat', { conversation, message_id: messageId, message }, 'POST', { notifyChanges: false });
}
