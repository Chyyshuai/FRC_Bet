(function () {
  'use strict';

  var state = null;
  var selectedScope = new URLSearchParams(window.location.search).get('event') || 'all';
  var authMode = 'login';
  var refreshing = false;
  var refreshTimer = null;
  var stateLoadedAt = 0;

  var ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  function esc(value) {
    return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ESC_MAP[ch];
    });
  }
  function $(id) { return document.getElementById(id); }

  function toast(message, kind) {
    var root = $('toast-root');
    if (!root) return;
    var el = document.createElement('div');
    el.className = 'toast' + (kind === 'error' ? ' error' : '');
    el.textContent = message;
    root.appendChild(el);
    window.setTimeout(function () {
      el.classList.add('out');
      window.setTimeout(function () { if (el.parentNode) el.parentNode.removeChild(el); }, 260);
    }, 3500);
  }

  function fmtTime(ts) {
    if (!ts) return '时间待定';
    try {
      return new Intl.DateTimeFormat('zh-CN', {
        timeZone: 'Asia/Shanghai', month: 'numeric', day: 'numeric',
        hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
      }).format(new Date(ts * 1000));
    } catch (e) {
      return new Date(ts * 1000).toLocaleString('zh-CN');
    }
  }

  function fmtDate(iso) {
    if (!iso) return '';
    var p = iso.split('-');
    return Number(p[1]) + '月' + Number(p[2]) + '日';
  }

  function fmtCountdown(seconds) {
    if (seconds <= 0) return '开赛了，等待结算';
    var h = Math.floor(seconds / 3600);
    var m = Math.floor((seconds % 3600) / 60);
    var s = Math.floor(seconds % 60);
    if (h > 0) return '还有 ' + h + ' 小时 ' + (m < 10 ? '0' : '') + m + ' 分';
    if (m > 0) return '还有 ' + m + ' 分 ' + (s < 10 ? '0' : '') + s + ' 秒';
    return '还有 ' + s + ' 秒';
  }

  function secondsTo(ts) {
    if (!state || !ts) return 0;
    var now = state.now + (Date.now() / 1000 - stateLoadedAt);
    return ts - now;
  }

  function sideLabel(side) { return side === 'red' ? '红方' : '蓝方'; }

  function setAuthError(message) {
    var el = $('auth-error');
    if (!el) return;
    el.textContent = message || '';
    el.hidden = !message;
  }

  function renderAuthArea() {
    var el = $('auth-area');
    if (!el) return;
    if (state && state.user) {
      el.innerHTML = '<span class="user-chip" title="当前登录用户">' + esc(state.user.username) + '</span>' +
        '<button type="button" class="text-button" data-action="logout">退出</button>';
    } else {
      el.innerHTML = '<button type="button" class="btn btn-ghost btn-sm" data-action="open-auth">登录 / 注册</button>';
    }
  }

  function renderHeroArt() {
    var el = $('hero-art');
    if (!el || !state) return;
    var first = state.window_matches && state.window_matches[0];
    if (first) {
      el.innerHTML =
        '<div class="art-card live-preview">' +
        '<div class="art-top"><span class="live-dot"></span>现在可预测 <span class="art-event">' + esc(first.event_code) + '</span></div>' +
        '<div class="art-match-code">' + esc(first.code) + ' <span>' + esc(first.label) + '</span></div>' +
        '<div class="art-duel">' +
        '<div class="art-team red"><span>RED</span><strong>' + first.red.join(' · ') + '</strong></div>' +
        '<div class="art-vs">VS</div>' +
        '<div class="art-team blue"><span>BLUE</span><strong>' + first.blue.join(' · ') + '</strong></div>' +
        '</div>' +
        '<div class="art-caption"><span>' + esc(fmtTime(first.scheduled_time)) + '</span><span data-countdown="' + first.scheduled_time + '">' + esc(fmtCountdown(secondsTo(first.scheduled_time))) + '</span></div>' +
        '</div>' +
        '<div class="art-chip chip-one">开赛前 2 小时内可猜</div>' +
        '<div class="art-chip chip-two">官方赛果 · 每小时结算</div>' +
        '<div class="art-grid" aria-hidden="true"></div>';
      return;
    }
    var ev = state.next_event;
    var next = state.next_match;
    var sub = '';
    if (next && next.scheduled_time) {
      sub = '<div class="art-caption"><span>下一场</span><span>' + esc(next.event_code) + ' · ' + esc(next.code) + '</span></div>' +
        '<div class="art-caption"><span>' + esc(fmtTime(next.scheduled_time)) + '</span><span data-countdown="' + next.scheduled_time + '">' + esc(fmtCountdown(secondsTo(next.scheduled_time))) + '</span></div>';
    } else if (ev) {
      sub = '<div class="art-caption"><span>下一场赛事</span><span>' + esc(ev.code) + '</span></div>' +
        '<div class="art-caption"><span>' + esc(fmtDate(ev.start_date)) + ' – ' + esc(fmtDate(ev.end_date)) + '</span><span>' + esc(ev.name) + '</span></div>' +
        '<div class="art-caption"><span>赛程尚未公布</span><span>公布后自动同步</span></div>';
    } else {
      sub = '<div class="art-caption"><span>还没有官方赛程</span><span>请稍后再来</span></div>';
    }
    el.innerHTML =
      '<div class="art-card quiet-preview">' +
      '<div class="art-top"><span class="live-dot muted-dot"></span>等待下一场比赛 <span class="art-event">' + (ev ? esc(ev.code) : '—') + '</span></div>' +
      '<div class="art-quiet-title">接下来两小时<br>暂时没有比赛</div>' + sub +
      '</div>' +
      '<div class="art-chip chip-one">两小时窗口</div>' +
      '<div class="art-chip chip-two">官宣赛程自动开放</div>' +
      '<div class="art-grid" aria-hidden="true"></div>';
  }

  function renderWindowMeta() {
    var sub = $('match-sub');
    var clock = $('window-clock');
    if (sub) {
      if (state.window_matches.length) {
        sub.textContent = '官方赛程里，' + state.window_matches.length + ' 场比赛将在接下来两小时内开始；开赛前可随时改选。';
      } else if (state.next_event) {
        sub.textContent = '官方赛程里，接下来两小时没有比赛。下一场赛事：' + state.next_event.code + ' · ' + state.next_event.name + '。';
      } else {
        sub.textContent = '官方赛程里，接下来两小时暂时没有比赛。';
      }
    }
    if (clock) {
      var mins = Math.round(state.window_seconds / 60);
      clock.textContent = '未来 ' + mins + ' 分钟 · 服务器 ' + fmtTime(state.now);
    }
    var h = $('hero-open-count');
    if (h) h.textContent = String(state.window_matches.length);
    var nudge = $('login-nudge');
    if (nudge) {
      if (!state.user && state.window_matches.length) {
        nudge.innerHTML = '<span><strong>登录后才会保存你的预测</strong> · 点任意一方会先弹出登录 / 注册</span>' +
          '<button type="button" class="link-button" data-action="open-auth">登录 / 注册</button>';
        nudge.className = 'login-nudge';
      } else {
        nudge.innerHTML = '';
        nudge.className = '';
      }
    }
  }

  function pickedHint(m) {
    if (!state.user) return '登录后即可保存预测';
    if (m.picked_side) return '你已选 ' + sideLabel(m.picked_side) + ' · 开赛前可点另一方改选';
    return '选你预测会获胜的一方';
  }

  function teamName(number) {
    var team = state.teams && state.teams[String(number)];
    return team ? (team.nickname || team.name || '') : '';
  }

  function matchCard(m) {
    function sideButton(side) {
      var selected = m.picked_side === side;
      var names = m[side].map(teamName).filter(Boolean);
      var namesHtml = names.length
        ? '<span class="side-names" title="' + esc(names.join(' · ')) + '">' + esc(names.join(' · ')) + '</span>'
        : '';
      return '<button type="button" class="side-button ' + side + (selected ? ' is-picked' : '') + '"' +
        ' data-action="pick" data-match-key="' + esc(m.key) + '" data-side="' + side + '"' +
        ' aria-pressed="' + (selected ? 'true' : 'false') + '"' +
        ' aria-label="预测' + sideLabel(side) + '获胜">' +
        '<span class="side-head"><span class="side-name"><i class="dot ' + side + '"></i>' + (side === 'red' ? 'RED · 红方' : 'BLUE · 蓝方') + '</span>' +
        '<span class="side-choice">' + (selected ? '✓ 已选' : '选这方') + '</span></span>' +
        '<span class="side-teams">' + m[side].join(' · ') + '</span>' +
        namesHtml +
        '</button>';
    }
    return '<article class="match-card" data-match-key="' + esc(m.key) + '">' +
      '<div class="match-top"><span class="match-left"><span class="match-code">' + esc(m.code) + '</span>' +
      '<span class="match-label">' + esc(m.label) + '</span></span>' +
      '<span class="event-badge">' + esc(m.event_code) + '</span></div>' +
      '<div class="match-time-row"><span>' + esc(fmtTime(m.scheduled_time)) + '（北京时间）</span>' +
      '<span class="countdown" data-countdown="' + m.scheduled_time + '">' + esc(fmtCountdown(secondsTo(m.scheduled_time))) + '</span></div>' +
      '<div class="duel">' + sideButton('red') + '<div class="vs">VS</div>' + sideButton('blue') + '</div>' +
      '<p class="card-hint">' + esc(pickedHint(m)) + '</p>' +
      '</article>';
  }

  function renderMatches() {
    var grid = $('window-matches');
    var empty = $('window-empty');
    if (!grid || !empty) return;
    var matches = state.window_matches;
    grid.innerHTML = matches.map(matchCard).join('');
    grid.hidden = matches.length === 0;
    empty.hidden = matches.length !== 0;
    if (!matches.length) {
      var ev = state.next_event;
      var html = '<div class="empty-icon">◷</div><h3>接下来两小时没有可预测的比赛</h3>';
      if (state.next_match && state.next_match.scheduled_time) {
        html += '<p>下一场：<strong>' + esc(state.next_match.event_code) + ' ' + esc(state.next_match.code) + '</strong> · ' + esc(fmtTime(state.next_match.scheduled_time)) +
          '，距现在还有 <span data-countdown="' + state.next_match.scheduled_time + '">' + esc(fmtCountdown(secondsTo(state.next_match.scheduled_time))) + '</span>。开赛前 2 小时内才会开放预测。</p>';
      } else if (ev) {
        html += '<p>下一场赛事：<strong>' + esc(ev.code) + ' · ' + esc(ev.name) + '</strong>，' + esc(fmtDate(ev.start_date)) + ' – ' + esc(fmtDate(ev.end_date)) + '。官方还没有公布比赛时间，赛程同步后会在这里出现。</p>';
      } else {
        html += '<p>官方赛程尚未同步，请稍后刷新。</p>';
      }
      html += '<p class="empty-foot">只显示官方赛程中未来 2 小时开始的比赛；不会随机生成或模拟赛果。</p>';
      empty.innerHTML = html;
    }
  }

  function renderNextPreview() {
    var el = $('next-preview');
    if (!el) return;
    var n = state.next_match;
    if (!n || !n.scheduled_time) { el.innerHTML = ''; return; }
    el.innerHTML = '<div class="next-preview">' +
      '<span class="next-mark">NEXT</span>' +
      '<span class="next-text"><strong>' + esc(n.event_code) + ' · ' + esc(n.code) + '</strong> ' + esc(n.label) +
      ' <span class="muted">' + esc(fmtTime(n.scheduled_time)) + ' · ' + n.red.join(' / ') + ' vs ' + n.blue.join(' / ') + '</span></span>' +
      '<span class="next-countdown" data-countdown="' + n.scheduled_time + '">' + esc(fmtCountdown(secondsTo(n.scheduled_time))) + '</span></div>';
  }

  function renderRecent() {
    var wrap = $('recent-wrap');
    if (!wrap) return;
    if (!state.recent.length) { wrap.innerHTML = ''; return; }
    var rows = state.recent.map(function (m) {
      var result = '';
      if (m.picked_side) {
        if (m.prediction_status === 'won') result = '<span class="pick-tag won">你猜' + sideLabel(m.picked_side) + ' · 猜中 +' + m.prediction_points + '</span>';
        else if (m.prediction_status === 'lost') result = '<span class="pick-tag lost">你猜' + sideLabel(m.picked_side) + ' · 未中</span>';
        else if (m.prediction_status === 'void') result = '<span class="pick-tag void">平局 · 不计分</span>';
        else result = '<span class="pick-tag pending-pick">你猜' + sideLabel(m.picked_side) + ' · 待结算</span>';
      } else {
        result = '<span class="pick-tag none">未参与</span>';
      }
      var score = (m.red_score !== null && m.blue_score !== null) ? m.red_score + ' – ' + m.blue_score : '—';
      return '<div class="recent-row"><div class="recent-main">' +
        '<span class="match-code">' + esc(m.code) + '</span><span class="recent-label">' + esc(m.event_code) + ' · ' + esc(m.label) + '</span>' +
        '<span class="winner-tag ' + esc(m.winner || '') + '">' + (m.winner === 'tie' ? '平局' : sideLabel(m.winner) + '胜') + '</span>' +
        '<span class="recent-score">' + esc(score) + '</span></div>' +
        '<div class="recent-meta">' + result + '</div></div>';
    }).join('');
    wrap.innerHTML = '<div class="recent-head"><strong>最近结算</strong><span>官方赛果 · 已同步到服务器</span></div>' + rows;
  }

  function renderMePanel() {
    var el = $('me-panel');
    if (!el) return;
    if (!state.user) {
      el.innerHTML = '<p class="eyebrow">MY SCORE</p><h3>登录后开始计分</h3>' +
        '<p class="me-sub">注册一个账号，你的预测、积分和命中率就会保存在服务器，并出现在排行榜里。</p>' +
        '<button type="button" class="btn btn-primary btn-wide" data-action="open-auth">登录 / 注册</button>';
      return;
    }
    var s = state.my_stats;
    var acc = s.accuracy === null ? '—' : Math.round(s.accuracy * 100) + '%';
    el.innerHTML = '<p class="eyebrow">MY SCORE</p><div class="me-name">' + esc(state.user.username) + '</div>' +
      '<div class="me-points"><strong>' + s.points + '</strong><span>积分</span></div>' +
      '<div class="mini-metrics"><div><strong>' + s.correct + ' / ' + s.total + '</strong><span>猜中</span></div>' +
      '<div><strong>' + acc + '</strong><span>准确率</span></div>' +
      '<div><strong>' + (s.rank === null ? '—' : '#' + s.rank) + '</strong><span>总榜</span></div></div>' +
      (s.pending ? '<p class="me-pending">还有 ' + s.pending + ' 场等待结算</p>' : '') +
      '<p class="me-sub">只统计已结算的比赛；未参与不算进准确率。</p>';
  }

  function renderLeaderboard() {
    var tabs = $('leaderboard-tabs');
    var head = $('leaderboard-head');
    var table = $('leaderboard-table');
    var empty = $('leaderboard-empty');
    if (!tabs || !head || !table) return;
    var board = state.leaderboard;
    var tabsHtml = '<button type="button" class="leader-tab' + (board.scope === 'all' ? ' active' : '') + '" data-action="leader-scope" data-scope="all" role="tab" aria-selected="' + (board.scope === 'all') + '">总榜</button>';
    state.events.forEach(function (ev) {
      tabsHtml += '<button type="button" class="leader-tab' + (board.scope === ev.key ? ' active' : '') + '" data-action="leader-scope" data-scope="' + esc(ev.key) + '" role="tab" aria-selected="' + (board.scope === ev.key) + '">' + esc(ev.code) + (ev.finalized ? ' · 最终' : '') + '</button>';
    });
    tabs.innerHTML = tabsHtml;

    var status = '';
    if (board.is_final) {
      status = '<span class="final-badge">已定榜 · ' + esc(fmtTime(board.finalized_at)) + '</span>';
    } else if (board.kind === 'event') {
      status = '<span class="soft-badge">实时榜 · 每小时结算</span>';
    } else {
      status = '<span class="soft-badge">实时总榜</span>';
    }
    head.innerHTML = '<div class="leader-title"><h3>' + esc(board.title) + '</h3>' + status + '</div>';

    if (!board.rows.length) {
      table.innerHTML = '';
      empty.hidden = false;
      empty.innerHTML = '<strong>还没有人上榜</strong><p>赛事开始后，猜中比赛的玩家会出现在这里。</p>';
      return;
    }
    empty.hidden = true;
    var html = '<div class="leader-row leader-header"><span>#</span><span>玩家</span><span>积分</span><span>命中</span><span>准确率</span></div>';
    board.rows.forEach(function (r) {
      var me = state.user && state.user.id === r.user_id;
      var acc = Math.round(r.accuracy * 1000) / 10 + '%';
      html += '<div class="leader-row' + (me ? ' is-me' : '') + '" data-user-id="' + r.user_id + '">' +
        '<span class="leader-rank">' + r.rank + '</span>' +
        '<span class="leader-name">' + esc(r.username) + (me ? ' <span class="me-tag">你</span>' : '') + '</span>' +
        '<span class="leader-points">' + r.points + '</span>' +
        '<span class="leader-correct">' + r.correct + ' / ' + r.total + '</span>' +
        '<span class="leader-acc">' + acc + '</span></div>';
    });
    table.innerHTML = html;
  }

  function renderEvents() {
    var grid = $('events-grid');
    if (!grid) return;
    if (!state.events.length) {
      grid.innerHTML = '<div class="empty-events">还没有同步到中国区赛事。第一次运行赛程同步后，这里会出现 CNGU1 / CNGU2。</div>';
      return;
    }
    grid.innerHTML = state.events.map(function (ev) {
      var phaseText = ev.phase === 'live' ? '进行中' : ev.phase === 'upcoming' ? '即将开始' : ev.phase === 'final' ? '已定榜' : '已结束 · 待定榜';
      var matchesText = ev.total_matches ? (ev.completed_matches + ' / ' + ev.total_matches + ' 场已结束') : '官方赛程尚未公布';
      return '<article class="event-card ' + esc(ev.phase) + '">' +
        '<div class="event-top"><span class="event-code">' + esc(ev.code) + '</span><span class="event-week">' + ev.year + ' · Week ' + (ev.week === null ? '—' : ev.week) + '</span></div>' +
        '<h3><a href="' + esc(ev.url) + '" target="_blank" rel="noopener">' + esc(ev.name) + '</a></h3>' +
        '<p class="event-date">' + esc(fmtDate(ev.start_date)) + ' – ' + esc(fmtDate(ev.end_date)) + '</p>' +
        '<p class="event-loc">' + esc(ev.location) + '</p>' +
        '<div class="event-foot"><span>' + (ev.registered === null ? '队伍数待定' : ev.registered + ' 支队伍报名') + '</span><span>' + esc(matchesText) + '</span></div>' +
        '<div class="event-bottom"><span class="phase-badge ' + esc(ev.phase) + '">' + phaseText + '</span>' +
        '<a href="' + esc(ev.tba_url) + '" target="_blank" rel="noopener">TBA ↗</a></div>' +
        '</article>';
    }).join('');
  }

  function updateThemeButton() {
    var btn = $('theme-toggle');
    if (!btn) return;
    var dark = document.documentElement.getAttribute('data-theme') === 'dark';
    btn.textContent = dark ? '☀' : '☾';
    btn.setAttribute('aria-label', dark ? '切换到浅色模式' : '切换到深色模式');
    btn.setAttribute('title', dark ? '切换到浅色模式' : '切换到深色模式');
  }

  function tickCountdowns() {
    if (!state) return;
    var now = state.now + (Date.now() / 1000 - stateLoadedAt);
    document.querySelectorAll('[data-countdown]').forEach(function (el) {
      var ts = Number(el.getAttribute('data-countdown'));
      if (!ts) return;
      el.textContent = fmtCountdown(ts - now);
    });
  }

  function renderAll() {
    if (!state) return;
    renderAuthArea();
    renderHeroArt();
    renderWindowMeta();
    renderMatches();
    renderNextPreview();
    renderRecent();
    renderMePanel();
    renderLeaderboard();
    renderEvents();
    updateThemeButton();
    tickCountdowns();
  }

  function updateUrlScope() {
    var url = new URL(window.location.href);
    if (selectedScope === 'all') url.searchParams.delete('event');
    else url.searchParams.set('event', selectedScope);
    window.history.replaceState(null, '', url.toString());
  }

  async function refresh() {
    if (refreshing) return;
    refreshing = true;
    try {
      var suffix = selectedScope && selectedScope !== 'all' ? '?event=' + encodeURIComponent(selectedScope) : '';
      var resp = await fetch('api/state' + suffix, { headers: { 'Accept': 'application/json' }, cache: 'no-store' });
      var body = await resp.json();
      if (!resp.ok || !body.ok) throw new Error(body.error || '加载失败');
      state = body;
      stateLoadedAt = Date.now() / 1000;
      if (state.leaderboard && state.leaderboard.scope !== selectedScope) {
        selectedScope = state.leaderboard.scope;
      }
      renderAll();
      if (state.user) closeAuth();
    } catch (err) {
      toast('加载失败：' + (err && err.message ? err.message : err), 'error');
    } finally {
      refreshing = false;
    }
  }

  async function postJson(path, body) {
    var headers = { 'Content-Type': 'application/json', 'Accept': 'application/json' };
    if (state && state.user && state.user.csrf) headers['X-CSRF-Token'] = state.user.csrf;
    var resp = await fetch(path, { method: 'POST', headers: headers, body: JSON.stringify(body || {}) });
    var data = {};
    try { data = await resp.json(); } catch (e) { /* ignore */ }
    if (!resp.ok || !data.ok) throw new Error(data.error || '请求失败');
    return data;
  }

  function setAuthMode(mode) {
    authMode = mode === 'register' ? 'register' : 'login';
    var title = $('auth-title');
    var sub = $('auth-sub');
    var eye = $('auth-eyebrow');
    var submit = $('auth-submit');
    var p = $('auth-password');
    var user = $('auth-username');
    if (title) title.textContent = authMode === 'register' ? '注册 FRCBET' : '登录 FRCBET';
    if (eye) eye.textContent = authMode === 'register' ? 'NEW PLAYER' : 'WELCOME BACK';
    if (sub) sub.textContent = authMode === 'register' ? '用户名会显示在排行榜上，注册后自动登录。' : '登录后才能预测和进入排行榜。';
    if (submit) submit.textContent = authMode === 'register' ? '注册并登录' : '登录';
    if (p) p.setAttribute('autocomplete', authMode === 'register' ? 'new-password' : 'current-password');
    if (user) user.value = '';
    if (p) p.value = '';
    setAuthError('');
    var sw = $('auth-switch');
    if (sw) {
      sw.innerHTML = authMode === 'register'
        ? '已经有账号？<button type="button" class="link-button" data-action="switch-auth" data-mode="login">直接登录</button>'
        : '还没有账号？<button type="button" class="link-button" data-action="switch-auth" data-mode="register">注册一个</button>';
    }
  }

  function openAuth(mode) {
    setAuthMode(mode || 'login');
    var modal = $('auth-modal');
    if (!modal) return;
    modal.hidden = false;
    document.body.classList.add('modal-open');
    window.setTimeout(function () { var u = $('auth-username'); if (u) u.focus(); }, 40);
  }

  function closeAuth() {
    var modal = $('auth-modal');
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    document.body.classList.remove('modal-open');
    setAuthError('');
  }

  async function handleAuthSubmit(event) {
    event.preventDefault();
    var u = $('auth-username').value.trim();
    var p = $('auth-password').value;
    if (!u || !p) { setAuthError('请输入用户名和密码'); return; }
    if (authMode === 'register' && p.length < 8) { setAuthError('密码至少 8 位'); return; }
    var btn = $('auth-submit');
    if (btn) btn.disabled = true;
    try {
      await postJson('api/' + (authMode === 'register' ? 'register' : 'login'), { username: u, password: p });
      closeAuth();
      await refresh();
      toast(authMode === 'register' ? '注册成功，已登录' : '已登录 · 欢迎回来');
    } catch (err) {
      setAuthError(err.message);
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  async function handlePick(matchKey, side) {
    if (!state.user) {
      toast('登录后才能预测');
      openAuth('login');
      return;
    }
    try {
      await postJson('api/predictions', { match_key: matchKey, side: side });
      await refresh();
      toast('已预测：' + sideLabel(side));
    } catch (err) {
      toast(err.message, 'error');
      await refresh();
    }
  }

  async function handleLogout() {
    try { await postJson('api/logout', {}); } catch (e) { /* clearing still fine */ }
    selectedScope = 'all';
    await refresh();
    toast('已退出');
  }

  function bindEvents() {
    document.addEventListener('click', function (event) {
      var el = event.target.closest ? event.target.closest('[data-action]') : null;
      if (!el) return;
      var action = el.getAttribute('data-action');
      if (action === 'theme') {
        var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        try { localStorage.setItem('frc-tracker-theme', next); } catch (e) { /* ignore */ }
        updateThemeButton();
        return;
      }
      if (action === 'open-auth') { openAuth('login'); return; }
      if (action === 'close-auth') { closeAuth(); return; }
      if (action === 'switch-auth') { setAuthMode(el.getAttribute('data-mode')); return; }
      if (action === 'logout') { handleLogout(); return; }
      if (action === 'pick') { handlePick(el.getAttribute('data-match-key'), el.getAttribute('data-side')); return; }
      if (action === 'leader-scope') {
        selectedScope = el.getAttribute('data-scope') || 'all';
        updateUrlScope();
        refresh();
        return;
      }
      if (action === 'refresh') { refresh(); return; }
    });
    var form = $('auth-form');
    if (form) form.addEventListener('submit', handleAuthSubmit);
    var modal = $('auth-modal');
    if (modal) {
      modal.addEventListener('click', function (event) { if (event.target === modal) closeAuth(); });
    }
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') closeAuth();
    });
  }

  bindEvents();
  refresh();
  refreshTimer = window.setInterval(function () {
    if (!document.hidden && !document.querySelector('.modal-open')) refresh();
  }, 60000);
  window.setInterval(tickCountdowns, 1000);
})();
