const accounts = document.getElementById('login-accounts');
const loginError = document.getElementById('login-error');

async function loadDemoAccounts() {
  const template = document.getElementById('login-account-template');
  try {
    for (const account of await erpApi('auth/accounts')) {
      const button = template.content.firstElementChild.cloneNode(true);
      const label = demoAccountLabel(account);
      button.dataset.account = account.id;
      button.setAttribute('aria-label', label + '로 로그인');
      button.querySelector('strong').textContent = label;
      button.querySelector('small').textContent = account.department ? `${account.name} · 구매·수리 요청`
        : account.role === 'buyer' ? '거래처 조회, 견적·발주, 납품 확인' : '작업지시, 입고·검수';
      if (account.role === 'buyer') {
        button.querySelector('.login-role-icon path').setAttribute('d', 'M6 3.5h9l4 4v13H6zM14 3.5v5h5M9.5 12h6m-6 4h6');
      }
      accounts.append(button);
    }
  } catch (error) {
    loginError.textContent = error.message;
    loginError.hidden = false;
  } finally {
    accounts.setAttribute('aria-busy', 'false');
  }
}

accounts.addEventListener('click', async event => {
  const button = event.target.closest('[data-account]');
  if (!button || button.disabled) return;
  const choices = accounts.querySelectorAll('button');
  choices.forEach(choice => { choice.disabled = true; });
  accounts.setAttribute('aria-busy', 'true');
  loginError.hidden = true;
  try {
    await erpApi('auth/login', { account: button.dataset.account });
    location.replace('/');
  } catch (error) {
    loginError.textContent = error.message;
    loginError.hidden = false;
    choices.forEach(choice => { choice.disabled = false; });
    accounts.setAttribute('aria-busy', 'false');
    button.focus();
  }
});
loadDemoAccounts();
