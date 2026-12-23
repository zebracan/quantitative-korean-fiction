(() => {
  'use strict';

  const THEMES = ['light', 'paper', 'dark'];
  const THEME_LABELS = { light: '화이트', paper: '미색', dark: '다크' };
  const SIZES = ['sm', 'md', 'lg', 'xl'];
  const PER_PAGE = 12;

  const state = {
    archive: null,
    stories: new Map(),
    activePostId: null,
    searchQuery: '',
    page: 1,
    theme: 'light',
    sizeIdx: 1,
  };

  const els = {
    progress: document.getElementById('read-progress'),
    siteHome: document.getElementById('site-home'),
    repoLink: document.getElementById('repo-link'),
    footerAuthor: document.getElementById('footer-author'),
    footerModel: document.getElementById('footer-model'),
    themeToggle: document.getElementById('theme-toggle'),
    boardView: document.getElementById('board-view'),
    boardMeta: document.getElementById('board-meta'),
    searchInput: document.getElementById('search-input'),
    storyGrid: document.getElementById('story-grid'),
    boardEmpty: document.getElementById('board-empty'),
    pagination: document.getElementById('pagination'),
    readerView: document.getElementById('reader-view'),
    backBtn: document.getElementById('back-btn'),
    listBtn: document.getElementById('list-btn'),
    sizeDec: document.getElementById('size-dec'),
    sizeInc: document.getElementById('size-inc'),
    storyTitle: document.getElementById('story-title'),
    storyBody: document.getElementById('story-body'),
    storyFootnote: document.getElementById('story-footnote'),
    footnoteText: document.getElementById('footnote-text'),
    storyPrompt: document.getElementById('story-prompt'),
    promptLabel: document.getElementById('prompt-label'),
    promptText: document.getElementById('prompt-text'),
    prevBtn: document.getElementById('prev-btn'),
    nextBtn: document.getElementById('next-btn'),
  };

  function setTheme(theme) {
    state.theme = THEMES.includes(theme) ? theme : 'light';
    document.documentElement.setAttribute('data-theme', state.theme);
    els.themeToggle.textContent = THEME_LABELS[state.theme];
    try { localStorage.setItem('qfa_theme_v2', state.theme); } catch (_) {}
  }

  function setSizeIdx(idx) {
    state.sizeIdx = Math.max(0, Math.min(SIZES.length - 1, idx));
    document.documentElement.setAttribute('data-size', SIZES[state.sizeIdx]);
    els.sizeDec.disabled = state.sizeIdx === 0;
    els.sizeInc.disabled = state.sizeIdx === SIZES.length - 1;
    try { localStorage.setItem('qfa_size', SIZES[state.sizeIdx]); } catch (_) {}
  }

  function initPrefs() {
    let savedTheme = 'light';
    let savedSize = 'md';
    try {
      savedTheme = localStorage.getItem('qfa_theme_v2') || savedTheme;
      savedSize = localStorage.getItem('qfa_size') || savedSize;
    } catch (_) {}
    setTheme(savedTheme);
    const idx = SIZES.indexOf(savedSize);
    setSizeIdx(idx >= 0 ? idx : 1);

    els.themeToggle.addEventListener('click', () => {
      const next = THEMES[(THEMES.indexOf(state.theme) + 1) % THEMES.length];
      setTheme(next);
    });
    els.sizeDec.addEventListener('click', () => setSizeIdx(state.sizeIdx - 1));
    els.sizeInc.addEventListener('click', () => setSizeIdx(state.sizeIdx + 1));
  }

  async function loadArchive() {
    const isHttp = location.protocol === 'http:' || location.protocol === 'https:';
    if (isHttp) {
      try {
        const res = await fetch('archive.json', { cache: 'no-cache' });
        if (res.ok) return await res.json();
      } catch (_) {}
    }
    if (window.ARCHIVE_BUNDLE && window.ARCHIVE_BUNDLE.archive) {
      return window.ARCHIVE_BUNDLE.archive;
    }
    throw new Error('목록을 불러올 수 없습니다.');
  }

  async function loadStory(post) {
    if (state.stories.has(post.id)) return state.stories.get(post.id);
    const isHttp = location.protocol === 'http:' || location.protocol === 'https:';
    if (isHttp && post.file) {
      try {
        const res = await fetch(post.file, { cache: 'no-cache' });
        if (res.ok) {
          const text = (await res.text()).replace(/\r\n/g, '\n').trim();
          state.stories.set(post.id, text);
          return text;
        }
      } catch (_) {}
    }
    if (window.ARCHIVE_BUNDLE && window.ARCHIVE_BUNDLE.stories && window.ARCHIVE_BUNDLE.stories[post.id]) {
      const text = window.ARCHIVE_BUNDLE.stories[post.id];
      state.stories.set(post.id, text);
      return text;
    }
    throw new Error('본문을 불러올 수 없습니다.');
  }

  function renderBoard() {
    state.activePostId = null;
    els.readerView.classList.add('hidden');
    els.boardView.classList.remove('hidden');
    els.progress.style.width = '0%';
    document.title = state.archive.site.title || '한국 소설 생성기';

    const allPosts = state.archive.posts || [];
    const q = state.searchQuery.trim().toLowerCase();
    const filtered = q
      ? allPosts.filter((p) => (p.title || '').toLowerCase().includes(q))
      : allPosts;

    els.boardMeta.textContent = `총 ${filtered.length}편`;

    const totalPages = Math.max(1, Math.ceil(filtered.length / PER_PAGE));
    if (state.page > totalPages) state.page = totalPages;
    const start = (state.page - 1) * PER_PAGE;
    const pageItems = filtered.slice(start, start + PER_PAGE);

    els.storyGrid.innerHTML = '';
    if (filtered.length === 0) {
      els.storyGrid.classList.add('hidden');
      els.boardEmpty.classList.remove('hidden');
      els.boardEmpty.textContent = q ? '검색 결과가 없습니다.' : '등록된 작품이 없습니다.';
      els.pagination.classList.add('hidden');
      return;
    }

    els.storyGrid.classList.remove('hidden');
    els.boardEmpty.classList.add('hidden');

    const frag = document.createDocumentFragment();
    pageItems.forEach((post) => {
      const card = document.createElement('a');
      card.className = 'story-card';
      card.href = `#post=${encodeURIComponent(post.id)}`;
      card.addEventListener('click', (e) => {
        e.preventDefault();
        openPost(post.id, true);
      });

      const thumbWrap = document.createElement('div');
      thumbWrap.className = 'card-thumb-wrap';

      if (post.thumb) {
        const img = document.createElement('img');
        img.className = 'card-thumb';
        img.src = post.thumb;
        img.alt = post.title;
        img.loading = 'lazy';
        img.decoding = 'async';
        thumbWrap.appendChild(img);
      }

      const title = document.createElement('h2');
      title.className = 'card-title';
      title.textContent = post.title;

      card.appendChild(thumbWrap);
      card.appendChild(title);
      frag.appendChild(card);
    });

    els.storyGrid.appendChild(frag);
    renderPagination(totalPages);
  }

  function renderPagination(totalPages) {
    if (totalPages <= 1) {
      els.pagination.classList.add('hidden');
      els.pagination.innerHTML = '';
      return;
    }
    els.pagination.classList.remove('hidden');
    els.pagination.innerHTML = '';

    const addBtn = (label, targetPage, disabled, active) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'page-btn' + (active ? ' active' : '');
      btn.textContent = label;
      btn.disabled = disabled;
      btn.addEventListener('click', () => {
        state.page = targetPage;
        renderBoard();
        window.scrollTo({ top: 0, behavior: 'instant' });
      });
      els.pagination.appendChild(btn);
    };

    addBtn('‹', Math.max(1, state.page - 1), state.page === 1, false);
    for (let p = 1; p <= totalPages; p += 1) {
      addBtn(String(p), p, false, p === state.page);
    }
    addBtn('›', Math.min(totalPages, state.page + 1), state.page === totalPages, false);
  }

  function renderBody(text) {
    const paras = text.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean);
    const frag = document.createDocumentFragment();
    paras.forEach((p) => {
      if (/^(\*{3,}|＊+|-{3,}|·\s*·\s*·)$/.test(p)) {
        const br = document.createElement('div');
        br.className = 'scene-break';
        br.textContent = '· · ·';
        frag.appendChild(br);
      } else {
        const el = document.createElement('p');
        el.textContent = p;
        frag.appendChild(el);
      }
    });
    els.storyBody.innerHTML = '';
    els.storyBody.appendChild(frag);
  }

  async function openPost(postId, updateUrl) {
    const posts = state.archive.posts || [];
    const post = posts.find((p) => p.id === postId);
    if (!post) {
      renderBoard();
      return;
    }

    state.activePostId = post.id;
    if (updateUrl) pushHash(`post=${encodeURIComponent(post.id)}`);

    els.storyTitle.textContent = post.title;
    els.storyBody.innerHTML = '';

    if (post.footnote) {
      els.footnoteText.textContent = `* ${post.footnote}`;
      els.storyFootnote.classList.remove('hidden');
    } else {
      els.footnoteText.textContent = '';
      els.storyFootnote.classList.add('hidden');
    }

    const modelName = post.model || (state.archive.site && state.archive.site.model) || '';
    if (post.prompt) {
      els.promptLabel.textContent = modelName
        ? `입력 프롬프트 · ${modelName}`
        : '입력 프롬프트';
      els.promptText.textContent = post.prompt;
      els.storyPrompt.classList.remove('hidden');
    } else {
      els.promptText.textContent = '';
      els.storyPrompt.classList.add('hidden');
    }

    els.boardView.classList.add('hidden');
    els.readerView.classList.remove('hidden');
    document.title = `${post.title} — ${state.archive.site.title || '한국 소설 생성기'}`;
    window.scrollTo({ top: 0, behavior: 'instant' });

    const idx = posts.findIndex((p) => p.id === post.id);
    const prev = idx > 0 ? posts[idx - 1] : null;
    const next = idx >= 0 && idx < posts.length - 1 ? posts[idx + 1] : null;

    els.prevBtn.disabled = !prev;
    els.prevBtn.textContent = prev ? `‹ ${prev.title}` : '';
    els.prevBtn.onclick = prev ? () => openPost(prev.id, true) : null;

    els.nextBtn.disabled = !next;
    els.nextBtn.textContent = next ? `${next.title} ›` : '';
    els.nextBtn.onclick = next ? () => openPost(next.id, true) : null;

    try {
      const text = await loadStory(post);
      renderBody(text);
    } catch (err) {
      els.storyBody.textContent = err.message;
    }
    updateProgress();
  }

  function pushHash(h) {
    const target = h ? `#${h}` : '#home';
    if (location.hash !== target) history.pushState(null, '', target);
  }

  function route() {
    if (!state.archive) return;
    const h = (location.hash || '').replace(/^#/, '');
    if (h.startsWith('post=')) {
      openPost(decodeURIComponent(h.slice(5)), false);
      return;
    }
    const qp = new URLSearchParams(location.search || '').get('post');
    if (qp) {
      openPost(qp, false);
      return;
    }
    renderBoard();
  }

  function updateProgress() {
    if (!state.activePostId) {
      els.progress.style.width = '0%';
      return;
    }
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
    els.progress.style.width = `${pct}%`;
  }

  async function init() {
    initPrefs();

    els.searchInput.addEventListener('input', (e) => {
      state.searchQuery = e.target.value || '';
      state.page = 1;
      renderBoard();
    });

    const goHome = (e) => {
      if (e) e.preventDefault();
      pushHash('');
      renderBoard();
      window.scrollTo({ top: 0, behavior: 'instant' });
    };

    els.siteHome.addEventListener('click', goHome);
    els.backBtn.addEventListener('click', goHome);
    els.listBtn.addEventListener('click', goHome);

    window.addEventListener('scroll', updateProgress, { passive: true });
    window.addEventListener('hashchange', route);
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && state.activePostId) goHome();
    });

    try {
      state.archive = await loadArchive();
      const site = state.archive.site || {};
      if (site.title) els.siteHome.textContent = site.title;
      if (site.repoUrl) els.repoLink.href = site.repoUrl;
      if (site.author) els.footerAuthor.textContent = site.author;
      if (site.model && els.footerModel) els.footerModel.textContent = site.model;
      route();
    } catch (err) {
      els.boardEmpty.classList.remove('hidden');
      els.boardEmpty.textContent = err.message;
    }
  }

  init();
})();
