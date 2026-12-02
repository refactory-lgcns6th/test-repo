// The trusted ERP link supplies its per-window session through copied sessionStorage.
window.opener = null;

const mailbox = document.getElementById('mailbox');
const mailboxMessages = document.getElementById('mailbox-messages');
const mailboxDetail = document.getElementById('mailbox-detail');
const mailboxStatus = document.getElementById('mailbox-status');
const clearMailboxFilter = document.getElementById('mailbox-clear-filter');
const mailboxFolders = [...document.querySelectorAll('[data-folder]')];
const rfqFilter = new URLSearchParams(location.search).get('rfq');
const mailCurrency = new Intl.NumberFormat('ko-KR', { style: 'currency', currency: 'KRW' });
const mailDate = new Intl.DateTimeFormat('ko-KR', { dateStyle: 'short', timeStyle: 'short' });
let folder = location.hash === '#sent' ? 'sent' : 'inbox';
let activeMessage;
let messages = { inbox: [], sent: [] };
let mailSignature;
let loadingMailbox = false;
let reloadMailbox = false;
let receivingReply = false;

clearMailboxFilter.hidden = !rfqFilter;

function mailboxMessageKey(row) {
  return `${row.rfq}/${row.supplier}/${row.message_kind}/${row.round}`;
}

function mailTime(value) {
  const timestamp = new Date(value.replace(' ', 'T') + 'Z');
  return Number.isNaN(timestamp.valueOf()) ? value : mailDate.format(timestamp);
}

function mailSubject(row) {
  return folder === 'inbox' ? `Re: ${row.subject}` : row.subject;
}

function mailboxNotice(message, error = false) {
  mailboxStatus.textContent = message;
  mailboxStatus.classList.toggle('error', error);
}

function renderMailbox() {
  const incoming = folder === 'inbox';
  const rows = messages[folder];
  const selected = rows.find(row => mailboxMessageKey(row) === activeMessage) || rows[0];
  activeMessage = selected ? mailboxMessageKey(selected) : undefined;
  clearMailboxFilter.href = `/mail.html#${folder}`;
  mailboxFolders.forEach(button => {
    const key = button.dataset.folder;
    button.textContent = `${key === 'inbox' ? '받은 메일' : '보낸 메일'} ${messages[key].length}`;
    button.setAttribute('aria-pressed', String(key === folder));
  });
  const empty = incoming ? '받은 회신이 없습니다.' : '보낸 견적요청이 없습니다.';
  mailboxMessages.innerHTML = rows.length ? rows.map(row => {
    const key = mailboxMessageKey(row);
    return `<button class="mailbox-message" type="button" data-message="${escapeHtml(key)}"${key === activeMessage ? ' aria-current="true"' : ''}>
      <span><strong>${escapeHtml(row.name)}</strong> · ${escapeHtml(row.rfq)}</span>
      <span>${escapeHtml(mailSubject(row))}</span>
      <span class="muted">${escapeHtml(mailTime(incoming ? row.received : row.created))}</span>
    </button>`;
  }).join('') : `<p class="empty">${empty}</p>`;
  if (!selected) {
    mailboxDetail.innerHTML = `<p class="empty">${incoming ? '보낸 메일에서 더미 회신을 받을 수 있습니다.' : 'ERP 구매·조달이나 벤핏 Work에서 견적요청을 보내세요.'}</p>`;
    return;
  }
  const { name, email, created, received, rfq, request, body, price, days, can_receive: canReceive } = selected;
  const revision = selected.message_kind === 'negotiation';
  const detailText = incoming ? `${revision ? '수정 견적' : '요청하신 품목'}의 단가는 ${mailCurrency.format(price)}이며, 예상 납기는 ${days}일입니다.` : body;
  mailboxDetail.innerHTML = `<header class="panel-head"><h2>${escapeHtml(mailSubject(selected))}</h2>
      ${incoming ? '<span class="badge">회신 도착</span>' : received ? '<span class="badge">회신 도착</span>' : '<span class="badge wait">발송 기록</span>'}</header>
    <div class="panel-body"><dl class="details">
      <div><dt>${incoming ? '보낸 사람' : '받는 사람'}</dt><dd>${escapeHtml(name)} &lt;${escapeHtml(email)}&gt;</dd></div>
      <div><dt>${incoming ? '수신 시각' : '발송 시각'}</dt><dd>${escapeHtml(mailTime(incoming ? received : created))}</dd></div>
      <div><dt>구매요청</dt><dd><a href="/#procurement/${encodeURIComponent(request)}">${escapeHtml(request)}</a></dd></div>
      <div><dt>견적요청</dt><dd><a href="/#procurement/${encodeURIComponent(rfq)}">${escapeHtml(rfq)}</a></dd></div>
    </dl></div>
    <p class="mail-body">${escapeHtml(detailText)}</p>
    ${!incoming && canReceive ? `<div class="manage"><button type="button" class="button primary" data-receive="${escapeHtml(request)}"${receivingReply ? ' disabled' : ''}>${revision ? '수정 견적 회신 받기' : '더미 회신 받기'}</button></div>` : ''}`;
}

