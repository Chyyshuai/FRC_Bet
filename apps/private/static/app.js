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
    studyPlan: null,
    view: 'edx',
    search: '',
    filters: emptyFilters(),
    filterMenu: null,
    completedFrom: '',
    completedTo: '',
    sort: 'term_desc',
    sidebarOpen: false
  };

  var FILTER_COLUMNS = ['unit', 'year', 'month', 'variant', 'status', 'score', 'completed', 'notes'];

  function emptyFilters() {
    return { unit: [], year: [], month: [], variant: [], status: [], score: [], completed: [], notes: [] };
  }

  function resetColumnFilters() {
    state.filters = emptyFilters();
    state.completedFrom = '';
    state.completedTo = '';
    state.filterMenu = null;
  }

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
    sun: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.4 4.4l1.4 1.4M18.2 18.2l1.4 1.4M2.5 12h2M19.5 12h2M4.4 19.6l1.4-1.4M18.2 5.8l1.4-1.4"/></svg>',
    target: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><path d="M12 1.8v3M12 19.2v3M1.8 12h3M19.2 12h3"/></svg>',
    download: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3.5v11M7 10l5 5 5-5M4.5 20h15"/></svg>',
    calendar: '<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2.5"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>'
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

  function filterValue(paper, col) {
    if (col === 'unit') return paper.unit_id === null || paper.unit_id === undefined ? '' : String(paper.unit_id);
    if (col === 'year') return paper.year === null || paper.year === undefined ? 'none' : String(paper.year);
    if (col === 'month') return paper.month || 'none';
    if (col === 'variant') return paper.variant || 'global';
    if (col === 'status') return paper.status || '';
    if (col === 'score') return String(paper.score || '').trim() ? 'has' : 'empty';
    if (col === 'completed') return String(paper.completed_on || '').trim() ? 'has' : 'empty';
    if (col === 'notes') return String(paper.notes || '').trim() ? 'has' : 'empty';
    return '';
  }

  function filterOptionLabel(col, value) {
    if (col === 'unit') {
      var unit = state.units.find(function (u) { return String(u.id) === String(value); });
      return unit ? unit.name : String(value);
    }
    if (col === 'year') return value === 'none' ? '未填年份' : String(value);
    if (col === 'month') {
      if (value === 'none') return '未填月份';
      var month = state.months.find(function (m) { return m.key === value; });
      return month ? month.label : String(value);
    }
    if (col === 'variant') {
      var variant = state.variants.find(function (v) { return v.key === value; });
      return variant ? variant.label : String(value);
    }
    if (col === 'status') {
      var status = state.statuses.find(function (s) { return s.key === value; });
      return status ? status.label : String(value);
    }
    if (col === 'score') return value === 'has' ? '已填分数' : '未填分数';
    if (col === 'completed') return value === 'has' ? '已填日期' : '未填日期';
    if (col === 'notes') return value === 'has' ? '有备注' : '无备注';
    return String(value);
  }

  function filterOptions(col) {
    if (col === 'unit') return state.units.map(function (u) { return [String(u.id), u.name]; });
    if (col === 'year') return state.years.map(function (y) { return [String(y), String(y)]; }).concat([['none', '未填']]);
    if (col === 'month') return state.months.map(function (m) { return [m.key, m.label]; }).concat([['none', '未填']]);
    if (col === 'variant') return state.variants.map(function (v) { return [v.key, v.label]; });
    if (col === 'status') return state.statuses.map(function (s) { return [s.key, s.label]; });
    if (col === 'score') return [['has', '已填分数'], ['empty', '未填分数']];
    if (col === 'completed') return [['has', '已填日期'], ['empty', '未填日期']];
    if (col === 'notes') return [['has', '有备注'], ['empty', '无备注']];
    return [];
  }

  function filterColumnLabel(col) {
    return { unit: '单元', year: '年份', month: '月份', variant: '卷别', status: 'Status', score: '分数', completed: '完成日期', notes: '备注' }[col] || col;
  }

  function hasActiveFilters() {
    for (var i = 0; i < FILTER_COLUMNS.length; i++) {
      var col = FILTER_COLUMNS[i];
      if ((state.filters[col] || []).length) return true;
    }
    return !!(state.completedFrom || state.completedTo);
  }

  function matchesAllFilters(paper) {
    for (var i = 0; i < FILTER_COLUMNS.length; i++) {
      var col = FILTER_COLUMNS[i];
      var selected = state.filters[col] || [];
      if (selected.length && selected.indexOf(filterValue(paper, col)) === -1) return false;
    }
    if (state.completedFrom || state.completedTo) {
      var day = paper.completed_on || '';
      if (!day) return false;
      if (state.completedFrom && day < state.completedFrom) return false;
      if (state.completedTo && day > state.completedTo) return false;
    }
    return true;
  }

  function visiblePapers() {
    var list = viewPapers();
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
    list = list.filter(matchesAllFilters);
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

  function optionCount(col, value) {
    return viewPapers().filter(function (p) { return filterValue(p, col) === value; }).length;
  }

  function columnFilterRowHTML(col, span) {
    var options = filterOptions(col);
    var selected = state.filters[col] || [];
    var html = '<tr class="column-filter-row"><td colspan="' + span + '">' +
      '<div class="filter-panel" data-filter-panel="' + esc(col) + '">' +
      '<div class="filter-panel-head"><div class="filter-panel-copy">' +
      '<strong class="filter-panel-title">筛选 · ' + esc(filterColumnLabel(col)) + '</strong>' +
      '<span class="filter-panel-hint">可多选同一列，不同列同时生效</span></div>' +
      '<button type="button" class="filter-clear-btn" data-action="clear-column-filter" data-col="' + esc(col) + '">清除本列</button></div>' +
      '<div class="filter-options">';
    options.forEach(function (option) {
      var key = option[0];
      var checked = selected.indexOf(key) !== -1;
      html += '<label class="filter-option' + (checked ? ' is-checked' : '') + '">' +
        '<input type="checkbox" data-filter-option="' + esc(col) + '" value="' + esc(key) + '"' + (checked ? ' checked' : '') + '>' +
        '<span>' + esc(option[1]) + '</span><span class="filter-count">' + optionCount(col, key) + '</span></label>';
    });
    html += '</div>';
    if (col === 'completed') {
      html += '<div class="filter-date-row"><span>完成日期范围</span>' +
        '<label>从 <input type="date" data-filter-date="completedFrom" value="' + esc(state.completedFrom) + '"></label>' +
        '<label>到 <input type="date" data-filter-date="completedTo" value="' + esc(state.completedTo) + '"></label>' +
        '</div>';
    }
    html += '</div></td></tr>';
    return html;
  }

  function filterChipsHTML() {
    var chips = '';
    FILTER_COLUMNS.forEach(function (col) {
      var selected = state.filters[col] || [];
      if (!selected.length) return;
      var labels = selected.map(function (value) { return filterOptionLabel(col, value); });
      var text = filterColumnLabel(col) + '：' + (labels.length > 2 ? labels.slice(0, 2).join('、') + ' +' + (labels.length - 2) : labels.join('、'));
      chips += '<button type="button" class="filter-chip" data-action="clear-column-filter" data-col="' + esc(col) + '" title="点击清除这一列的筛选">' +
        esc(text) + ' <span class="filter-chip-x" aria-hidden="true">×</span></button>';
    });
    if (state.completedFrom || state.completedTo) {
      chips += '<button type="button" class="filter-chip" data-action="clear-date-range" title="点击清除日期范围">' +
        '完成日期：' + esc((state.completedFrom || '最早') + ' → ' + (state.completedTo || '最晚')) +
        ' <span class="filter-chip-x" aria-hidden="true">×</span></button>';
    }
    if (!chips) return '';
    return '<span class="filter-chips-label">当前筛选</span>' + chips +
      '<button type="button" class="filter-clear-all" data-action="clear-filters">清除全部</button>';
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
      '<select id="sort-select" class="tool-select" aria-label="排序">' + sortOptions() + '</select>' +
      '<span id="result-count" class="result-count"></span>' +
      '<button type="button" class="btn secondary" data-action="export-csv" title="把当前筛选结果导出为 CSV">' + icon('download') + '导出 CSV</button>' +
      '<div class="spacer"></div>' +
      (!isAll && unit ? '<button type="button" class="btn secondary goal-toolbar-btn" data-action="edit-goal" data-unit-id="' + unit.id + '">' + icon('target') + (unit.goal ? '修改目标' : '设定目标') + '</button>' : '') +
      '<button type="button" class="btn primary" data-action="new-paper">' + icon('plus') + '新建试卷</button>' +
      '</div>';
  }

  function goalMatchesPaper(goal, paper) {
    if (!goal) return true;
    if (paper.year === null || paper.year === undefined) return false;
    if (paper.year < goal.start_year || paper.year > goal.end_year) return false;
    if (goal.months && goal.months.length && goal.months.indexOf(paper.month || '') === -1) return false;
    if (goal.variants && goal.variants.length && goal.variants.indexOf(paper.variant || 'global') === -1) return false;
    return true;
  }

  function goalProgressFor(unit) {
    var goal = unit && unit.goal;
    if (!goal) return null;
    var matched = state.papers.filter(function (p) { return p.unit_id === unit.id && goalMatchesPaper(goal, p); });
    var finished = matched.filter(function (p) { return p.status === 'finished'; }).length;
    var target = goal.target_count === null || goal.target_count === undefined ? matched.length : Number(goal.target_count);
    var percent = target ? Math.min(100, Math.round(finished / target * 100)) : 0;
    return { finished: finished, matched: matched.length, target: target, percent: percent };
  }

  function goalSummary(goal) {
    if (!goal) return '';
    var years = goal.start_year + '–' + goal.end_year;
    if ((!goal.months || !goal.months.length) && (!goal.variants || !goal.variants.length) &&
        (goal.target_count === null || goal.target_count === undefined)) {
      return years + ' 所有卷子';
    }
    var parts = [years];
    if (goal.months && goal.months.length) {
      parts.push(goal.months.map(function (key) {
        var m = state.months.find(function (x) { return x.key === key; });
        return m ? m.key + ' 月' : key;
      }).join(' / '));
    }
    if (goal.variants && goal.variants.length) {
      parts.push(goal.variants.map(function (key) {
        return key === 'regional_a' ? 'A卷' : '全球卷';
      }).join(' / '));
    }
    if (goal.target_count !== null && goal.target_count !== undefined) parts.push('目标 ' + goal.target_count + ' 份');
    return parts.join(' · ');
  }

  var PLAN_WEEKDAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  var PLAN_WEEKDAYS_FULL = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];

  function plannerPad(n) { return (n < 10 ? '0' : '') + n; }

  function plannerDateKey(d) {
    return d.getFullYear() + '-' + plannerPad(d.getMonth() + 1) + '-' + plannerPad(d.getDate());
  }

  function plannerParseDate(text) {
    var raw = String(text || '').trim();
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
    if (!m) return null;
    var d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    if (isNaN(d.getTime()) || plannerDateKey(d) !== raw) return null;
    return d;
  }

  function plannerAddDays(d, days) {
    return new Date(d.getFullYear(), d.getMonth(), d.getDate() + days);
  }

  function plannerStartOfDay(d) {
    return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }

  function plannerShortDate(d) {
    return (d.getMonth() + 1) + '月' + d.getDate() + '日';
  }

  function plannerWeekday(d) { return PLAN_WEEKDAYS_FULL[d.getDay()]; }

  function plannerDaysBetween(a, b) {
    return Math.round((Date.UTC(b.getFullYear(), b.getMonth(), b.getDate()) -
      Date.UTC(a.getFullYear(), a.getMonth(), a.getDate())) / 86400000);
  }

  function plannerWeekdayIndex(d) { return ((d.getDay() + 6) % 7) + 1; }

  function plannerVariantShort(key) { return key === 'regional_a' ? 'A卷' : '全球卷'; }

  function plannerStatusLabel(key) {
    var item = state.statuses.find(function (s) { return s.key === key; });
    return item ? item.label : (key || '');
  }

  function plannerPaperTitle(p) {
    var year = p.year === null || p.year === undefined ? '年份未填' : p.year;
    var month = p.month ? p.month + ' 月' : '月份未填';
    return year + ' · ' + month + ' · ' + plannerVariantShort(p.variant);
  }

  function plannerPaperRel(p) {
    var year = p.year === null || p.year === undefined ? '—' : String(p.year).slice(-2);
    var month = p.month || '—';
    return year + '/' + month + (p.variant === 'regional_a' ? 'A' : '');
  }

  function plannerPaperSort(a, b) {
    var ay = a.year === null || a.year === undefined ? 0 : a.year;
    var by = b.year === null || b.year === undefined ? 0 : b.year;
    if (ay !== by) return ay - by;
    if ((a.month || '') !== (b.month || '')) return (a.month || '').localeCompare(b.month || '');
    var av = a.variant === 'regional_a' ? 1 : 0;
    var bv = b.variant === 'regional_a' ? 1 : 0;
    if (av !== bv) return av - bv;
    return a.id - b.id;
  }

  function plannerDuration(minutes) {
    var h = Math.floor(minutes / 60);
    var m = Math.round(minutes % 60);
    if (!h) return m + ' 分钟';
    return h + ' 小时' + (m ? ' ' + m + ' 分钟' : '');
  }

  function buildStudyPlan() {
    var cfg = state.studyPlan;
    if (!cfg) return null;
    var now = new Date();
    var actualToday = plannerStartOfDay(now);
    // Late-night visitors should see tomorrow's plan, not a fresh list of papers to start at 21:00.
    var start = now.getHours() >= 20 ? plannerAddDays(actualToday, 1) : actualToday;
    var actualTodayKey = plannerDateKey(actualToday);
    var startKey = plannerDateKey(start);
    var exams = {};
    var examDayKeys = {};
    state.units.forEach(function (u) {
      var d = plannerParseDate((cfg.exam_dates || {})[String(u.id)]);
      if (d) { exams[u.id] = d; examDayKeys[plannerDateKey(d)] = true; }
    });
    var examDates = Object.keys(exams).map(function (id) { return exams[id]; });
    var warnings = [];
    if (!examDates.length) {
      return { emptyExams: true, warnings: ['还没有填写考试日期，暂时无法排计划。'], actualToday: actualToday, start: start };
    }
    var maxExam = examDates.reduce(function (a, b) { return b.getTime() > a.getTime() ? b : a; }, examDates[0]);
    var mpp = Number(cfg.minutes_per_paper) > 0 ? Number(cfg.minutes_per_paper) : 90;
    var startYear = Number(cfg.start_year) || 2023;
    var weekdayMinutes = cfg.weekday_minutes || {};
    var days = [];
    var byKey = {};
    for (var cur = new Date(start.getTime()); cur.getTime() <= maxExam.getTime(); cur = plannerAddDays(cur, 1)) {
      var wd = plannerWeekdayIndex(cur);
      var day = {
        date: new Date(cur.getTime()), key: plannerDateKey(cur), weekday: wd,
        examDay: !!examDayKeys[plannerDateKey(cur)],
        minutes: Math.max(0, Number(weekdayMinutes[String(wd)]) || 0),
        tasks: [], examUnits: []
      };
      days.push(day);
      byKey[day.key] = day;
    }
    state.units.forEach(function (u) {
      if (exams[u.id]) {
        var examDay = byKey[plannerDateKey(exams[u.id])];
        if (examDay) examDay.examUnits.push(u);
      }
    });

    var scopePapers = state.papers.filter(function (p) {
      return p.year !== null && p.year !== undefined && p.year >= startYear;
    });
    var totalFinished = scopePapers.filter(function (p) { return p.status === 'finished'; }).length;
    var totalRemaining = scopePapers.length - totalFinished;
    var scheduled = 0;
    var unitPlans = [];

    state.units.forEach(function (u) {
      var exam = exams[u.id] || null;
      var all = scopePapers.filter(function (p) { return p.unit_id === u.id; });
      var finished = all.filter(function (p) { return p.status === 'finished'; }).length;
      var remaining = all.filter(function (p) { return p.status !== 'finished'; }).sort(plannerPaperSort);
      var eligibleDays = [];
      if (exam) {
        eligibleDays = days.filter(function (d) {
          return d.date.getTime() < exam.getTime() && !d.examDay && d.minutes >= mpp;
        });
      }
      var assigned = 0;
      if (!exam && remaining.length) {
        warnings.push(u.name + '：还没有考试日期，这 ' + remaining.length + ' 份还没排入。');
      } else if (exam && remaining.length && !eligibleDays.length) {
        warnings.push(u.name + '：考试前已经没有可安排整块时间的日子了。');
      }
      if (eligibleDays.length && remaining.length) {
        for (var i = 1; i <= eligibleDays.length; i++) {
          var target = Math.round(remaining.length * i / eligibleDays.length);
          while (assigned < target) {
            var taskDay = eligibleDays[i - 1];
            taskDay.tasks.push({ paper: remaining[assigned], unit: u });
            assigned += 1;
            scheduled += 1;
          }
        }
      }
      unitPlans.push({
        unit: u, exam: exam, total: all.length, finished: finished,
        remaining: remaining.length, assigned: assigned,
        daysLeft: exam ? plannerDaysBetween(actualToday, exam) : null
      });
    });

    days.forEach(function (day) {
      day.tasks.sort(function (a, b) {
        var ai = state.units.indexOf(a.unit), bi = state.units.indexOf(b.unit);
        if (ai !== bi) return ai - bi;
        return plannerPaperSort(a.paper, b.paper);
      });
      day.minutesUsed = day.tasks.length * mpp;
      if (day.tasks.length && day.minutesUsed > day.minutes) {
        warnings.push(plannerShortDate(day.date) + '：需要 ' + day.minutesUsed + ' 分钟，但当天只填了 ' + day.minutes + ' 分钟可用。');
      }
    });

    var startDay = byKey[startKey] || null;
    var upcoming = days.slice(0, 7);
    var examSummaries = unitPlans.filter(function (up) { return !!up.exam; })
      .sort(function (a, b) { return a.exam.getTime() - b.exam.getTime(); });

    return {
      emptyExams: false, actualToday: actualToday, todayKey: actualTodayKey,
      start: start, startKey: startKey, focus: startDay, upcoming: upcoming,
      days: days, unitPlans: unitPlans, examSummaries: examSummaries,
      warnings: warnings, mpp: mpp, startYear: startYear,
      totalScope: scopePapers.length, totalFinished: totalFinished,
      totalRemaining: totalRemaining, scheduled: scheduled
    };
  }

  function studyPlanEmptyHTML() {
    return '<section class="study-plan is-empty" aria-label="学习计划">' +
      '<div class="study-plan-copy"><div class="eyebrow">' + icon('calendar') + ' STUDY PLANNER</div>' +
      '<div class="study-plan-title">把考试日期和课表变成每日计划</div>' +
      '<p class="study-plan-sub">填好每门考试日期和每周可用时间，网站会根据你的刷题进度算出每天该刷哪些卷子。</p></div>' +
      '<button type="button" class="btn primary" data-action="edit-plan">' + icon('calendar') + '设置学习计划</button></section>';
  }

  function studyPlanWarningsHTML(warnings) {
    if (!warnings || !warnings.length) return '';
    return '<div class="plan-warnings"><strong>计划提醒</strong><ul>' +
      warnings.map(function (w) { return '<li>' + esc(w) + '</li>'; }).join('') +
      '</ul></div>';
  }

  function studyPlanExamCardsHTML(plan) {
    return plan.examSummaries.map(function (up) {
      var d = up.daysLeft;
      var when;
      if (d > 1) when = '还有 <strong>' + d + '</strong> 天';
      else if (d === 1) when = '明天考试';
      else if (d === 0) when = '今天考试';
      else when = '考试已结束';
      var pct = up.total ? Math.round(up.finished / up.total * 100) : 0;
      var cls = 'plan-exam-card' + (d >= 0 && d <= 3 ? ' is-urgent' : '');
      return '<div class="' + cls + '">' +
        '<div class="plan-exam-head">' + unitBadge(up.unit) +
        '<span class="plan-exam-date">' + plannerShortDate(up.exam) + ' · ' + plannerWeekday(up.exam) + '</span></div>' +
        '<div class="plan-exam-days">' + when + '</div>' +
        '<div class="plan-exam-progress" role="img" aria-label="已刷 ' + up.finished + ' / ' + up.total + '"><span style="width:' + pct + '%"></span></div>' +
        '<div class="plan-exam-count">已刷 <strong>' + up.finished + '</strong> / ' + up.total +
        (up.remaining ? ' · 还剩 ' + up.remaining + ' 份' : ' · 已完成') + '</div></div>';
    }).join('');
  }

  function studyPlanTaskHTML(task, mpp) {
    var p = task.paper;
    return '<div class="plan-task-row">' +
      '<button type="button" class="plan-task-main" data-action="edit-paper" data-id="' + p.id + '" title="打开试卷详情">' +
      unitBadge(task.unit) +
      '<span class="plan-task-copy"><strong>' + esc(plannerPaperTitle(p)) + '</strong>' +
      '<span>' + esc(plannerStatusLabel(p.status)) + (p.score ? ' · ' + esc(p.score) + ' 分' : '') + '</span></span>' +
      '</button>' +
      '<span class="plan-task-min">' + mpp + ' 分钟</span>' +
      '<button type="button" class="plan-task-done" data-action="plan-complete" data-id="' + p.id + '" title="把这份试卷标记为已完成">完成</button>' +
      '</div>';
  }

  function studyPlanHTML(plan) {
    if (!state.studyPlan) return studyPlanEmptyHTML();
    if (!plan || plan.emptyExams) {
      return '<section class="study-plan is-empty" aria-label="学习计划">' +
        '<div class="study-plan-copy"><div class="eyebrow">' + icon('calendar') + ' STUDY PLANNER</div>' +
        '<div class="study-plan-title">还差考试日期</div>' +
        '<p class="study-plan-sub">填写考试日期和每周可用时间后，就能生成每天的刷卷计划。</p>' +
        studyPlanWarningsHTML(plan ? plan.warnings : []) + '</div>' +
        '<button type="button" class="btn primary" data-action="edit-plan">' + icon('calendar') + '设置学习计划</button></section>';
    }

    var html = '<section class="study-plan" aria-label="每日学习计划">' +
      '<div class="study-plan-head"><div class="study-plan-copy"><div class="eyebrow">' + icon('calendar') + ' STUDY PLANNER</div>' +
      '<div class="study-plan-title">每天刷哪些卷子</div>' +
      '<p class="study-plan-sub">按考试日期和课表自动排 · 点「完成」或在表格里改 Status，计划会立刻重排。</p></div>' +
      '<div class="study-plan-actions"><span class="study-plan-scope">' + esc(plan.startYear) + ' 年起 · 已完成 <strong>' + plan.totalFinished + '</strong> / ' + plan.totalScope + ' 份</span>' +
      '<button type="button" class="btn secondary" data-action="edit-plan">' + icon('calendar') + '计划设置</button></div></div>' +
      '<div class="plan-exam-grid">' + studyPlanExamCardsHTML(plan) + '</div>';

    var focus = plan.focus;
    if (!focus) {
      html += '<div class="plan-focus"><div class="plan-focus-head"><strong class="plan-focus-title">学习计划</strong>' +
        '<span class="plan-focus-date">所有考试已经结束</span></div>' +
        '<div class="plan-focus-empty">考试结束了，去排行榜看看战绩吧。</div></div>';
    } else {
      var isToday = focus.key === plan.todayKey;
      var dateLabel = plannerShortDate(focus.date) + ' · ' + plannerWeekday(focus.date);
      var rowTitle = isToday ? '今日计划' : '下一学习日';
      var examNote = focus.examUnits.length
        ? '<span class="plan-focus-exam">' + focus.examUnits.map(function (u) { return esc(u.name); }).join('、') + ' 考试日</span>'
        : '';
      var loadText = focus.tasks.length ? plannerDuration(focus.tasks.length * plan.mpp) : '';
      html += '<div class="plan-focus"><div class="plan-focus-head">' +
        '<strong class="plan-focus-title">' + rowTitle + '</strong>' +
        '<span class="plan-focus-date">' + dateLabel + '</span>' + examNote +
        (loadText ? '<span class="plan-focus-load">约 ' + loadText + ' · ' + focus.tasks.length + ' 份</span>' : '') +
        '</div>';
      if (focus.tasks.length) {
        html += '<div class="plan-task-list">' + focus.tasks.map(function (t) { return studyPlanTaskHTML(t, plan.mpp); }).join('') + '</div>';
      } else if (focus.examUnits.length) {
        html += '<div class="plan-focus-empty">考试日不安排新卷，先专心考试；考完可以复习错题。</div>';
      } else {
        html += '<div class="plan-focus-empty">这一天没有安排新卷，可以复习错题或者休息。</div>';
      }
      html += '</div>';
    }

    if (plan.upcoming.length) {
      html += '<details class="plan-upcoming" open><summary>接下来 7 天 <span>含到考前的每日任务</span></summary><div class="plan-week-grid">' +
        plan.upcoming.map(function (day) {
          var cls = 'plan-day-cell' + (focus && day.key === focus.key ? ' is-focus' : '') +
            (day.examUnits.length ? ' is-exam' : '') + (!day.tasks.length ? ' is-rest' : '');
          var body;
          if (day.examUnits.length) {
            body = '<div class="plan-day-exam">' + day.examUnits.map(function (u) { return esc(u.name); }).join('、') + ' 考试</div>';
          } else if (day.tasks.length) {
            body = day.tasks.map(function (t) {
              return '<span class="plan-day-tag" title="' + esc(plannerPaperTitle(t.paper)) + '">' +
                esc(t.unit.name) + ' ' + esc(plannerPaperRel(t.paper)) + '</span>';
            }).join('');
          } else {
            body = '<div class="plan-day-resttext">休息 / 复习</div>';
          }
          return '<div class="' + cls + '"><div class="plan-day-top"><strong>' + plannerShortDate(day.date) + '</strong><span>' +
            plannerWeekday(day.date) + '</span></div><div class="plan-day-tags">' + body + '</div></div>';
        }).join('') + '</div></details>';
    }

    html += studyPlanWarningsHTML(plan.warnings);
    if (plan.totalRemaining > plan.scheduled) {
      html += '<p class="plan-foot">已排入 ' + plan.scheduled + ' / ' + plan.totalRemaining + ' 份未完成卷子；未排入的部分会在补充设置后出现。</p>';
    } else {
      html += '<p class="plan-foot">已排入 ' + plan.scheduled + ' / ' + plan.totalRemaining + ' 份未完成卷子。每天 20:00 后这里会自动显示下一天的计划；考试当天不排新卷。</p>';
    }
    return html + '</section>';
  }

  function unitGoalCardHTML(unit) {
    if (!unit) return '';
    var goal = unit.goal;
    if (!goal) {
      return '<div class="goal-card is-unset">' +
        '<div class="goal-card-main"><span class="goal-card-icon">' + icon('target') + '</span>' +
        '<div><div class="eyebrow">UNIT GOAL</div>' +
        '<div class="goal-title">给 ' + esc(unit.name) + ' 设一个目标</div>' +
        '<p class="goal-desc">例如「2023–2026 所有卷子」。点上方「设定目标」开始。</p></div></div>' +
        '</div>';
    }
    var progress = goalProgressFor(unit);
    return '<div class="goal-card' + (progress.percent >= 100 ? ' is-done' : '') + '">' +
      '<div class="goal-card-head"><div class="goal-card-main"><span class="goal-card-icon">' + icon('target') + '</span>' +
      '<div><div class="eyebrow">UNIT GOAL</div><div class="goal-title">' + esc(goalSummary(goal)) + '</div></div></div></div>' +
      '<div class="goal-progress-line"><div class="goal-progress" role="img" aria-label="目标进度 ' + progress.finished + ' / ' + progress.target + '"><span style="width:' + progress.percent + '%"></span></div>' +
      '<strong class="goal-percent">' + progress.percent + '%</strong></div>' +
      '<div class="goal-meta">已完成 <strong>' + progress.finished + '</strong> / ' + progress.target + ' 份' +
      ' · 范围内已录入 ' + progress.matched + ' 份' + (goal.target_count === null || goal.target_count === undefined ? '（自动目标）' : '') +
      ' · 仅 Status 为「已完成 · Done」计入进度</div></div>';
  }

  function extraHTML() {
    if (state.view !== 'edx') return unitGoalCardHTML(activeUnit());
    var plan = buildStudyPlan();
    var goalUnits = state.units.filter(function (u) { return !!u.goal; });
    var goalFinished = 0, goalTarget = 0;
    goalUnits.forEach(function (u) {
      var p = goalProgressFor(u);
      goalFinished += p.finished;
      goalTarget += p.target;
    });
    var cards = state.units.map(function (u) {
      var papers = state.papers.filter(function (p) { return p.unit_id === u.id; });
      var total = papers.length;
      var finished = papers.filter(function (p) { return p.status === 'finished'; }).length;
      var goal = goalProgressFor(u);
      var shownFinished = goal ? goal.finished : finished;
      var shownTotal = goal ? goal.target : total;
      var pct = shownTotal ? Math.min(100, Math.round(shownFinished / shownTotal * 100)) : 0;
      var meta = goal
        ? '目标 ' + shownFinished + ' / ' + shownTotal + ' · ' + pct + '%'
        : (total ? '已完成 ' + finished + ' / ' + total + ' · ' + pct + '%' : '还没有记录');
      var goalLine = u.goal ? '<div class="unit-card-goal">' + icon('target') + '<span>' + esc(goalSummary(u.goal)) + '</span></div>' : '';
      return '<button type="button" class="unit-card" data-action="goto-unit" data-unit-id="' + u.id + '" aria-label="打开 ' + esc(u.name) + ' 小表">' +
        '<div class="unit-card-top">' + unitBadge(u) + '<span class="unit-card-count">' + total + ' 份</span></div>' +
        goalLine +
        '<div class="unit-progress ' + (u.goal ? 'goal-progress-mini' : '') + '" role="img" aria-label="' + (u.goal ? '目标进度 ' : '已完成 ') + shownFinished + ' / ' + shownTotal + '"><span style="width:' + pct + '%"></span></div>' +
        '<div class="unit-card-meta">' + meta + '</div>' +
        '</button>';
    }).join('');
    var goalSummaryBar;
    if (goalUnits.length) {
      var pct = goalTarget ? Math.min(100, Math.round(goalFinished / goalTarget * 100)) : 0;
      goalSummaryBar = '<div class="goal-overview"><span class="goal-overview-label">' + icon('target') + ' 目标总进度</span>' +
        '<span><strong>' + goalFinished + '</strong> / ' + goalTarget + ' 份</span>' +
        '<span class="goal-overview-percent">' + pct + '%</span><span class="goal-overview-count">' + goalUnits.length + ' / ' + state.units.length + ' 个单元已设目标</span></div>';
    } else {
      goalSummaryBar = '<div class="goal-overview is-empty"><span class="goal-overview-label">' + icon('target') + ' 目标</span>' +
        '<span>还没有单元目标。点进任意单元，再点「设定目标」——比如 2023–2026 所有卷子。</span></div>';
    }
    return studyPlanHTML(plan) + goalSummaryBar + '<div class="overview" aria-label="单元概览">' + cards + '</div>';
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

    var span = isAll ? 9 : 8;
    var headerCols = [];
    if (isAll) headerCols.push(['unit', '单元', 'Unit']);
    headerCols = headerCols.concat([
      ['year', '年份', 'Year'],
      ['month', '月份', 'Month'],
      ['variant', '卷别', 'Paper'],
      ['score', '分数', 'Score'],
      ['completed', '完成日期', 'Completed'],
      ['status', 'Status', ''],
      ['notes', '备注', 'Notes']
    ]);
    var head = '<thead><tr>' + headerCols.map(function (col) {
      var key = col[0];
      var active = (state.filters[key] || []).length;
      if (key === 'completed') active += (state.completedFrom ? 1 : 0) + (state.completedTo ? 1 : 0);
      var open = state.filterMenu === key;
      return '<th scope="col" class="filter-th' + (active ? ' has-filter' : '') + (open ? ' is-open' : '') + '">' +
        '<button type="button" class="th-button" data-action="column-filter" data-col="' + key + '" aria-expanded="' + (open ? 'true' : 'false') + '" title="点击筛选' + esc(col[1]) + '">' +
        esc(col[1]) + (col[2] ? ' <span class="th-en">' + esc(col[2]) + '</span>' : '') +
        '<span class="th-filter-indicator" aria-hidden="true">' + (active ? active : '▾') + '</span></button></th>';
    }).join('') + '<th></th></tr>' +
      (state.filterMenu && (isAll || state.filterMenu !== 'unit') ? columnFilterRowHTML(state.filterMenu, span) : '') +
      '</thead>';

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

    var table = '<table class="db-table' + (isAll ? '' : ' unit-view') + '">' + cols + head + '<tbody>' + rows +
      '<tr class="add-row"><td colspan="' + span + '"><button type="button" class="add-row-btn" data-action="new-paper">' + icon('plus') + '新建</button></td></tr>' +
      '</tbody></table>';
    return table;
  }

  function resultCountText() {
    var totalInView = viewPapers().length;
    var shown = visiblePapers().length;
    var filtering = state.search.trim() !== '' || hasActiveFilters();
    return filtering ? (shown + ' / ' + totalInView + ' 份') : ('共 ' + shown + ' 份');
  }

  function updateViewAreas() {
    var chips = document.getElementById('filter-chips');
    if (chips) chips.innerHTML = filterChipsHTML();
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
      '<div id="filter-chips" class="filter-chips"></div>' +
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
      if (action === 'column-filter') {
        var filterCol = actionEl.getAttribute('data-col');
        state.filterMenu = state.filterMenu === filterCol ? null : filterCol;
        updateViewAreas();
        return;
      }
      if (action === 'clear-column-filter') {
        var clearCol = actionEl.getAttribute('data-col');
        state.filters[clearCol] = [];
        if (clearCol === 'completed') { state.completedFrom = ''; state.completedTo = ''; }
        updateViewAreas();
        return;
      }
      if (action === 'clear-date-range') {
        state.completedFrom = '';
        state.completedTo = '';
        updateViewAreas();
        return;
      }
      if (action === 'clear-filters') {
        state.search = '';
        resetColumnFilters();
        var searchEl = document.getElementById('search-input');
        if (searchEl) searchEl.value = '';
        updateViewAreas();
        return;
      }
      if (action === 'export-csv') {
        exportCsv();
        return;
      }
      if (action === 'edit-goal') {
        event.preventDefault();
        openGoalModal(Number(actionEl.getAttribute('data-unit-id')));
        return;
      }
      if (action === 'edit-plan') {
        event.preventDefault();
        openPlanModal();
        return;
      }
      if (action === 'plan-complete') {
        event.preventDefault();
        completePlanTask(Number(actionEl.getAttribute('data-id')));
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
    if (!el) return;
    if (el.matches && el.matches('[data-filter-option]')) {
      var col = el.getAttribute('data-filter-option');
      var values = state.filters[col] || [];
      var index = values.indexOf(el.value);
      if (el.checked && index === -1) values.push(el.value);
      if (!el.checked && index !== -1) values.splice(index, 1);
      state.filters[col] = values;
      state.filterMenu = col;
      updateViewAreas();
      return;
    }
    if (el.matches && el.matches('[data-filter-date]')) {
      state[el.getAttribute('data-filter-date')] = el.value;
      state.filterMenu = 'completed';
      updateViewAreas();
      return;
    }
    if (el.matches && el.matches('[data-field]')) { handleFieldChange(el); return; }
    if (!el.id) return;
    if (el.id === 'sort-select') {
      state.sort = el.value;
      updateViewAreas();
      return;
    }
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

  async function completePlanTask(id) {
    var paper = state.papers.find(function (p) { return p.id === id; });
    if (!paper || paper.status === 'finished') return;
    var previous = paper.status;
    paper.status = 'finished';
    updateViewAreas();
    setSaveState('saving');
    try {
      var data = await api('api/papers/' + id, { method: 'PATCH', body: { status: 'finished' } });
      var index = state.papers.findIndex(function (p) { return p.id === id; });
      if (index !== -1) state.papers[index] = data.paper;
      setSaveState('saved');
      updateViewAreas();
      toast('已标记完成，今日计划已重排');
    } catch (err) {
      paper.status = previous;
      setSaveState('error');
      toast(err.message || '保存失败', 'error');
      updateViewAreas();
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
      resetColumnFilters();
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

  function csvCell(value) {
    return '"' + String(value === null || value === undefined ? '' : value).replace(/"/g, '""') + '"';
  }

  function exportCsv() {
    var rows = visiblePapers();
    if (!rows.length) {
      toast('当前没有可导出的试卷', 'error');
      return;
    }
    var header = ['单元', '年份', '月份', '卷别', '分数', '完成日期', 'Status', '备注'];
    var lines = [header.map(csvCell).join(',')];
    rows.forEach(function (p) {
      var month = state.months.find(function (m) { return m.key === p.month; });
      var variant = state.variants.find(function (v) { return v.key === (p.variant || 'global'); });
      var status = state.statuses.find(function (s) { return s.key === p.status; });
      lines.push([
        p.unit_name || '', p.year === null || p.year === undefined ? '' : p.year,
        p.month || '', variant ? variant.label : (p.variant || ''),
        p.score || '', p.completed_on || '', status ? status.label : (p.status || ''), p.notes || ''
      ].map(csvCell).join(','));
    });
    var blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8;' });
    var url = URL.createObjectURL(blob);
    var link = document.createElement('a');
    var unitName = state.view === 'edx' ? 'all-units' : (activeUnit() ? activeUnit().name : 'unit');
    link.href = url;
    link.download = 'past-papers-' + String(unitName).replace(/[^\w\u4e00-\u9fff-]+/g, '-') + '-' + new Date().toISOString().slice(0, 10) + '.csv';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
    toast('已导出 ' + rows.length + ' 条当前筛选结果');
  }

  function openGoalModal(unitId) {
    var unit = state.units.find(function (u) { return u.id === unitId; });
    if (!unit) return;
    var goal = unit.goal;
    var firstYear = state.years.length ? state.years[0] : 2023;
    var lastYear = state.years.length ? state.years[state.years.length - 1] : 2026;
    var start = goal ? goal.start_year : Math.min(Math.max(2023, firstYear), lastYear);
    var end = goal ? goal.end_year : Math.min(Math.max(2026, start), lastYear);
    var selectedMonths = goal ? (goal.months || []) : [];
    var selectedVariants = goal ? (goal.variants || []) : [];
    var targetValue = goal && goal.target_count !== null && goal.target_count !== undefined ? String(goal.target_count) : '';
    var yearSelect = function (id, selected) {
      return '<select id="' + id + '">' + state.years.map(function (y) {
        return '<option value="' + y + '"' + (Number(y) === Number(selected) ? ' selected' : '') + '>' + y + '</option>';
      }).join('') + '</select>';
    };
    var monthChecks = state.months.map(function (m) {
      return '<label class="check-pill"><input type="checkbox" name="goal-month" value="' + esc(m.key) + '"' +
        (selectedMonths.indexOf(m.key) !== -1 ? ' checked' : '') + '><span>' + esc(m.label) + '</span></label>';
    }).join('');
    var variantChecks = state.variants.map(function (v) {
      return '<label class="check-pill"><input type="checkbox" name="goal-variant" value="' + esc(v.key) + '"' +
        (selectedVariants.indexOf(v.key) !== -1 ? ' checked' : '') + '><span>' + esc(v.label) + '</span></label>';
    }).join('');
    var root = document.getElementById('modal-root');
    root.innerHTML = '<div class="overlay center"><div class="dialog goal-dialog" role="dialog" aria-modal="true" aria-labelledby="goal-dialog-title">' +
      '<div class="eyebrow">UNIT GOAL · ' + esc(unit.name) + '</div>' +
      '<h2 id="goal-dialog-title">设定目标</h2>' +
      '<p class="hint">选一个年份范围；范围里 Status 为「已完成 · Done」的试卷才算完成。例如只做 2023–2026 的全球卷。</p>' +
      '<form id="goal-form" autocomplete="off">' +
      '<div class="field-row"><div class="field"><label for="goal-start-year">起始年份 <span>From</span></label>' + yearSelect('goal-start-year', start) + '</div>' +
      '<div class="field"><label for="goal-end-year">结束年份 <span>To</span></label>' + yearSelect('goal-end-year', end) + '</div></div>' +
      '<div class="field"><label>月份 <span>不选 = 全部月份</span></label><div class="check-grid">' + monthChecks + '</div></div>' +
      '<div class="field"><label>卷别 <span>不选 = 全部卷别</span></label><div class="check-grid">' + variantChecks + '</div></div>' +
      '<div class="field"><label for="goal-target">目标份数 <span>留空 = 自动按范围内的试卷数</span></label>' +
      '<input id="goal-target" type="number" min="1" max="999" inputmode="numeric" placeholder="例如 12；留空就自动" value="' + esc(targetValue) + '"></div>' +
      '<p class="hint">自动目标：范围内已录入的试卷都算目标，之后新增的也会计入。填了目标份数则按你填的固定目标算。' +
      '<button type="button" class="link-btn" id="goal-preset">套用「2023–2026 全部卷子」</button></p>' +
      '<p class="form-error" id="goal-error"></p>' +
      '<div class="modal-actions">' +
      (unit.goal ? '<button type="button" class="btn danger-ghost" id="goal-clear">清除目标</button>' : '') +
      '<span style="flex:1"></span>' +
      '<button type="button" class="btn secondary" data-action="close-modal">取消</button>' +
      '<button type="submit" class="btn primary" id="goal-save">保存目标</button>' +
      '</div></form></div></div>';
    bindOverlay();

    var preset = document.getElementById('goal-preset');
    if (preset) {
      preset.addEventListener('click', function () {
        document.getElementById('goal-start-year').value = '2023';
        document.getElementById('goal-end-year').value = '2026';
        root.querySelectorAll('input[name="goal-month"], input[name="goal-variant"]').forEach(function (checkbox) { checkbox.checked = false; });
        document.getElementById('goal-target').value = '';
        document.getElementById('goal-error').textContent = '';
      });
    }
    var form = document.getElementById('goal-form');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var errEl = document.getElementById('goal-error');
      var saveBtn = document.getElementById('goal-save');
      var targetRaw = document.getElementById('goal-target').value.trim();
      if (targetRaw && (!/^\d+$/.test(targetRaw) || Number(targetRaw) < 1 || Number(targetRaw) > 999)) {
        errEl.textContent = '目标份数请填 1–999 的整数，留空则自动计算';
        return;
      }
      var payload = {
        start_year: Number(document.getElementById('goal-start-year').value),
        end_year: Number(document.getElementById('goal-end-year').value),
        months: Array.from(root.querySelectorAll('input[name="goal-month"]:checked')).map(function (x) { return x.value; }),
        variants: Array.from(root.querySelectorAll('input[name="goal-variant"]:checked')).map(function (x) { return x.value; }),
        target_count: targetRaw ? Number(targetRaw) : null
      };
      if (payload.start_year > payload.end_year) {
        errEl.textContent = '起始年份不能晚于结束年份';
        return;
      }
      try {
        errEl.textContent = '';
        saveBtn.disabled = true;
        var data = await api('api/units/' + unit.id + '/goal', { method: 'PUT', body: payload });
        unit.goal = data.goal;
        closeModal();
        renderApp();
        toast('目标已保存');
      } catch (err) {
        errEl.textContent = err.message || '保存失败';
        saveBtn.disabled = false;
      }
    });
    var clearBtn = document.getElementById('goal-clear');
    if (clearBtn) {
      clearBtn.addEventListener('click', async function () {
        if (!window.confirm('确定清除 ' + unit.name + ' 的目标吗？')) return;
        try {
          await api('api/units/' + unit.id + '/goal', { method: 'DELETE' });
          unit.goal = null;
          closeModal();
          renderApp();
          toast('已清除目标');
        } catch (err) {
          document.getElementById('goal-error').textContent = err.message || '清除失败';
        }
      });
    }
    window.setTimeout(function () { var t = document.getElementById('goal-start-year'); if (t) t.focus(); }, 40);
  }

  function openPlanModal() {
    var cfg = state.studyPlan || {};
    var examDates = cfg.exam_dates || {};
    var weekMins = cfg.weekday_minutes || {};
    var currentMpp = cfg.minutes_per_paper || 90;
    var currentStartYear = cfg.start_year || 2023;
    var fallbackMinutes = { '1': 270, '2': 270, '3': 270, '4': 270, '5': 360, '6': 360, '7': 360 };
    var unitFields = state.units.map(function (u) {
      return '<div class="field"><label for="plan-exam-' + u.id + '">' + esc(u.name) + ' 考试日期</label>' +
        '<input id="plan-exam-' + u.id + '" type="date" value="' + esc(examDates[String(u.id)] || '') + '"></div>';
    }).join('');
    var minuteFields = PLAN_WEEKDAYS.map(function (label, idx) {
      var key = String(idx + 1);
      var value = weekMins[key] === undefined ? fallbackMinutes[key] : weekMins[key];
      return '<label for="plan-min-' + key + '"><span>' + label + '</span>' +
        '<input id="plan-min-' + key + '" type="number" min="0" max="1440" step="10" inputmode="numeric" value="' + esc(value) + '"></label>';
    }).join('');
    var yearOpts = state.years.map(function (y) {
      return '<option value="' + y + '"' + (Number(y) === Number(currentStartYear) ? ' selected' : '') + '>' + y + '</option>';
    }).join('');
    var root = document.getElementById('modal-root');
    root.innerHTML = '<div class="overlay center"><div class="dialog goal-dialog plan-dialog" role="dialog" aria-modal="true" aria-labelledby="plan-dialog-title">' +
      '<div class="eyebrow">STUDY PLANNER</div>' +
      '<h2 id="plan-dialog-title">学习计划设置</h2>' +
      '<p class="hint">填好考试日期和每周可学习分钟。计划会用每天的空档来排卷子；如果某天有课，就少填一点。周一到周日按每周循环。</p>' +
      '<form id="plan-form" autocomplete="off">' +
      '<div class="plan-exam-fields">' + unitFields + '</div>' +
      '<div class="field"><label>每周可用分钟 <span>周一 → 周日；0 = 那天不排</span></label>' +
      '<div class="plan-week-inputs">' + minuteFields + '</div></div>' +
      '<div class="field-row"><div class="field"><label for="plan-minutes-per-paper">每份预计分钟 <span>默认 90</span></label>' +
      '<input id="plan-minutes-per-paper" type="number" min="10" max="600" step="5" inputmode="numeric" value="' + esc(currentMpp) + '"></div>' +
      '<div class="field"><label for="plan-start-year">统计起始年份</label><select id="plan-start-year">' + yearOpts + '</select></div></div>' +
      '<p class="hint">每天 20:00 后页面自动显示下一天的计划；考试当天默认不排新卷。改完保存后会立刻重排，不用刷新。</p>' +
      '<p class="form-error" id="plan-error"></p>' +
      '<div class="modal-actions"><span style="flex:1"></span>' +
      '<button type="button" class="btn secondary" data-action="close-modal">取消</button>' +
      '<button type="submit" class="btn primary" id="plan-save">保存计划</button></div>' +
      '</form></div></div>';
    bindOverlay();

    var form = document.getElementById('plan-form');
    form.addEventListener('submit', async function (event) {
      event.preventDefault();
      var errEl = document.getElementById('plan-error');
      var saveBtn = document.getElementById('plan-save');
      var payload = { exam_dates: {}, weekday_minutes: {}, minutes_per_paper: 0, start_year: 2023 };
      state.units.forEach(function (u) {
        var value = document.getElementById('plan-exam-' + u.id).value.trim();
        if (value) payload.exam_dates[String(u.id)] = value;
      });
      if (!Object.keys(payload.exam_dates).length) {
        errEl.textContent = '请至少填写一个考试日期';
        return;
      }
      for (var i = 1; i <= 7; i++) {
        var raw = document.getElementById('plan-min-' + i).value.trim();
        var minutes = Number(raw);
        if (!/^\d+$/.test(raw) || !Number.isInteger(minutes) || minutes < 0 || minutes > 1440) {
          errEl.textContent = '每周可用分钟请填 0–1440 的整数';
          return;
        }
        payload.weekday_minutes[String(i)] = minutes;
      }
      var mppRaw = document.getElementById('plan-minutes-per-paper').value.trim();
      var mpp = Number(mppRaw);
      if (!/^\d+$/.test(mppRaw) || mpp < 10 || mpp > 600) {
        errEl.textContent = '每份预计分钟请填 10–600 的整数';
        return;
      }
      payload.minutes_per_paper = mpp;
      payload.start_year = Number(document.getElementById('plan-start-year').value);
      try {
        errEl.textContent = '';
        saveBtn.disabled = true;
        var data = await api('api/study-plan', { method: 'PUT', body: payload });
        state.studyPlan = data.study_plan;
        closeModal();
        renderApp();
        toast('学习计划已保存，每日任务已重排');
      } catch (err) {
        errEl.textContent = err.message || '保存失败';
        saveBtn.disabled = false;
      }
    });
    window.setTimeout(function () {
      var first = state.units.length ? document.getElementById('plan-exam-' + state.units[0].id) : null;
      if (first) first.focus();
    }, 40);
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
        resetColumnFilters();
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
    state.studyPlan = data.study_plan || null;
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
    resetColumnFilters();
    state.sidebarOpen = false;
    renderApp();
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      var modalRoot = document.getElementById('modal-root');
      if (modalRoot && modalRoot.children.length) closeModal();
      else if (state.authed && state.filterMenu) { state.filterMenu = null; updateViewAreas(); }
    }
  });

  boot();
})();
