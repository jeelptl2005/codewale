/* codes.js */
document.addEventListener('DOMContentLoaded', () => {
  let allCodes   = {};
  let activeLang = 'python';
  let viewMode   = 'samples';  // 'samples' | 'practice'

  fetch('/api/codes')
    .then(r => r.json())
    .then(data => {
      allCodes = data;
      renderLangList();
      renderContent();
    });

  // ── View Toggle ──────────────────────────
  document.getElementById('view-samples').addEventListener('click', () => {
    viewMode = 'samples';
    document.getElementById('view-samples').classList.add('active');
    document.getElementById('view-practice').classList.remove('active');
    renderContent();
  });
  document.getElementById('view-practice').addEventListener('click', () => {
    viewMode = 'practice';
    document.getElementById('view-practice').classList.add('active');
    document.getElementById('view-samples').classList.remove('active');
    renderContent();
  });

  // ── Search ───────────────────────────────
  document.getElementById('code-search').addEventListener('input', e => {
    const q = e.target.value.toLowerCase();
    document.querySelectorAll('.lang-btn').forEach(btn => {
      btn.style.display = btn.dataset.lang.includes(q) ? '' : 'none';
    });
  });

  // ── Language List ────────────────────────
  function renderLangList() {
    const list = document.getElementById('lang-list');
    const langs = Object.keys(allCodes);
    list.innerHTML = langs.map(key => {
      const lang = allCodes[key];
      const name = key.charAt(0).toUpperCase() + key.slice(1).replace('cpp','C++').replace('sql','SQL');
      return `
        <button class="lang-btn ${key === activeLang ? 'active' : ''}" data-lang="${key.toLowerCase()}" onclick="selectLang('${key}')">
          <span class="lang-emoji">${lang.icon}</span>
          <span>${name === 'Cpp' ? 'C++' : name === 'Sql' ? 'SQL' : name}</span>
          <span class="ml-auto text-xs opacity-40">${lang.samples.length}</span>
        </button>
      `;
    }).join('');
  }

  window.selectLang = function(key) {
    activeLang = key;
    document.querySelectorAll('.lang-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.lang === key);
    });
    renderContent();
  };

  // ── Render Content ───────────────────────
  function renderContent() {
    const container = document.getElementById('code-content');
    const lang = allCodes[activeLang];
    if (!lang) return;

    const langName = activeLang.charAt(0).toUpperCase() + activeLang.slice(1);
    const displayName = activeLang === 'cpp' ? 'C++' : activeLang === 'sql' ? 'SQL' : langName;

    if (viewMode === 'samples') {
      renderSamples(container, lang, displayName);
    } else {
      renderPractice(container, lang, displayName);
    }
  }

  // ── Samples View ─────────────────────────
  function renderSamples(container, lang, name) {
    let activeTab = 0;

    container.innerHTML = `
      <div class="reveal visible">
        <!-- Header -->
        <div class="flex items-center gap-4 mb-8">
          <div class="w-14 h-14 rounded-2xl flex items-center justify-center text-3xl" style="background:${lang.color}20">
            ${lang.icon}
          </div>
          <div>
            <h2 class="text-2xl font-black">${name} <span class="gradient-text">Code Samples</span></h2>
            <p class="text-sm opacity-50">${lang.samples.length} snippets available</p>
          </div>
        </div>

        <!-- Sample Tabs -->
        <div class="sample-tabs-wrapper mb-6">
          <div class="sample-tabs" id="sample-tabs">
            ${lang.samples.map((s, i) => `
              <button class="code-tab ${i === 0 ? 'active' : ''}" onclick="showSample(${i})">${s.title}</button>
            `).join('')}
          </div>
        </div>

        <!-- Code Display -->
        <div id="sample-display">
          ${renderCodeBlock(lang.samples[0], lang, name)}
        </div>
      </div>
    `;

    window.showSample = function(idx) {
      document.querySelectorAll('.code-tab').forEach((t, i) => t.classList.toggle('active', i === idx));
      document.getElementById('sample-display').innerHTML = renderCodeBlock(lang.samples[idx], lang, name);
    };
  }

  function renderCodeBlock(sample, lang, name) {
    const escaped = escapeHtml(sample.code);
    return `
      <div class="code-block shadow-xl mb-6">
        <div class="code-header">
          <div class="code-dots">
            <span class="dot-red"></span>
            <span class="dot-yellow"></span>
            <span class="dot-green"></span>
          </div>
          <span class="text-xs font-mono opacity-60">${sample.title}</span>
          <button class="copy-btn" onclick="copyCode(this)">📋 Copy</button>
        </div>
        <div class="code-body">
          <pre><code>${escaped}</code></pre>
        </div>
      </div>
    `;
  }

  // ── Practice View ─────────────────────────
  function renderPractice(container, lang, name) {
    const problems = lang.practice || [];

    if (problems.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <div class="icon">🏗️</div>
          <h3 class="text-xl font-bold mb-2">Coming Soon</h3>
          <p class="opacity-60">Practice problems for ${name} are being added.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = `
      <div class="reveal visible">
        <div class="flex items-center gap-4 mb-8">
          <div class="w-14 h-14 rounded-2xl flex items-center justify-center text-3xl" style="background:${lang.color}20">${lang.icon}</div>
          <div>
            <h2 class="text-2xl font-black">${name} <span class="gradient-text">Practice</span></h2>
            <p class="text-sm opacity-50">${problems.length} problems · Sorted by difficulty</p>
          </div>
        </div>

        <div class="grid sm:grid-cols-2 gap-5" id="practice-grid">
          ${problems.map(p => `
            <div class="practice-card" onclick="openPractice(${JSON.stringify(p).replace(/"/g, '&quot;')})">
              <div class="flex items-start justify-between mb-3">
                <span class="text-3xl">${getProblemEmoji(p.difficulty)}</span>
                <span class="badge difficulty-${p.difficulty.toLowerCase()}">${p.difficulty}</span>
              </div>
              <h3 class="font-bold text-base mb-2">#${p.id} — ${p.title}</h3>
              <p class="text-sm opacity-60 line-clamp-2 mb-4">${p.desc}</p>
              <button class="btn-primary text-xs py-2 px-4 w-full">Solve Challenge →</button>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  }

  function getProblemEmoji(diff) {
    return diff === 'Easy' ? '🟢' : diff === 'Medium' ? '🟡' : '🔴';
  }

  // ── Practice Modal ───────────────────────
  window.openPractice = function(problem) {
    const content = document.getElementById('practice-modal-content');
    content.innerHTML = `
      <div class="mb-6 pb-6 border-b border-white/10 flex items-center gap-4">
        <span class="text-4xl">${getProblemEmoji(problem.difficulty)}</span>
        <div>
          <span class="badge difficulty-${problem.difficulty.toLowerCase()} mb-1">${problem.difficulty}</span>
          <h2 class="text-xl font-black">${problem.title}</h2>
        </div>
      </div>

      <h4 class="font-bold mb-3">📝 Problem Statement</h4>
      <div class="practice-body">${problem.desc}</div>

      <div class="mb-6">
        <button onclick="toggleHint()" class="btn-ghost text-sm flex items-center gap-2">
          💡 Show Hint
        </button>
        <div id="hint-box" class="hint-box mt-3">
          <p class="text-sm font-medium text-yellow-400">💡 Hint</p>
          <p class="text-sm opacity-80 mt-1">${problem.hint}</p>
        </div>
      </div>

      <h4 class="font-bold mb-3">✏️ Your Solution</h4>
      <textarea
        id="solution-area"
        class="form-input font-mono text-sm"
        style="min-height:180px; font-family:'JetBrains Mono',monospace;"
        placeholder="// Write your solution here..."
      ></textarea>

      <div class="flex gap-3 mt-6 flex-wrap">
        <button onclick="runSolution()" class="btn-primary text-sm">▶ Test Solution</button>
        <button onclick="closePracticeModal()" class="btn-ghost text-sm">Cancel</button>
      </div>

      <div id="solution-output" class="mt-4 hidden practice-body text-green-400"></div>
    `;

    document.getElementById('practice-modal').classList.add('active');
    document.body.style.overflow = 'hidden';
  };

  window.toggleHint = function() {
    const box = document.getElementById('hint-box');
    box.classList.toggle('visible');
  };

  window.runSolution = function() {
    const code = document.getElementById('solution-area').value.trim();
    const out  = document.getElementById('solution-output');
    out.classList.remove('hidden');
    if (!code) {
      out.textContent = '⚠️ Please write your solution first.';
      out.className = 'mt-4 practice-body text-yellow-400';
      return;
    }
    out.className = 'mt-4 practice-body text-green-400';
    out.innerHTML = `✅ Solution submitted! Keep practicing and verify your logic manually.\n\n📌 Note: Code execution is not available in this browser environment.\nCopy your code to an online IDE like Replit, CodePen, or your local machine to run it.`;
  };

  window.closePracticeModal = function() {
    document.getElementById('practice-modal').classList.remove('active');
    document.body.style.overflow = '';
  };
  document.getElementById('practice-modal').addEventListener('click', e => {
    if (e.target === e.currentTarget) window.closePracticeModal();
  });

  // ── Helpers ──────────────────────────────
  function escapeHtml(str) {
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

});
