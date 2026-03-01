/* materials.js
   ROOT CAUSE FIX: Code examples contain <, >, " characters that
   break HTML attributes when JSON is inlined in onclick="...".
   Solution: store all lang data in window._langStore and pass
   only a safe key string to openLangModal().
*/

window._langStore = {};   // global safe store

document.addEventListener('DOMContentLoaded', () => {

  let allMaterials  = { frontend: [], backend: [] };
  let currentFilter = 'all';
  let currentSearch = '';
  let currentDept   = 'B.Tech';
  let currentCourse = null;   // null = show all courses
  let showAllLangs  = false;  // for "Show More" toggle
  const LANG_PREVIEW_COUNT = 6;

  // Safe key helper
  function langKey(name) {
    return name.toLowerCase().replace(/[^a-z0-9]/g, '_');
  }

  // ── Fetch language data ───────────────────
  fetch('/api/materials')
    .then(r => r.json())
    .then(data => {
      console.log('Materials loaded:', data);
      allMaterials = data;
      // Store every language in the global store keyed by safe name
      const all = [
        ...data.frontend.map(l => ({ ...l, cat: 'frontend' })),
        ...data.backend.map(l  => ({ ...l, cat: 'backend'  }))
      ];
      all.forEach(lang => {
        // Add detailed topics for each language
        lang.topics_detailed = [
          { 
            id: 'intro', 
            title: 'Introduction', 
            content: `<div class="prose" style="color:#2d3748;">
              <p class="text-lg mb-4" style="color:#2d3748;">${lang.desc}</p>
              <p style="color:#4a5568;">Level: ${lang.level}</p>
            </div>` 
          },
          { 
            id: 'syntax', 
            title: 'Basic Syntax', 
            content: `<pre style="background:#1e1e2e; color:#e2e8f0; padding:15px; border-radius:8px; overflow-x:auto;"><code>// Basic ${lang.name} syntax example\n// Will be loaded from server</code></pre>` 
          },
          { 
            id: 'examples', 
            title: 'Code Examples', 
            content: `<pre style="background:#1e1e2e; color:#e2e8f0; padding:15px; border-radius:8px; overflow-x:auto;"><code>// Example 1: Hello World\n// Example 2: Variables\n// Example 3: Functions</code></pre>` 
          },
          { 
            id: 'topics', 
            title: 'Key Topics', 
            content: `<ul style="color:#4a5568; list-style-type: disc; padding-left: 20px;">${(lang.topics || []).map(t => `<li style="margin-bottom:5px;">${t}</li>`).join('')}</ul>` 
          }
        ];
        window._langStore[langKey(lang.name)] = lang;
      });
      renderLanguages();
    })
    .catch(err => {
      console.error('Error loading materials:', err);
      showToast('Error', 'Failed to load materials. Please refresh the page.', 'error');
      document.getElementById('lang-grid').innerHTML =
        '<div class="col-span-full text-center py-10"><div class="text-4xl mb-4">❌</div><p class="opacity-60">Failed to load materials. Please refresh.</p><button onclick="location.reload()" class="btn-primary mt-4">Refresh Page</button></div>';
    });

  // ── Fetch university materials ────────────
  fetch('/api/university-materials')
    .then(r => r.json())
    .then(renderUniversity)
    .catch(err => {
      console.error('University materials error:', err);
      document.getElementById('semester-container').innerHTML = 
        '<div class="text-center py-6"><div class="text-4xl mb-4">📚</div><p class="opacity-60">Failed to load university materials.</p></div>';
    });

  // ── Filter Tabs ──────────────────────────
  document.querySelectorAll('.filter-tab[data-filter]').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.filter-tab[data-filter]').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentFilter = btn.dataset.filter;
      renderLanguages();
      showToast('Filter Applied', `Showing ${currentFilter === 'all' ? 'all' : currentFilter} languages`, 'info', 2000);
    });
  });

  // ── Department Tabs ──────────────────────
  // Create department tabs dynamically based on available data
  function initDepartmentTabs(data) {
    const deptContainer = document.querySelector('.flex.gap-3.mb-8.flex-wrap.reveal');
    if (!deptContainer) return;
    
    const departments = data.parul_university?.departments || {};
    const deptNames = Object.keys(departments);
    
    if (deptNames.length > 0) {
      deptContainer.innerHTML = deptNames.map(dept => 
        `<button class="filter-tab ${dept === currentDept ? 'active' : ''}" data-dept="${dept}">${dept}</button>`
      ).join('');
      
      document.querySelectorAll('.filter-tab[data-dept]').forEach(btn => {
        btn.addEventListener('click', () => {
          document.querySelectorAll('.filter-tab[data-dept]').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          currentDept   = btn.dataset.dept;
          currentCourse = null;
          fetch('/api/university-materials')
            .then(r => r.json())
            .then(renderUniversity);
          showToast('Department Changed', `Showing ${currentDept} materials`, 'info', 2000);
        });
      });
    }
  }

  // ── Search ───────────────────────────────
  const searchInput = document.getElementById('search-input');
  if (searchInput) {
    let searchTimeout;
    searchInput.addEventListener('input', e => {
      clearTimeout(searchTimeout);
      searchTimeout = setTimeout(() => {
        currentSearch = e.target.value.toLowerCase().trim();
        renderLanguages();
        if (currentSearch) {
          showToast('Searching', `Results for "${currentSearch}"`, 'info', 2000);
        }
      }, 500);
    });
  }

  // ── Render Language Cards ─────────────────
  function renderLanguages() {
    const grid    = document.getElementById('lang-grid');
    const empty   = document.getElementById('empty-state');
    const countEl = document.getElementById('results-count');

    if (!grid) return;

    let items = [];
    if (currentFilter === 'all' || currentFilter === 'frontend')
      items = items.concat(allMaterials.frontend.map(l => ({ ...l, cat: 'frontend' })));
    if (currentFilter === 'all' || currentFilter === 'backend')
      items = items.concat(allMaterials.backend.map(l  => ({ ...l, cat: 'backend'  })));

    if (currentSearch) {
      items = items.filter(l =>
        l.name.toLowerCase().includes(currentSearch) ||
        l.desc.toLowerCase().includes(currentSearch) ||
        (l.topics || []).some(t => t.toLowerCase().includes(currentSearch))
      );
    }

    if (countEl) countEl.textContent = items.length + ' language' + (items.length !== 1 ? 's' : '') + ' found';

    if (items.length === 0) {
      grid.innerHTML = '';
      if (empty) empty.classList.remove('hidden');
      var existingMore = document.getElementById('show-more-btn-wrap');
      if (existingMore) existingMore.remove();
      return;
    }
    if (empty) empty.classList.add('hidden');

    // Determine which items to show
    var displayItems = showAllLangs ? items : items.slice(0, LANG_PREVIEW_COUNT);

    grid.innerHTML = displayItems.map(function(lang, i) {
      var key = lang.key || langKey(lang.name);
      var topicHtml = (lang.topics || []).slice(0, 3).map(t => 
        '<span class="topic-chip" style="background:rgba(99,102,241,0.1); color:#6366f1; padding:4px 8px; border-radius:12px; font-size:0.75rem; margin-right:4px; display:inline-block;">' + t + '</span>'
      ).join('');
      
      if (lang.topics && lang.topics.length > 3) {
        topicHtml += '<span class="topic-chip" style="background:rgba(99,102,241,0.1); color:#6366f1; padding:4px 8px; border-radius:12px; font-size:0.75rem;">+' + (lang.topics.length - 3) + '</span>';
      }
      
      // Level badge color
      let levelColor = '#22c55e'; // Beginner
      if (lang.level === 'Intermediate') levelColor = '#f59e0b';
      if (lang.level === 'Advanced') levelColor = '#ef4444';
      
      return '<div class="lang-card reveal" style="transition-delay:' + (i * 50) + 'ms; background:white; border:1px solid rgba(99,102,241,0.2); border-radius:18px; padding:22px; cursor:pointer;" data-langkey="' + key + '" onclick="checkAuthAndOpenLanguage(\'' + key + '\')">' +
        '<span class="lang-icon" style="font-size:2.5rem; margin-bottom:12px; display:block;">' + lang.icon + '</span>' +
        '<span class="level-badge" style="display:inline-block; padding:4px 8px; border-radius:12px; font-size:0.7rem; font-weight:600; margin-bottom:8px; background:' + levelColor + '20; color:' + levelColor + ';">' + lang.level + '</span>' +
        '<h3 class="font-bold text-base mb-1" style="color:#1a1a2e;">' + lang.name + '</h3>' +
        '<p class="text-xs leading-relaxed mb-3 line-clamp-2" style="color:#64748b;">' + lang.desc + '</p>' +
        '<div class="topics-list" style="margin-bottom:12px;">' + topicHtml + '</div>' +
        '<div class="mt-4 flex items-center justify-between">' +
          '<span class="text-xs font-mono" style="color:#94a3b8;">' + lang.cat + '</span>' +
          '<span class="text-xs font-semibold" style="color:#6366f1;">Learn Now →</span>' +
        '</div>' +
      '</div>';
    }).join('');

    // Add animation for new cards
    document.querySelectorAll('.lang-card.reveal').forEach(function(el, index) {
      setTimeout(function() { 
        el.classList.add('visible'); 
      }, index * 50);
    });

    // Show More / Show Less button
    var existingMore = document.getElementById('show-more-btn-wrap');
    if (existingMore) existingMore.remove();

    if (items.length > LANG_PREVIEW_COUNT) {
      var wrap = document.createElement('div');
      wrap.id = 'show-more-btn-wrap';
      wrap.className = 'col-span-full flex justify-center mt-4 mb-2';
      wrap.style = 'grid-column: 1 / -1;';
      var btn = document.createElement('button');
      btn.className = 'btn-secondary px-8 py-3 text-sm font-semibold rounded-xl flex items-center gap-2';
      btn.innerHTML = showAllLangs
        ? '⬆️ Show Less'
        : '🔽 Show All ' + items.length + ' Languages';
      btn.addEventListener('click', function() {
        showAllLangs = !showAllLangs;
        renderLanguages();
        showToast(showAllLangs ? 'Showing All' : 'Showing Top ' + LANG_PREVIEW_COUNT, 
                 showAllLangs ? 'All languages displayed' : 'Showing ' + LANG_PREVIEW_COUNT + ' languages', 
                 'info', 2000);
      });
      // Insert after the grid
      grid.parentNode.insertBefore(wrap, grid.nextSibling);
      wrap.appendChild(btn);
    }
  }

  // ── Check Auth Before Opening Language ─────
  window.checkAuthAndOpenLanguage = function(key) {
    // Show loading toast
    showToast('Redirecting', 'Checking authentication...', 'info', 2000);
    
    fetch('/check-auth')
      .then(res => res.json())
      .then(data => {
        if (data.authenticated) {
          window.location.href = '/learn/' + key;
        } else {
          showToast('Login Required', 'Please login to access learning materials', 'warning', 3000);
          setTimeout(() => {
            window.location.href = '/login?next=' + encodeURIComponent('/learn/' + key);
          }, 1000);
        }
      })
      .catch(() => {
        window.location.href = '/login?next=' + encodeURIComponent('/learn/' + key);
      });
  };

  // ── Language Modal — W3Schools Style ─────
  window.openLangModal = function(key) {
    const lang = window._langStore[key];
    if (!lang) {
      showToast('Error', 'Language data not found', 'error');
      return;
    }
    
    const modal = document.getElementById('lang-modal');
    const modalBox = modal.querySelector('.modal-box');
    
    // Light theme styles
    modalBox.style.maxWidth = "90vw";
    modalBox.style.width = "90vw";
    modalBox.style.height = "85vh";
    modalBox.style.padding = "0";
    modalBox.style.display = "flex";
    modalBox.style.flexDirection = "column";
    modalBox.style.overflow = "hidden";
    modalBox.style.backgroundColor = "#ffffff";
    modalBox.style.border = "1px solid rgba(99,102,241,0.2)";
    modalBox.style.borderRadius = "12px";
    modalBox.style.color = "#1a1a2e";
    modalBox.style.boxShadow = "0 20px 40px rgba(0,0,0,0.1)";

    let topics = lang.topics_detailed || [
      { 
        id: 'intro', 
        title: 'Introduction', 
        content: `<div style="color:#2d3748;"><p class="text-lg" style="color:#2d3748;">${lang.desc}</p></div>` 
      },
      { 
        id: 'examples', 
        title: 'Examples', 
        content: `<pre style="background:#1e1e2e; color:#e2e8f0; padding:15px; border-radius:8px; overflow-x:auto;"><code>// Code examples coming soon</code></pre>` 
      }
    ];

    let sidebarHtml = topics.map(t => {
      return `<div class="w3-sidebar-item" onclick="updateModalContent('${key}', '${t.id}', event)" 
           style="padding:12px 15px; margin-bottom:5px; border-radius:8px; cursor:pointer; color:#4a5568; font-weight:500; transition:all 0.2s; background:transparent;">${t.title}</div>`;
    }).join('');

    modalBox.innerHTML = `
      <div class="w3-modal-nav" style="background:#f0f2ff; border-bottom:1px solid rgba(99,102,241,0.15); display:flex; justify-content:space-between; align-items:center; padding:0 15px;">
        <div class="flex items-center gap-2 p-4">
          <span class="text-2xl">${lang.icon}</span>
          <span class="font-bold text-xl" style="color:#1a1a2e;">${lang.name} Tutorial</span>
        </div>
        <button onclick="closeModal()" class="p-4 hover:bg-primary/10 transition-colors" style="color:#4a5568; background:none; border:none; cursor:pointer; font-size:1.2rem; border-radius:8px;">✕</button>
      </div>
      <div class="w3-layout-wrapper" style="flex: 1; overflow: hidden; display:flex; background:#ffffff;">
        <div class="w3-sidebar-nav" style="width:260px; background:#f8f9ff; border-right:1px solid rgba(99,102,241,0.15); overflow-y:auto; padding:15px;">
          ${sidebarHtml}
        </div>
        <div id="w3-content-pane" class="w3-content-pane" style="flex:1; padding:30px; overflow-y:auto; background:white;">
          <h2 class="text-2xl font-bold mb-4" style="color:#1a1a2e;">${topics[0].title}</h2>
          <div class="prose max-w-none" style="color:#2d3748;">${topics[0].content}</div>
        </div>
      </div>
    `;

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
    
    // Activate first sidebar item
    setTimeout(() => {
      const firstItem = modalBox.querySelector('.w3-sidebar-item');
      if (firstItem) {
        firstItem.classList.add('active');
        firstItem.style.background = 'linear-gradient(135deg, #6366f1, #818cf8)';
        firstItem.style.color = 'white';
      }
    }, 100);
  };

  // ── Update Modal Content ─────
  window.updateModalContent = function(langKey, topicId, event) {
    const lang = window._langStore[langKey];
    if (!lang) return;
    
    const topics = lang.topics_detailed || [
      { 
        id: 'intro', 
        title: 'Introduction', 
        content: `<div style="color:#2d3748;"><p>${lang.desc}</p></div>` 
      },
      { 
        id: 'examples', 
        title: 'Examples', 
        content: `<pre style="background:#1e1e2e; color:#e2e8f0; padding:15px; border-radius:8px;"><code>// Examples</code></pre>` 
      }
    ];
    
    const topic = topics.find(t => t.id === topicId) || topics[0];
    
    const contentPane = document.getElementById('w3-content-pane');
    if (contentPane) {
      contentPane.innerHTML = `
        <h2 class="text-2xl font-bold mb-4" style="color:#1a1a2e;">${topic.title}</h2>
        <div class="prose max-w-none" style="color:#2d3748;">${topic.content}</div>
      `;
    }
    
    // Update active class in sidebar
    document.querySelectorAll('.w3-sidebar-item').forEach(el => {
      el.classList.remove('active');
      el.style.background = '';
      el.style.color = '#4a5568';
    });
    
    if (event && event.currentTarget) {
      event.currentTarget.classList.add('active');
      event.currentTarget.style.background = 'linear-gradient(135deg, #6366f1, #818cf8)';
      event.currentTarget.style.color = 'white';
    }
  };

  // ── Close Modal ─────
  window.closeModal = function() {
    const modal = document.getElementById('lang-modal');
    modal.classList.remove('active');
    document.body.style.overflow = '';
  };

  // ── University Materials ──────────────────
  function renderUniversity(data) {
    console.log('University data:', data);
    
    var container  = document.getElementById('semester-container');
    var uniData    = data.parul_university;

    if (!uniData || !uniData.departments) {
      container.innerHTML = "<div class='text-center py-6'><div class='text-4xl mb-4'>📚</div><p class='opacity-60'>No university materials found.</p></div>";
      return;
    }

    // Initialize department tabs
    initDepartmentTabs(data);

    var deptData = uniData.departments[currentDept];

    if (!deptData || !deptData.courses) {
      container.innerHTML = "<div class='text-center py-6'><p class='opacity-60'>No data for selected department.</p></div>";
      return;
    }

    var courseNames = Object.keys(deptData.courses);

    // ── Build course tabs ──
    var courseTabsContainer = document.getElementById('course-tabs');
    if (!courseTabsContainer) {
      // Create course tabs container if it doesn't exist
      const deptTabsDiv = document.querySelector('.flex.gap-3.mb-8.flex-wrap.reveal');
      if (deptTabsDiv) {
        courseTabsContainer = document.createElement('div');
        courseTabsContainer.id = 'course-tabs';
        courseTabsContainer.className = 'flex gap-2 mb-6 flex-wrap';
        deptTabsDiv.parentNode.insertBefore(courseTabsContainer, deptTabsDiv.nextSibling);
      }
    }

    if (courseTabsContainer && courseNames.length > 0) {
      if (!currentCourse || !deptData.courses[currentCourse]) {
        currentCourse = courseNames[0];
      }
      
      courseTabsContainer.innerHTML = courseNames.map(function(c) {
        return '<button class="filter-tab course-tab' + (c === currentCourse ? ' active' : '') + '" data-course="' + c + '">' +
          '📂 ' + c +
        '</button>';
      }).join('');

      document.querySelectorAll('.course-tab').forEach(function(btn) {
        btn.addEventListener('click', function() {
          document.querySelectorAll('.course-tab').forEach(function(b) { b.classList.remove('active'); });
          btn.classList.add('active');
          currentCourse = btn.dataset.course;
          renderSemesters(deptData.courses[currentCourse]);
          showToast('Course Changed', `Showing ${currentCourse} materials`, 'info', 2000);
        });
      });
    }

    renderSemesters(deptData.courses[currentCourse] || {});
  }

  function renderSemesters(courseData) {
    var container = document.getElementById('semester-container');
    if (!container) return;

    var semesters = courseData.semesters || {};
    var semNames  = Object.keys(semesters);

    if (semNames.length === 0) {
      container.innerHTML = "<div class='text-center py-6'><p class='opacity-60'>No materials uploaded yet for this course.</p></div>";
      return;
    }

    container.innerHTML = semNames.map(function(sem, semIdx) {

      var subjects = semesters[sem];

      return `
  <div class="sem-accordion reveal" style="transition-delay:${semIdx * 80}ms; background:white; border:1px solid rgba(99,102,241,0.1); border-radius:12px; margin-bottom:16px; overflow:hidden;">

    <!-- SEMESTER HEADER -->
    <div class="accordion-header" onclick="toggleAccordion(this)" style="display:flex; align-items:center; justify-content:space-between; padding:16px 20px; cursor:pointer; background:#f8f9ff; border-bottom:1px solid rgba(99,102,241,0.1);">
      <div class="flex items-center gap-3">
        <span class="w-8 h-8 rounded-lg flex items-center justify-center font-black text-sm" style="background:rgba(99,102,241,0.1); color:#6366f1;">
          ${semIdx + 1}
        </span>
        <div class="font-bold" style="color:#1a1a2e;">${sem}</div>
      </div>
      <svg class="accordion-icon w-5 h-5" style="color:#94a3b8; transform:rotate(0deg); transition:transform 0.3s;" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/>
      </svg>
    </div>

    <!-- SEMESTER BODY -->
    <div class="accordion-body" style="max-height: ${semIdx === 0 ? '2000px' : '0'}; overflow:hidden; transition:max-height 0.4s ease; background:white;">
      <div class="p-4 pt-0" style="background:white;">

        ${Object.keys(subjects).map(function(subjectName, subIdx) {

          var subjectData = subjects[subjectName] || {};
          var chapters    = subjectData.chapters || {};
          var general     = subjectData.general  || [];
          var subId       = 'sub_' + semIdx + '_' + subIdx;

          // Chapters HTML
          var chapterHtml = '';
          if (Object.keys(chapters).length > 0) {
            chapterHtml = Object.keys(chapters).map(function(chapterName) {
              var materials = chapters[chapterName] || [];
              var matHtml = materials.map(function(mat) {
                return `
                  <div class="ml-6 mt-2 flex justify-between items-center p-2 rounded-lg" style="background:#f8f9ff;">
                    <span class="text-sm" style="color:#4a5568;">📄 ${mat.type || 'Material'}</span>
                    <a href="/download/${mat.file}" class="btn-secondary text-xs px-3 py-1" style="background:transparent; color:#6366f1; border:1.5px solid #6366f1; border-radius:8px; text-decoration:none;">⬇ Download</a>
                  </div>`;
              }).join('');
              return `
                <div class="ml-4 mt-3">
                  <div class="font-semibold text-sm py-1" style="color:#1a1a2e;">📘 ${chapterName}</div>
                  ${matHtml}
                </div>`;
            }).join('');
          }

          // General files
          var generalHtml = '';
          if (general.length > 0) {
            generalHtml = general.map(function(mat) {
              return `
                <div class="ml-6 mt-2 flex justify-between items-center p-2 rounded-lg" style="background:#f8f9ff;">
                  <span class="text-sm" style="color:#4a5568;">📄 ${mat.type || 'Material'}</span>
                  <a href="/download/${mat.file}" class="btn-secondary text-xs px-3 py-1" style="background:transparent; color:#6366f1; border:1.5px solid #6366f1; border-radius:8px; text-decoration:none;">⬇ Download</a>
                </div>`;
            }).join('');
          }

          return `
            <div class="subject-block mt-3 rounded-lg overflow-hidden" style="border:1px solid rgba(99,102,241,0.1);">
              <!-- Subject header - clickable dropdown -->
              <div class="subject-header flex items-center justify-between px-4 py-3 cursor-pointer" style="background:#f8f9ff;"
                   onclick="toggleSubject('${subId}')">
                <div class="font-bold flex items-center gap-2" style="color:#1a1a2e;">
                  <span>📖</span> ${subjectName}
                </div>
                <svg id="icon_${subId}" class="w-4 h-4" style="color:#94a3b8; transform:rotate(0deg); transition:transform 0.2s;" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/>
                </svg>
              </div>
              <!-- Subject body - hidden by default -->
              <div id="${subId}" class="subject-body hidden px-4 pb-4" style="background:white;">
                ${chapterHtml}
                ${generalHtml}
                ${(!chapterHtml && !generalHtml) ? '<p class="text-sm mt-2 ml-4" style="color:#94a3b8;">No materials yet.</p>' : ''}
              </div>
            </div>
          `;
        }).join('')}

      </div>
    </div>

  </div>`;
    }).join('');

    document.querySelectorAll('.sem-accordion.reveal').forEach(function(el) {
      setTimeout(function() { el.classList.add('visible'); }, 100);
    });
  }

  // ── Accordion Toggle ─────────────────────
  window.toggleAccordion = function(header) {
    var body = header.nextElementSibling;
    var icon = header.querySelector('.accordion-icon');
    
    if (body.style.maxHeight === '0px' || body.style.maxHeight === '0' || !body.style.maxHeight) {
      body.style.maxHeight = '2000px';
      if (icon) icon.style.transform = 'rotate(180deg)';
    } else {
      body.style.maxHeight = '0';
      if (icon) icon.style.transform = 'rotate(0deg)';
    }
  };

  // ── Subject Dropdown Toggle ───────────────
  window.toggleSubject = function(subId) {
    var body = document.getElementById(subId);
    var icon = document.getElementById('icon_' + subId);
    if (!body) return;
    
    if (body.classList.contains('hidden')) {
      body.classList.remove('hidden');
      if (icon) icon.style.transform = 'rotate(180deg)';
    } else {
      body.classList.add('hidden');
      if (icon) icon.style.transform = 'rotate(0deg)';
    }
  };

  // ── Simple Toast Function ─────────────────
  function showToast(title, message, type = 'info', duration = 3000) {
    // Check if toast container exists
    let toastContainer = document.getElementById('toast-container');
    if (!toastContainer) {
      toastContainer = document.createElement('div');
      toastContainer.id = 'toast-container';
      toastContainer.style.cssText = `
        position: fixed;
        top: 100px;
        right: 20px;
        z-index: 9999;
      `;
      document.body.appendChild(toastContainer);
    }
    
    const toastId = 'toast_' + Date.now();
    const colors = {
      success: '#22c55e',
      error: '#ef4444',
      warning: '#f59e0b',
      info: '#3b82f6'
    };
    const icons = {
      success: '✅',
      error: '❌',
      warning: '⚠️',
      info: 'ℹ️'
    };
    
    const toast = document.createElement('div');
    toast.id = toastId;
    toast.style.cssText = `
      background: white;
      border-left: 4px solid ${colors[type]};
      border-radius: 8px;
      padding: 12px 16px;
      margin-bottom: 10px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.15);
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 280px;
      animation: slideIn 0.3s ease;
    `;
    
    toast.innerHTML = `
      <span style="font-size: 1.2rem;">${icons[type]}</span>
      <div style="flex:1;">
        <div style="font-weight:600; color:#1a1a2e;">${title}</div>
        <div style="font-size:0.85rem; color:#64748b;">${message}</div>
      </div>
      <span style="cursor:pointer; color:#94a3b8;" onclick="document.getElementById('${toastId}').remove()">✕</span>
    `;
    
    toastContainer.appendChild(toast);
    
    // Add animation keyframes if not exists
    if (!document.querySelector('#toast-keyframes')) {
      const style = document.createElement('style');
      style.id = 'toast-keyframes';
      style.textContent = `
        @keyframes slideIn {
          from { transform: translateX(100%); opacity: 0; }
          to { transform: translateX(0); opacity: 1; }
        }
      `;
      document.head.appendChild(style);
    }
    
    // Auto remove after duration
    setTimeout(() => {
      const toastEl = document.getElementById(toastId);
      if (toastEl) toastEl.remove();
    }, duration);
  }

  // Add modal to body if it doesn't exist
  if (!document.getElementById('lang-modal')) {
    const modal = document.createElement('div');
    modal.id = 'lang-modal';
    modal.className = 'modal-overlay';
    modal.innerHTML = '<div class="modal-box"></div>';
    document.body.appendChild(modal);
    
    // Close modal when clicking overlay
    modal.addEventListener('click', function(e) {
      if (e.target === modal) {
        closeModal();
      }
    });
  }
});