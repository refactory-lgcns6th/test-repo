const chatClock = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', hour: 'numeric', minute: '2-digit',
});
const chatDateAndTime = new Intl.DateTimeFormat('ko-KR', {
  timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short',
});

function chatTimestamp(sentAt) {
  if (!Number.isFinite(sentAt)) return null;
  const date = new Date(sentAt);
  if (Number.isNaN(date.getTime())) return null;
  const time = document.createElement('time');
  time.className = 'chat-timestamp';
  time.dateTime = date.toISOString();
  time.title = chatDateAndTime.format(date);
  time.textContent = chatClock.format(date);
  return time;
}

function createChatHistory(account, mode) {
  const prefix = `venfit-conversations:v1:${account}:${mode}:`;
  const memory = new Map();

  function get(id) {
    if (!id) return null;
    if (memory.has(id)) return memory.get(id);
    try {
      const record = JSON.parse(localStorage.getItem(prefix + id));
      if (record?.id === id && Array.isArray(record.messages) && typeof record.title === 'string' &&
          record.messages.every(message => ['user', 'assistant'].includes(message?.role) && typeof message.text === 'string')) {
        return record;
      }
    } catch {
      // A blocked or malformed record should not prevent the chat from opening.
    }
    return null;
  }

  function save(record) {
    const next = { ...record, updated: Date.now() };
    try {
      localStorage.setItem(prefix + next.id, JSON.stringify(next));
      memory.delete(next.id);
    } catch {
      memory.set(next.id, next);
    }
    return next;
  }

  function remove(id) {
    try {
      localStorage.removeItem(prefix + id);
    } catch {
      return memory.delete(id);
    }
    memory.delete(id);
    return true;
  }

  function list() {
    const ids = new Set(memory.keys());
    try {
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key?.startsWith(prefix)) ids.add(key.slice(prefix.length));
      }
    } catch {
      // Keep rendering the records available in this window.
    }
    return Array.from(ids, get).filter(Boolean).sort((a, b) => b.updated - a.updated);
  }

  return { get, save, remove, list, ownsKey: key => key?.startsWith(prefix) };
}
