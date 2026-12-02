const erpChanges = new BroadcastChannel('venfit-erp-changes');
const erpWindow = sessionStorage.getItem('erp-window') || crypto.randomUUID().replaceAll('-', '');
sessionStorage.setItem('erp-window', erpWindow);

async function erpApi(path, data, method = 'POST', { notifyChanges = true, signal } = {}) {
  const options = { headers: { 'X-ERP-Window': erpWindow }, signal };
  if (data !== undefined) {
    options.method = method;
    options.headers['Content-Type'] = data instanceof File ? 'application/pdf' : 'application/json';
    options.body = data instanceof File ? data : JSON.stringify(data);
  }
  let response;
  try {
    response = await fetch(`/api/${path}`, options);
  } catch {
    if (signal?.aborted) throw new Error('응답 시간이 초과됐어요. 다시 시도해 주세요.');
    throw new Error('ERP 서버에 연결할 수 없습니다. 서버를 실행한 뒤 다시 시도해 주세요.');
  }
  const result = await response.json();
  if (response.status === 401 && location.pathname !== '/login.html') {
    window.top.location.replace('/login.html');
  }
  if (!response.ok) throw new Error(result.error || 'ERP 요청을 처리하지 못했습니다.');
  if (notifyChanges && data !== undefined && !path.startsWith('auth/')) erpChanges.postMessage('changed');
  return result;
}

function demoAccountLabel(account) {
  if (account.department) return account.department.replace(/팀$/, '') + ' 담당자';
  return account.name;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[character]));
}
