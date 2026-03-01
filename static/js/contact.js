/* contact.js */
document.addEventListener('DOMContentLoaded', () => {

  // ── FAQ Accordion ──────────────────────
  window.toggleFaq = function(header) {
    const body = header.nextElementSibling;
    const icon = header.querySelector('.accordion-icon');
    body.classList.toggle('open');
    icon.classList.toggle('open');
  };

  // ── Form validation / UX ───────────────
  const form   = document.getElementById('contact-form');
  const btn    = document.getElementById('submit-btn');
  const btnTxt = document.getElementById('btn-text');

  if (form) {
    form.addEventListener('submit', (e) => {
      btnTxt.innerHTML = '<span class="inline-block animate-spin mr-2">⏳</span> Sending...';
      btn.disabled = true;
    });
  }

});
