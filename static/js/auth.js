/* auth.js */
document.addEventListener('DOMContentLoaded', () => {

  // ── Password Toggle ────────────────────
  window.togglePassword = function(inputId, btn) {
    const input = document.getElementById(inputId);
    const show  = input.type === 'password';
    input.type  = show ? 'text' : 'password';
    btn.textContent = show ? '🔒' : '👁️';
  };

  // ── Password Strength ──────────────────
  window.checkStrength = function(val) {
    const fill  = document.getElementById('strength-fill');
    const label = document.getElementById('strength-label');
    if (!fill || !label) return;

    let score = 0;
    if (val.length >= 6)  score++;
    if (val.length >= 10) score++;
    if (/[A-Z]/.test(val)) score++;
    if (/[0-9]/.test(val)) score++;
    if (/[^A-Za-z0-9]/.test(val)) score++;

    const levels = [
      { label: '', color: 'transparent', w: '0%' },
      { label: 'Weak', color: '#ef4444', w: '25%' },
      { label: 'Fair', color: '#f59e0b', w: '50%' },
      { label: 'Good', color: '#3b82f6', w: '75%' },
      { label: 'Strong', color: '#22c55e', w: '90%' },
      { label: 'Very Strong ✓', color: '#22c55e', w: '100%' }
    ];
    const lvl = levels[Math.min(score, 5)];
    fill.style.width      = lvl.w;
    fill.style.background = lvl.color;
    label.textContent     = lvl.label;
    label.style.color     = lvl.color;
  };

  // ── Confirm Password Match ─────────────
  const confirmInput = document.getElementById('confirm-input');
  const passInput    = document.getElementById('password-input');
  const matchMsg     = document.getElementById('match-msg');

  if (confirmInput && passInput) {
    confirmInput.addEventListener('input', () => {
      if (!matchMsg) return;
      const match = confirmInput.value === passInput.value;
      matchMsg.classList.remove('hidden', 'ok', 'err');
      matchMsg.classList.add(match ? 'ok' : 'err');
      matchMsg.textContent = match ? '✓ Passwords match' : '✗ Passwords do not match';
    });
  }

  // ── Form submit feedback ───────────────
  const loginForm = document.getElementById('login-form');
  if (loginForm) {
    loginForm.addEventListener('submit', () => {
      const btn = document.getElementById('login-btn-text');
      if (btn) btn.innerHTML = '<span class="inline-block animate-spin mr-2">⏳</span> Signing in...';
      document.getElementById('login-btn').disabled = true;
    });
  }

  const signupForm = document.getElementById('signup-form');
  if (signupForm) {
    signupForm.addEventListener('submit', (e) => {
      // Prevent submit if passwords don't match
      if (passInput && confirmInput && passInput.value !== confirmInput.value) {
        e.preventDefault();
        if (matchMsg) {
          matchMsg.classList.remove('hidden', 'ok');
          matchMsg.classList.add('err');
          matchMsg.textContent = '✗ Passwords do not match';
        }
        return;
      }
      const btn = document.getElementById('signup-btn-text');
      if (btn) btn.innerHTML = '<span class="inline-block animate-spin mr-2">⏳</span> Creating account...';
      document.getElementById('signup-btn').disabled = true;
    });
  }

});
