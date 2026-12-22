(function () {
  'use strict';

  var state = {
    authed: false,
    csrf: '',
    units: [],
    papers: [],
    statuses: [],
    months: [],
    variants: [],
    years: [],
    view: 'edx',
    search: '',
    statusFilter: 'all',
    sort: 'term_desc',
    sidebarOpen: false
  };

  var ICONS = {
    search: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20.5 20.5l-4-4"/></svg>',
    plus: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
    table: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M3 9h18M9.5 9v11"/></svg>',
    database: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><ellipse cx="12" cy="5.5" rx="7.5" ry="3"/><path d="M4.5 5.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6M4.5 11.5v6c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-6"/></svg>',
    pencil: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L20 8l-4-4L4 16v4z"/><path d="M14 6l4 4"/></svg>',
    close: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    trash: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>',
    lock: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="11" width="16" height="10" rx="2.5"/><path d="M8 11V8a4 4 0 018 0v3"/></svg>',
    menu: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    key: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="15" r="3.5"/><path d="M10.7 12.5L19 4.2M15.3 7.8l3.2 3.2M18 5.1l2 2"/></svg>',
    logout: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 4H5v16h5M14 8l4 4-4 4M18 12H9"/></svg>',
    moon: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.5 14.8A8.6 8.6 0 019.2 3.5a7.2 7.2 0 1011.3 11.3z"/></svg>',
    sun: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.4 4.4l1.4 1.4M18.2 18.2l1.4 1.4M2.5 12h2M19.5 12h2M4.4 19.6l1.4-1.4M18.2 5.8l1.4-1.4"/></svg>'
  };

  var ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

  function esc(value) {
    return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ESC_MAP[ch];
    });
  }

  function icon(name) {
    return ICONS[name] || '';
  }

  function shortUnit(name) {
    var chars = Array.from(String(name || ''));
    return chars.length > 4 ? chars.slice(0, 4).join('') + '…' : chars.join('');
  }

  function unitBadge(unit) {
    var accent = unit && unit.accent ? unit.accent : 'blue';
    return '<span class="unit-badge accent-' + esc(accent) + '" title="' + esc(unit ? unit.name : '') + '">' +
      esc(shortUnit(unit ? unit.name : '')) + '</span>';
  }

  function fmtTime(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    try {
      return d.toLocaleString('zh-CN', {
        year: 'numeric', month: '2-digit', day: '2-digit',
        hour: '2-digit', minute: '2-digit', hour12: false
      });
    } catch (e) {
      return d.toISOString().replace('T', ' ').slice(0, 16);
    }
  }

  function toast(message, kind) {
    var root = document.getElementById('toast-root');
    if (!root) return;
    var el = document.createElement('div');
    el.className = 'toast' + (kind === 'error' ? ' error' : '');
    el.textContent = message;
    root.appendChild(el);
    window.setTimeout(function () {
      el.classList.add('out');
      window.setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 260);
    }, 3200);
  }

  function setSaveState(kind) {
    var el = document.getElementById('save-state');
    if (!el) return;
    el.classList.remove('saving', 'error');
    if (kind === 'saving') {
      el.textContent = '保存中…';
      el.classList.add('saving');
    } else if (kind === 'error') {
      el.textContent = '保存失败';
      el.classList.add('error');
    } else {
      el.textContent = '已保存';
    }
  }

  function currentTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  }

  function themeIcon() {
    return icon(currentTheme() === 'dark' ? 'sun' : 'moon');
  }

  function themeLabel() {
    return currentTheme() === 'dark' ? '浅色模式' : '深色模式';
  }

  function toggleTheme() {
    var next = currentTheme() === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('frc-tracker-theme', next); } catch (e) { /* private mode: setting still works for this page */ }
    state.sidebarOpen = false;
    renderApp();
    toast(next === 'dark' ? '已切换到暗色模式' : '已切换到浅色模式');
  }

  async function api(path, options) {
    options = options || {};
    var method = options.method || 'GET';
    var headers = { 'Accept': 'application/json' };
    var init = { method: method, headers: headers, credentials: 'same-origin' };
    if (options.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(options.body);
    }
    if (method !== 'GET' && state.csrf) headers['X-CSRF-Token'] = state.csrf;
    var res;
    try {
      res = await fetch(path, init);
    } catch (err) {
      throw new Error('网络连接失败，请检查网络后重试');
    }
    var data = null;
    var contentType = res.headers.get('content-type') || '';
    if (contentType.indexOf('application/json') !== -1) {
      try { data = await res.json(); } catch (e) { data = null; }
    }
    if (!res.ok || (data && data.ok === false)) {
      var message = (data && data.error) || ('请求失败 (' + res.status + ')');
      if (res.status === 401 && state.authed) {
        showLogin('登录已过期，请重新输入密码');
      }
      var error = new Error(message);
      error.status = res.status;
      throw error;
    }
    return data || {};
  }

  function routeFromHash() {
    var raw = (window.location.hash || '').replace(/^#\/?/, '');
    if (raw === '' || raw === 'edx') return 'edx';
    var match = raw.match(/^u\/(\d+)$/);
    if (match) {
      var id = Number(match[1]);
      if (state.units.some(function (u) { return u.id === id; })) return id;
    }
    return 'edx';
  }

  function activeUnit() {
    if (state.view === 'edx') return null;
    return state.units.find(function (u) { return u.id === state.view; }) || null;
  }

  function viewPapers() {
    return state.papers.filter(function (p) {
      return state.view === 'edx' || p.unit_id === state.view;
    });
  }

  function visiblePapers() {
    var list = viewPapers();
    if (state.statusFilter !== 'all') {
      list = list.filter(function (p) { return p.status === state.statusFilter; });
    }
    var query = state.search.trim().toLowerCase();
    if (query) {
      list = list.filter(function (p) {
        var m = state.months.find(function (x) { return x.key === p.month; });
        var v = state.variants.find(function (x) { return x.key === p.variant; });
        var haystack = [
          p.notes, p.score, p.year === null ? '' : String(p.year), p.unit_name || '',
          m ? m.label : '', v ? v.label + ' ' + (v.en || '') : ''
        ]
          .join(' ').toLowerCase();
        return haystack.indexOf(query) !== -1;
      });
    }
    return list.slice().sort(comparePapers);
  }

  function comparePapers(a, b) {
    if (state.sort === 'added_desc') return b.id - a.id;
    if (state.sort === 'updated_desc') {
      return String(b.updated_at || '').localeCompare(String(a.updated_at || '')) || b.id - a.id;
    }
    var direction = state.sort === 'term_asc' ? 1 : -1;
    var ay = a.year === null || a.year === undefined ? null : Number(a.year);
    var by = b.year === null || b.year === undefined ? null : Number(b.year);
    if (ay === null && by !== null) return 1;
    if (ay !== null && by === null) return -1;
    if (ay !== null && by !== null && ay !== by) {
      return direction * (ay - by);
    }
    var am = a.month ? Number(a.month) : null;
    var bm = b.month ? Number(b.month) : null;
    if (am === null && bm !== null) return 1;
    if (am !== null && bm === null) return -1;
    if (am !== null && bm !== null && am !== bm) {
      return direction * (am - bm);
    }
    return direction > 0 ? a.id - b.id : b.id - a.id;
  }

  function statusOptions(selected) {
    return state.statuses.map(function (s) {
      return '<option value="' + esc(s.key) + '"' + (s.key === selected ? ' selected' : '') + '>' + esc(s.label) + '</option>';
    }).join('');
  }

  function filterStatusOptions() {
    return '<option value="all"' + (state.statusFilter === 'all' ? ' selected' : '') + '>全部 Status</option>' +
      state.statuses.map(function (s) {
        return '<option value="' + esc(s.key) + '"' + (s.key === state.statusFilter ? ' selected' : '') + '>' + esc(s.label) + '</option>';
      }).join('');
  }

  function sortOptions() {
    var options = [
      ['term_desc', '考季 · 新 → 旧'],
      ['term_asc', '考季 · 旧 → 新'],
      ['updated_desc', '最近修改'],
      ['added_desc', '最近添加']
    ];
    return options.map(function (o) {
      return '<option value="' + o[0] + '"' + (state.sort === o[0] ? ' selected' : '') + '>' + o[1] + '</option>';
    }).join('');
  }

  function monthOptions(selected) {
    return '<option value="">—</option>' + state.months.map(function (m) {
      return '<option value="' + esc(m.key) + '"' + (m.key === selected ? ' selected' : '') + '>' + esc(m.label) + '</option>';
    }).join('');
  }

  function yearOptions(selected) {
    var selectedText = selected === null || selected === undefined ? '' : String(selected);
    return '<option value="">—</option>' + state.years.map(function (y) {
      var value = String(y);
      return '<option value="' + value + '"' + (value === selectedText ? ' selected' : '') + '>' + value + '</option>';
    }).join('');
  }

  function variantOptions(selected) {
    return state.variants.map(function (v) {
      return '<option value="' + esc(v.key) + '"' + (v.key === selected ? ' selected' : '') + '>' + esc(v.label) + '</option>';
    }).join('');
  }

  function variantInfo(key) {
    return state.variants.find(function (v) { return v.key === key; }) || { key: key, label: key, en: '' };
  }

  function sidebarHTML() {
    var isAll = state.view === 'edx';
    var unitItems = state.units.map(function (u) {
      var count = state.papers.filter(function (p) { return p.unit_id === u.id; }).length;
      var active = !isAll && state.view === u.id;
      return '<a class="nav-item unit-item' + (active ? ' active' : '') + '" href="#/u/' + u.id + '" title="' + esc(u.name) + '">' +
        unitBadge(u) +
        '<span class="nav-label">' + esc(u.name) + '</span>' +
        (count ? '<span class="nav-count">' + count + '</span>' : '') +
        '</a>';
    }).join('');
    return '<aside class="sidebar" aria-label="侧边栏">' +
      '<div class="ws-head"><div class="ws-icon">P</div><div>' +
      '<div class="ws-name">私人空间</div><div class="ws-sub">Private · 仅自己可见</div></div></div>' +
      '<nav class="nav">' +
      '<div class="section-head"><span class="section-title">' + icon('database') + '<span>EDX</span></span>' +
      '<button type="button" class="icon-btn sm" data-action="add-unit" aria-label="新建小表" title="新建小表">' + icon('plus') + '</button></div>' +
      '<a class="nav-item' + (isAll ? ' active' : '') + '" href="#/edx">' + icon('table') +
      '<span class="nav-label">全部试卷</span>' + (state.papers.length ? '<span class="nav-count">' + state.papers.length + '</span>' : '') + '</a>' +
      unitItems +
      '</nav>' +
      '<div class="sidebar-foot">' +
      '<button type="button" class="foot-btn" data-action="toggle-theme">' + themeIcon() + '<span class="theme-label">' + themeLabel() + '</span></button>' +
      '<button type="button" class="foot-btn" data-action="change-password">' + icon('key') + '修改密码</button>' +
      '<button type="button" class="foot-btn" data-action="logout">' + icon('logout') + '退出</button>' +
      '</div></aside>';
  }

  function toolbarHTML(isAll, unit) {
    var placeholder = isAll ? '搜索年份、月份、备注…' : '搜索 ' + (unit ? unit.name : '') + ' 的记录…';
    return '<div class="toolbar">' +
      '<div class="search-box">' + icon('search') +
      '<input id="search-input" class="search-input" type="search" placeholder="' + esc(placeholder) + '" value="' + esc(state.search) + '" autocomplete="off" spellcheck="false" aria-label="搜索试卷"></div>' +
      '<select id="status-filter" class="tool-select" aria-label="按 Status 筛选">' + filterStatusOptions() + '</select>' +
      '<select id="sort-select" class="tool-select" aria-label="排序">' + sortOptions() + '</select>' +
      '<span id="result-count" class="result-count"></span>' +
      '<div class="spacer"></div>' +
      '<button type="button" class="btn primary" data-action="new-paper">' + icon('plus') + '新建试卷</button>' +
      '</div>';
  }

  function extraHTML() {
    if (state.view !== 'edx') return '';
    var cards = state.units.map(function (u) {
      var papers = state.papers.filter(function (p) { return p.unit_id === u.id; });
      var total = papers.length;
      var finished = papers.filter(function (p) { return p.status === 'finished'; }).length;
      var pct = total ? Math.round(finished / total * 100) : 0;
      var meta = total ? ('已完成 ' + finished + ' / ' + total + ' · ' + pct + '%') : '还没有记录';
      return '<button type="button" class="unit-card" data-action="goto-unit" data-unit-id="' + u.id + '" aria-label="打开 ' + esc(u.name) + ' 小表">' +
        '<div class="unit-card-top">' + unitBadge(u) + '<span class="unit-card-count">' + total + ' 份</span></div>' +
        '<div class="unit-progress" role="img" aria-label="已完成 ' + finished + ' / ' + total + '"><span style="width:' + pct + '%"></span></div>' +
        '<div class="unit-card-meta">' + meta + '</div>' +
        '</button>';
    }).join('');
    return '<div class="overview" aria-label="单元概览">' + cards + '</div>';
  }

  function tableHTML() {
    var isAll = state.view === 'edx';
    var unit = activeUnit();
    var base = viewPapers();
    var list = visiblePapers();
    var viewName = isAll ? '全部试卷' : (unit ? unit.name : '');

    if (base.length === 0) {
      var emptySub = isAll
        ? '点击「新建试卷」，开始记录你的 EDX 刷题进度。'
        : '点击「新建试卷」，开始记录 ' + esc(viewName) + ' 的刷题进度。';
      return '<div class="empty-state">' +
        '<div class="empty-icon">' + icon('table') + '</div>' +
        '<p class="empty-title">还没有试卷</p>' +
        '<p class="empty-sub">' + emptySub + '</p>' +
        '<button type="button" class="btn primary" data-action="new-paper">' + icon('plus') + '新建试卷</button>' +
        '</div>';
    }
    if (list.length === 0) {
      return '<div class="empty-state small">' +
        '<p class="empty-title">没有符合条件的试卷</p>' +
        '<p class="empty-sub">换个关键词，或清除筛选试试。</p>' +
        '<button type="button" class="btn secondary" data-action="clear-filters">清除搜索与筛选</button>' +
        '</div>';
    }

    var cols = isAll
      ? '<colgroup><col style="width:74px"><col style="width:80px"><col style="width:102px"><col style="width:168px"><col style="width:100px"><col style="width:134px"><col style="width:206px"><col><col style="width:68px"></colgroup>'
      : '<colgroup><col style="width:88px"><col style="width:108px"><col style="width:182px"><col style="width:112px"><col style="width:138px"><col style="width:206px"><col><col style="width:68px"></colgroup>';

    var head = '<thead><tr>' +
      (isAll ? '<th>单元 <span class="th-en">Unit</span></th>' : '') +
      '<th>年份 <span class="th-en">Year</span></th>' +
      '<th>月份 <span class="th-en">Month</span></th>' +
      '<th>卷别 <span class="th-en">Paper</span></th>' +
      '<th>分数 <span class="th-en">Score</span></th>' +
      '<th>完成日期 <span class="th-en">Completed</span></th>' +
      '<th>Status</th>' +
      '<th>备注 <span class="th-en">Notes</span></th>' +
      '<th></th></tr></thead>';

    var rows = list.map(function (p) {
      var notesFlat = (p.notes || '').replace(/\s+/g, ' ').trim();
      var notesPreview = notesFlat ? notesFlat.slice(0, 180) : '添加备注…';
      var notesTitle = notesFlat ? notesFlat.slice(0, 400) : '添加备注';
      var vkey = p.variant || 'global';
      var variant = variantInfo(vkey);
      var unitCell = isAll
        ? '<td class="cell-unit"><select class="unit-select accent-' + esc(p.unit_accent || 'blue') + '" data-paper-id="' + p.id + '" data-field="unit_id" aria-label="单元">' +
          state.units.map(function (u) {
            return '<option value="' + u.id + '"' + (u.id === p.unit_id ? ' selected' : '') + '>' + esc(u.name) + '</option>';
          }).join('') + '</select></td>'
        : '';
      return '<tr data-row-id="' + p.id + '">' +
        unitCell +
        '<td class="cell-year"><select class="year-select" data-paper-id="' + p.id + '" data-field="year" aria-label="年份">' + yearOptions(p.year) + '</select></td>' +
        '<td class="cell-month"><select class="month-select month-' + esc(p.month || 'none') + '" data-paper-id="' + p.id + '" data-field="month" aria-label="月份">' + monthOptions(p.month || '') + '</select></td>' +
        '<td class="cell-variant"><select class="variant-select variant-' + esc(vkey) + '" data-paper-id="' + p.id + '" data-field="variant" aria-label="卷别" title="' + esc(variant.en || '') + '">' + variantOptions(vkey) + '</select></td>' +
        '<td class="cell-score"><input class="cell-input score-input" data-paper-id="' + p.id + '" data-field="score" value="' + esc(p.score) + '" placeholder="—" maxlength="60" autocomplete="off" spellcheck="false" aria-label="分数"></td>' +
        '<td class="cell-date"><input class="cell-input date-input" type="date" data-paper-id="' + p.id + '" data-field="completed_on" value="' + esc(p.completed_on || '') + '" aria-label="完成日期"></td>' +
        '<td class="cell-status"><select class="status-select st-' + esc(p.status) + '" data-paper-id="' + p.id + '" data-field="status" aria-label="Status">' + statusOptions(p.status) + '</select></td>' +
        '<td class="cell-notes"><button type="button" class="notes-button' + (notesFlat ? '' : ' is-empty') + '" data-action="edit-paper" data-id="' + p.id + '" title="' + esc(notesTitle) + '">' + esc(notesPreview) + '</button></td>' +
        '<td class="cell-actions"><button type="button" class="row-icon-btn" data-action="edit-paper" data-id="' + p.id + '" aria-label="打开试卷详情" title="打开试卷详情">' + icon('pencil') + '</button>' +
        '<button type="button" class="row-icon-btn row-delete-btn" data-action="delete-paper-row" data-id="' + p.id + '" aria-label="删除这条记录" title="删除这条记录">' + icon('trash') + '</button></td>' +
        '</tr>';
    }).join('');

    var span = isAll ? 9 : 8;
    var table = '<table class="db-table' + (isAll ? '' : ' unit-view') + '">' + cols + head + '<tbody>' + rows +
      '<tr class="add-row"><td colspan="' + span + '"><button type="button" class="add-row-btn" data-action="new-paper">' + icon('plus') + '新建</button></td></tr>' +
      '</tbody></table>';
    return table;
  }

  function resultCountText() {
    var totalInView = viewPapers().length;
    var shown = visiblePapers().length;
    var filtering = state.search.trim() !== '' || state.statusFilter !== 'all';
    return filtering ? (shown + ' / ' + totalInView + ' 份') : ('共 ' + shown + ' 份');
  }

  function updateViewAreas() {
    var extra = document.getElementById('view-extra');
    if (extra) extra.innerHTML = extraHTML();
    var shell = document.getElementById('table-shell');
    if (shell) {
      var left = shell.scrollLeft;
      shell.innerHTML = tableHTML();
      shell.scrollLeft = left;
    }
    var count = document.getElementById('result-count');
    if (count) count.textContent = resultCountText();
  }

  function pageIconHTML(isAll, unit) {
    if (isAll) return '<div class="page-icon">' + icon('table') + '</div>';
    var accent = unit && unit.accent ? unit.accent : 'blue';
    return '<div class="unit-badge page-unit-badge accent-' + esc(accent) + '">' + esc(shortUnit(unit ? unit.name : '')) + '</div>';
  }

  function renderApp() {
    var isAll = state.view === 'edx';
    var unit = activeUnit();
    if (!isAll && !unit) { state.view = 'edx'; isAll = true; }
    var name = isAll ? 'EDX' : unit.name;
    var crumbs = isAll
      ? '<span>私人空间</span><span class="crumb-sep">/</span><span class="crumb-current">EDX · 全部试卷</span>'
      : '<span>私人空间</span><span class="crumb-sep">/</span><a class="crumb-link" href="#/edx">EDX</a><span class="crumb-sep">/</span><span class="crumb-current">' + esc(unit.name) + '</span>';
    var root = document.getElementById('root');
    root.innerHTML = '<div class="app' + (state.sidebarOpen ? ' sidebar-open' : '') + '" id="app-inner">' +
      sidebarHTML() +
      '<div class="sidebar-scrim" data-action="close-sidebar"></div>' +
      '<div class="main">' +
      '<div class="mobile-topbar">' +
      '<button type="button" class="icon-btn" data-action="toggle-sidebar" aria-label="打开导航">' + icon('menu') + '</button>' +
      '<span class="mobile-title">' + esc(name) + '</span>' +
      '</div>' +
      '<header class="topbar"><div class="crumbs">' + crumbs + '</div><div class="save-state" id="save-state">已保存</div></header>' +
      '<main class="page">' +
      '<div class="page-head">' + pageIconHTML(isAll, unit) +
      '<div><h1 class="page-title">' + esc(name) + '</h1>' +
      '<p class="page-sub">' + (isAll ? 'Past Paper Tracker · 所有单元' : 'EDX · Past Paper Tracker') + '</p></div></div>' +
      toolbarHTML(isAll, unit) +
      '<div id="view-extra"></div>' +
      '<div class="table-shell" id="table-shell"></div>' +
      '</main></div></div>';
    var appEl = document.getElementById('app-inner');
    appEl.addEventListener('click', onAppClick);
    appEl.addEventListener('change', onAppChange);
    appEl.addEventListener('input', onAppInput);
    appEl.addEventListener('focusin', onAppFocusIn);
    appEl.addEventListener('keydown', onAppKeyDown);
    document.title = name + ' · 私人空间';
    updateViewAreas();
  }

  function closeSidebar() {
    state.sidebarOpen = false;
    var appEl = document.getElementById('app-inner');
    if (appEl) appEl.classList.remove('sidebar-open');
  }

  function onAppClick(event) {
    var actionEl = event.target.closest ? event.target.closest('[data-action]') : null;
    if (actionEl) {
      var action = actionEl.getAttribute('data-action');
      if (action === 'new-paper') {
        event.preventDefault();
        createPaper();
        return;
      }
      if (action === 'edit-paper') {
        event.preventDefault();
        openDrawer(Number(actionEl.getAttribute('data-id')));
        return;
      }
      if (action === 'delete-paper-row') {
        event.preventDefault();
        deletePaperRow(Number(actionEl.getAttribute('data-id')));
        return;
      }
      if (action === 'add-unit') {
        event.preventDefault();
        openAddUnitModal();
        return;
      }
      if (action === 'goto-unit') {
        event.preventDefault();
        closeSidebar();
        window.location.hash = '#/u/' + actionEl.getAttribute('data-unit-id');
        return;
      }
      if (action === 'toggle-sidebar') {
        event.preventDefault();
        state.sidebarOpen = !state.sidebarOpen;
        var appEl = document.getElementById('app-inner');
        if (appEl) appEl.classList.toggle('sidebar-open', state.sidebarOpen);
        return;
      }
      if (action === 'close-sidebar') {
        closeSidebar();
        return;
      }
      if (action === 'clear-filters') {
        state.search = '';
        state.statusFilter = 'all';
        var searchEl = document.getElementById('search-input');
        if (searchEl) searchEl.value = '';
        var filterEl = document.getElementById('status-filter');
        if (filterEl) filterEl.value = 'all';
        updateViewAreas();
        return;
      }
      if (action === 'change-password') {
        event.preventDefault();
        openPasswordModal();
        return;
      }
      if (action === 'toggle-theme') {
        event.preventDefault();
        toggleTheme();
        return;
      }
      if (action === 'logout') {
        event.preventDefault();
        logout();
        return;
      }
    }
    var link = event.target.closest ? event.target.closest('a.nav-item, a.crumb-link') : null;
    if (link) closeSidebar();
  }

  function onAppChange(event) {
    var el = event.target;
    if (!el || !el.id) {
      if (el && el.matches && el.matches('[data-field]')) handleFieldChange(el);
      return;
    }
    if (el.id === 'status-filter') {
      state.statusFilter = el.value;
      updateViewAreas();
      return;
    }
    if (el.id === 'sort-select') {
      state.sort = el.value;
      updateViewAreas();
      return;
    }
    if (el.matches && el.matches('[data-field]')) handleFieldChange(el);
  }

  function onAppInput(event) {
    if (event.target && event.target.id === 'search-input') {
      state.search = event.target.value;
      updateViewAreas();
    }
  }

  function onAppFocusIn(event) {
    var el = event.target;
    if (el && el.matches && el.matches('[data-field]')) {
      el.dataset.orig = el.value;
    }
  }

  function onAppKeyDown(event) {
    var el = event.target;
    if (!el || !el.matches || !el.matches('input[data-field]')) return;
    if (event.key === 'Enter') {
      event.preventDefault();
      el.blur();
    } else if (event.key === 'Escape') {
      if (el.dataset.orig !== undefined) el.value = el.dataset.orig;
      el.blur();
    }
  }

  async function handleFieldChange(el) {
    var id = Number(el.getAttribute('data-paper-id'));
    var field = el.getAttribute('data-field');
    var paper = state.papers.find(function (p) { return p.id === id; });
    if (!paper) return;
    var value;
    if (field === 'year') {
      var raw = el.value.trim();
      value = raw === '' ? null : Number(raw);
    } else if (field === 'unit_id') {
      value = Number(el.value);
    } else {
      value = el.value;
    }
    var old = paper[field];
    if (String(old === null || old === undefined ? '' : old) === String(value === null ? '' : value)) return;

    // Optimistic local change so a drawer opened before the request finishes still sees it.
    if (field === 'status') {
      paper.status = value;
      el.className = 'status-select st-' + value;
    } else if (field === 'month') {
      paper.month = value;
      el.className = 'month-select month-' + (value || 'none');
    } else if (field === 'unit_id') {
      var unit = state.units.find(function (u) { return u.id === value; });
      if (unit) {
        paper.unit_id = unit.id;
        paper.unit_name = unit.name;
        paper.unit_accent = unit.accent;
      }
    } else {
      paper[field] = value;
    }
    setSaveState('saving');
    try {
      var payload = {};
      payload[field] = value;
      var data = await api('api/papers/' + id, { method: 'PATCH', body: payload });
      var index = state.papers.findIndex(function (p) { return p.id === id; });
      if (index !== -1) state.papers[index] = data.paper;
      setSaveState('saved');
      updateViewAreas();
    } catch (err) {
      setSaveState('error');
      toast(err.message || '保存失败', 'error');
      try { await loadData(); } catch (e) { /* login already shown on 401 */ }
    }
  }

  async function createPaper() {
    var unitId = state.view === 'edx'
      ? (state.units.length ? state.units[0].id : null)
      : state.view;
    if (!unitId) {
      toast('请先新建一个单元', 'error');
      return;
    }
    setSaveState('saving');
    try {
      var data = await api('api/papers', { method: 'POST', body: { unit_id: unitId } });
      state.papers.push(data.paper);
      state.search = '';
      state.statusFilter = 'all';
      renderApp();
      setSaveState('saved');
      var input = document.querySelector('select[data-paper-id="' + data.paper.id + '"][data-field="year"]');
      if (input) {
        input.scrollIntoView({ block: 'center', inline: 'nearest' });
        input.focus();
      }
    } catch (err) {
      setSaveState('error');
      toast(err.message || '新建失败', 'error');
    }
  }

  async function deletePaperRow(id) {
    var paper = state.papers.find(function (p) { return p.id === id; });
    if (!paper) return;
    if (!window.confirm('确定删除这条记录吗？删除后无法恢复。')) return;
    try {
      await api('api/papers/' + id, { method: 'DELETE' });
      state.papers = state.papers.filter(function (p) { return p.id !== id; });
      setSaveState('saved');
      updateViewAreas();
      toast('已删除');
    } catch (err) {
      toast(err.message || '删除失败', 'error');
    }
  }

  function bindOverlay() {
    var root = document.getElementById('modal-root');
    var overlay = root.querySelector('.overlay');
    if (!overlay) return;
    overlay.addEventListener('click', function (event) {
      if (event.target === overlay) closeModal();
    });
    root.querySelectorAll('[data-action="close-modal"]').forEach(function (btn) {
      btn.addEventListener('click', function (event) {
        event.preventDefault();
        closeModal();
      });
    });
  }

  function closeModal() {
    var root = document.getElementById('modal-root');
    if (root) root.innerHTML = '';
  }

  function openDrawer(id) {
    var paper = state.papers.find(function (p) { return p.id === id; });
    if (!paper) return;
    var root = document.getElementById('modal-root');
    var unitOpts = state.units.map(function (u) {
      return '<option value="' + u.id + '"' + (u.id === paper.unit_id ? ' selected' : '') + '>' + esc(u.name) + '</option>';
    }).join('');
    var statusOpts = state.statuses.map(function (s) {
      return '<option value="' + esc(s.key) + '"' + (s.key === paper.status ? ' selected' : '') + '>' + esc(s.label) + '</option>';
    }).join('');
    root.innerHTML = '<div class="overlay drawer-overlay">' +
      '<aside class="drawer" role="dialog" aria-modal="true" aria-labelledby="drawer-title">' +
      '<div class="drawer-head"><div><div class="eyebrow">PAPER DETAILS</div><h2 id="drawer-title">试卷详情</h2></div>' +
      '<button type="button" class="icon-btn" data-action="close-modal" aria-label="关闭">' + icon('close') + '</button></div>' +
      '<form id="drawer-form" autocomplete="off">' +
      '<div class="drawer-body">' +
      '<div class="field-row">' +
      '<div class="field"><label for="d-unit">单元 <span>Unit</span></label><select id="d-unit">' + unitOpts + '</select></div>' +
      '<div class="field"><label for="d-year">年份 <span>Year</span></label><select id="d-year">' + yearOptions(paper.year) + '</select></div>' +
      '</div>' +
      '<div class="field-row">' +
      '<div class="field"><label for="d-month">月份 <span>Month</span></label><select id="d-month">' + monthOptions(paper.month || '') + '</select></div>' +
      '<div class="field"><label for="d-variant">卷别 <span>Paper</span></label><select id="d-variant">' + variantOptions(paper.variant || 'global') + '</select></div>' +
      '</div>' +
      '<div class="field-row">' +
      '<div class="field"><label for="d-score">分数 <span>Score</span></label><input id="d-score" maxlength="60" placeholder="例如 68/75 或 92%" value="' + esc(paper.score) + '"></div>' +
      '<div class="field"><label for="d-date">完成日期 <span>Completed on</span></label><input id="d-date" type="date" value="' + esc(paper.completed_on || '') + '"></div>' +
      '</div>' +
      '<div class="field"><label for="d-status">Status</label><select id="d-status">' + statusOpts + '</select></div>' +
      '<div class="field"><label for="d-notes">备注 <span>Notes</span></label><textarea id="d-notes" maxlength="10000" placeholder="错题、心得、待复习的知识点…">' + esc(paper.notes) + '</textarea></div>' +
      '<p class="form-error" id="drawer-error"></p>' +
      '</div>' +
      '<div class="drawer-actions">' +
      '<button type="button" class="btn danger-ghost" id="delete-paper-btn">' + icon('trash') + '删除</button>' +
      '<div class="spacer"></div>' +
      '<button type="button" class="btn secondary" data-action="close-modal">取消</button>' +
      '<button type="submit" class="btn primary" id="drawer-save">保存修改</button>' +
      '</div>' +
      '</form>' +
      '<div class="drawer-meta">创建于 ' + esc(fmtTime(paper.created_at)) + ' · 最近更新 ' + esc(fmtTime(paper.updated_at)) + '</div>' +
      '</aside></div>';
    bindOverlay();

    var form = document.getElementById('drawer-form');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var errEl = document.getElementById('drawer-error');
      var saveBtn = document.getElementById('drawer-save');
      var yearRaw = document.getElementById('d-year').value.trim();
      var payload = {
        unit_id: Number(document.getElementById('d-unit').value),
        year: yearRaw === '' ? null : Number(yearRaw),
        month: document.getElementById('d-month').value,
        variant: document.getElementById('d-variant').value,
        score: document.getElementById('d-score').value,
        completed_on: document.getElementById('d-date').value,
        status: document.getElementById('d-status').value,
        notes: document.getElementById('d-notes').value
      };
      try {
        errEl.textContent = '';
        saveBtn.disabled = true;
        var data = await api('api/papers/' + id, { method: 'PATCH', body: payload });
        state.papers = state.papers.map(function (x) { return x.id === id ? data.paper : x; });
        closeModal();
        setSaveState('saved');
        updateViewAreas();
        toast('已保存');
      } catch (err) {
        errEl.textContent = err.message || '保存失败';
        saveBtn.disabled = false;
      }
    });
    document.getElementById('delete-paper-btn').addEventListener('click', async function () {
      if (!window.confirm('确定删除这份试卷吗？删除后无法恢复。')) return;
      var errEl = document.getElementById('drawer-error');
      try {
        await api('api/papers/' + id, { method: 'DELETE' });
        state.papers = state.papers.filter(function (x) { return x.id !== id; });
        closeModal();
        updateViewAreas();
        toast('已删除');
      } catch (err) {
        errEl.textContent = err.message || '删除失败';
      }
    });
    window.setTimeout(function () { var t = document.getElementById('d-year'); if (t) t.focus(); }, 40);
  }

  function openAddUnitModal() {
    var root = document.getElementById('modal-root');
    root.innerHTML = '<div class="overlay center"><div class="dialog" role="dialog" aria-modal="true" aria-labelledby="unit-dialog-title">' +
      '<div class="eyebrow">NEW SUB-TABLE</div>' +
      '<h2 id="unit-dialog-title">新建小表</h2>' +
      '<p class="hint">给新的 EDX 单元起个短名字，比如 S2、M2、FP2。</p>' +
      '<form id="add-unit-form" autocomplete="off">' +
      '<div class="field"><label for="unit-name-input">单元名 <span>Unit name</span></label><input id="unit-name-input" maxlength="24" placeholder="例如 S2" required></div>' +
      '<p class="form-error" id="unit-error"></p>' +
      '<div class="modal-actions">' +
      '<button type="button" class="btn secondary" data-action="close-modal">取消</button>' +
      '<button type="submit" class="btn primary" id="add-unit-save">创建</button>' +
      '</div></form></div></div>';
    bindOverlay();
    var form = document.getElementById('add-unit-form');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var name = document.getElementById('unit-name-input').value.trim();
      var errEl = document.getElementById('unit-error');
      if (!name) { errEl.textContent = '请填写单元名'; return; }
      var btn = document.getElementById('add-unit-save');
      btn.disabled = true;
      try {
        var data = await api('api/units', { method: 'POST', body: { name: name } });
        state.units.push(data.unit);
        closeModal();
        state.search = '';
        state.statusFilter = 'all';
        closeSidebar();
        window.location.hash = '#/u/' + data.unit.id;
        toast('已创建 ' + data.unit.name);
      } catch (err) {
        errEl.textContent = err.message || '创建失败';
        btn.disabled = false;
      }
    });
    window.setTimeout(function () { var t = document.getElementById('unit-name-input'); if (t) t.focus(); }, 40);
  }

  function openPasswordModal() {
    var root = document.getElementById('modal-root');
    root.innerHTML = '<div class="overlay center"><div class="dialog" role="dialog" aria-modal="true" aria-labelledby="pw-dialog-title">' +
      '<div class="eyebrow">SECURITY</div><h2 id="pw-dialog-title">修改访问密码</h2>' +
      '<p class="hint">至少 8 位。修改后，其他设备上的登录会失效。</p>' +
      '<form id="pw-form" autocomplete="off">' +
      '<div class="field"><label for="pw-current">当前密码 <span>Current</span></label><input id="pw-current" type="password" autocomplete="current-password"></div>' +
      '<div class="field"><label for="pw-new">新密码 <span>New password</span></label><input id="pw-new" type="password" autocomplete="new-password"></div>' +
      '<div class="field"><label for="pw-confirm">再输一次 <span>Confirm</span></label><input id="pw-confirm" type="password" autocomplete="new-password"></div>' +
      '<p class="form-error" id="pw-error"></p>' +
      '<div class="modal-actions"><button type="button" class="btn secondary" data-action="close-modal">取消</button>' +
      '<button type="submit" class="btn primary" id="pw-save">保存新密码</button></div>' +
      '</form></div></div>';
    bindOverlay();
    var form = document.getElementById('pw-form');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var current = document.getElementById('pw-current').value;
      var next = document.getElementById('pw-new').value;
      var confirmPw = document.getElementById('pw-confirm').value;
      var errEl = document.getElementById('pw-error');
      if (next.length < 8) { errEl.textContent = '新密码至少 8 位'; return; }
      if (next !== confirmPw) { errEl.textContent = '两次输入的新密码不一致'; return; }
      var btn = document.getElementById('pw-save');
      btn.disabled = true;
      try {
        var data = await api('api/password', { method: 'POST', body: { current_password: current, new_password: next } });
        state.csrf = data.csrf;
        closeModal();
        toast('密码已修改');
      } catch (err) {
        errEl.textContent = err.message || '修改失败';
        btn.disabled = false;
      }
    });
    window.setTimeout(function () { var t = document.getElementById('pw-current'); if (t) t.focus(); }, 40);
  }

  async function logout() {
    try { await api('api/logout', { method: 'POST' }); } catch (err) { /* already logged out or expired */ }
    showLogin('');
  }

  function showLogin(message) {
    state.authed = false;
    state.csrf = '';
    state.units = [];
    state.papers = [];
    state.statuses = [];
    state.months = [];
    state.variants = [];
    state.years = [];
    state.sidebarOpen = false;
    closeModal();
    document.title = '私人空间 · 登录';
    var root = document.getElementById('root');
    root.innerHTML = '<div class="login-screen"><div class="login-card">' +
      '<div class="login-logo">' + icon('lock') + '</div>' +
      '<h1 class="login-title">私人空间</h1>' +
      '<p class="login-sub">输入访问密码，进入你的 Past Paper Tracker。</p>' +
      '<form id="login-form" autocomplete="off">' +
      '<label class="login-label" for="login-password">访问密码</label>' +
      '<input class="login-input" id="login-password" type="password" autocomplete="current-password" required>' +
      '<button class="login-btn" type="submit" id="login-btn">进入</button>' +
      '<p class="login-error" id="login-error">' + esc(message || '') + '</p>' +
      '</form>' +
      '<div class="login-foot"><span>' + icon('lock') + '仅自己可见</span><span>Private Space</span></div>' +
      '</div></div>';
    var form = document.getElementById('login-form');
    var input = document.getElementById('login-password');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var errorEl = document.getElementById('login-error');
      var btn = document.getElementById('login-btn');
      var password = input.value;
      if (!password) { errorEl.textContent = '请输入密码'; return; }
      btn.disabled = true;
      btn.textContent = '验证中…';
      errorEl.textContent = '';
      try {
        var data = await api('api/login', { method: 'POST', body: { password: password } });
        state.authed = true;
        state.csrf = data.csrf;
        await loadData();
      } catch (err) {
        errorEl.textContent = err.message || '登录失败';
        btn.disabled = false;
        btn.textContent = '进入';
        input.select();
      }
    });
    window.setTimeout(function () { input.focus(); }, 40);
  }

  async function loadData() {
    var data = await api('api/data');
    state.units = data.units || [];
    state.papers = data.papers || [];
    state.statuses = data.statuses || [];
    state.months = data.months || [];
    state.variants = data.variants || [];
    state.years = data.years || [];
    state.view = routeFromHash();
    renderApp();
  }

  async function boot() {
    var root = document.getElementById('root');
    root.innerHTML = '<div class="boot-screen"><div class="spinner" role="status" aria-label="加载中"></div></div>';
    try {
      var me = await api('api/me');
      if (me.authenticated) {
        state.authed = true;
        state.csrf = me.csrf;
        await loadData();
      } else {
        showLogin('');
      }
    } catch (err) {
      showLogin(err.message || '无法连接服务器，请刷新页面重试');
    }
  }

  window.addEventListener('hashchange', function () {
    if (!state.authed) return;
    state.view = routeFromHash();
    state.search = '';
    state.statusFilter = 'all';
    state.sidebarOpen = false;
    renderApp();
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      var modalRoot = document.getElementById('modal-root');
      if (modalRoot && modalRoot.children.length) closeModal();
    }
  });

  boot();
})();