async function loadMailbox() {
  if (loadingMailbox) {
    reloadMailbox = true;
    return;
  }
  loadingMailbox = true;
  try {
    const { sent, received } = await erpApi('demo/mailbox');
    const scoped = rows => rows.filter(row => !rfqFilter || row.rfq === rfqFilter);
    const next = { inbox: scoped(received), sent: scoped(sent) };
    const signature = JSON.stringify(next);
    if (mailSignature === undefined) mailboxNotice('');
    if (signature !== mailSignature) {
      mailSignature = signature;
      messages = next;
      renderMailbox();
    }
  } catch (error) {
    mailSignature = undefined;
    messages = { inbox: [], sent: [] };
    mailboxMessages.replaceChildren();
    mailboxDetail.replaceChildren();
    mailboxNotice(error.message, true);
  } finally {
    mailbox.setAttribute('aria-busy', 'false');
    loadingMailbox = false;
    if (reloadMailbox) {
      reloadMailbox = false;
      loadMailbox();
    }
  }
}

function selectFolder(nextFolder) {
  folder = nextFolder;
  history.replaceState(null, '', `#${folder}`);
  if (mailSignature !== undefined) renderMailbox();
}

mailbox.addEventListener('click', async event => {
  const folderButton = event.target.closest('[data-folder]');
  if (folderButton) {
    selectFolder(folderButton.dataset.folder);
    return;
  }
  const messageButton = event.target.closest('[data-message]');
  if (messageButton) {
    const index = [...mailboxMessages.children].indexOf(messageButton);
    activeMessage = messageButton.dataset.message;
    renderMailbox();
    mailboxMessages.children[index].focus({ preventScroll: true });
    return;
  }
  const receiveButton = event.target.closest('[data-receive]');
  if (!receiveButton || receivingReply) return;
  receivingReply = true;
  receiveButton.disabled = true;
  try {
    const message = messages.sent.find(row => mailboxMessageKey(row) === activeMessage);
    const revision = message.message_kind === 'negotiation';
    const reply = await erpApi(`requests/${encodeURIComponent(receiveButton.dataset.receive)}/approvals`, {
      key: crypto.randomUUID(), action: revision ? 'demo_receive_revision' : 'demo_receive_replies',
      details: revision ? { supplier: message.supplier, round: message.round } : {},
    });
    const count = reply.data.received;
    await loadMailbox();
    selectFolder('inbox');
    mailboxNotice(count ? `더미 회신 ${count}건이 도착했습니다.` : '새로 도착한 회신이 없습니다.');
    mailboxFolders[0].focus();
  } catch (error) {
    mailboxNotice(error.message, true);
  } finally {
    receivingReply = false;
    receiveButton.disabled = false;
    const currentReceiveButton = mailboxDetail.querySelector('[data-receive]');
    if (currentReceiveButton) currentReceiveButton.disabled = false;
  }
});

erpChanges.addEventListener('message', event => {
  if (event.data === 'changed') loadMailbox();
});
window.addEventListener('focus', loadMailbox);
loadMailbox();
