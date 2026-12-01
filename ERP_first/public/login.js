const accounts = document.getElementById('login-accounts');
const loginError = document.getElementById('login-error');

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
