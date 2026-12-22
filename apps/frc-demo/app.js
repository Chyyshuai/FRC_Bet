(function () {
  'use strict';

  var DATA = window.FRCBET_DATA;
  if (!DATA) return;

  var STORAGE_KEY = 'frcbet-demo-v2';
  var STAKES = [10, 25, 50, 100];
  var WINDOW_SIZE = 4;
  // Backtested on the 74 matches of 2026cnsh (Statbotics pre-event EPA in,
  // TBA official results out): Brier 0.229, accuracy 64.9%.
  var SCALE = 80;
  var K = 6;
  var CLIP = 0.2;

  var MATCHES = DATA.matches.slice().sort(function (a, b) { return a.id - b.id; });
  var TEAMS = {};
  DATA.teams.forEach(function (t) { TEAMS[t.number] = t; });

  var ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  function esc(value) {
    return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, function (ch) {
      return ESC_MAP[ch];
    });
  }
  function fmt(value) { return Number(value).toLocaleString('en-US'); }
  function pad(n) { return n < 10 ? '0' + n : String(n); }
  function todayKey() {
    var d = new Date();
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  }
  function shortDate(iso) { return iso ? iso.slice(5).replace('-', '.') : ''; }
  function sideLabel(side) { return side === 'red' ? '红方' : '蓝方'; }

  function freshState() {
    var ratings = {};
    DATA.teams.forEach(function (t) { ratings[t.number] = t.initial; });
    return {
      version: 2,
      cursor: 0,
      stake: 25,
      balance: 500,
      lastClaim: null,
      ratings: ratings,
      bets: {},
      preds: {}
    };
  }

  function loadState() {
    try {
      var saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
      if (!saved || saved.version !== 2 || !saved.ratings || !saved.bets || !saved.preds) return freshState();
      if (typeof saved.cursor !== 'number' || saved.cursor < 0 || saved.cursor > MATCHES.length) return freshState();
      if (STAKES.indexOf(saved.stake) === -1) saved.stake = 25;
      if (typeof saved.balance !== 'number' || !isFinite(saved.balance)) return freshState();
      for (var i = 0; i < DATA.teams.length; i++) {
        if (typeof saved.ratings[DATA.teams[i].number] !== 'number') return freshState();
      }
      return saved;
    } catch (e) {
      return freshState();
    }
  }

  var state = loadState();

  function saveState() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); } catch (e) { /* storage unavailable */ }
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

  function sumRatings(ids) {
    var total = 0;
    for (var i = 0; i < ids.length; i++) total += state.ratings[ids[i]];
    return total;
  }

  // The "mystery algorithm": initial team strength is Statbotics' pre-event EPA
  // (epa.stats.start). Each match refreshes ratings with K * (actual - expected).
  function modelFor(match) {
    var diff = sumRatings(match.red) - sumRatings(match.blue);
    var raw = 1 / (1 + Math.exp(-diff / SCALE));
    var p = Math.min(1 - CLIP, Math.max(CLIP, raw));
    return {
      p: p,
      red: Math.round((1 / p) * 100) / 100,
      blue: Math.round((1 / (1 - p)) * 100) / 100
    };
  }

  function isSettled(index) { return index < state.cursor; }

  function renderEventBar() {
    var el = document.getElementById('event-bar');
    var e = DATA.event;
    el.innerHTML =
      '<div class="event-context"><span class="event-tag">模拟赛事</span>' +
      '<div class="event-main"><strong>' + e.year + ' ' + esc(e.name) + '</strong>' +
      '<span>' + esc(e.city || '') + ' · ' + e.startDate + ' → ' + e.endDate + ' · Week ' + e.week + ' · ' + e.numTeams + ' teams</span></div></div>' +
      '<div class="event-stats"><span><strong>' + e.qualMatches + '</strong> 资格赛</span><span><strong>' + MATCHES.length + '</strong> 总场次</span></div>' +
      '<a class="event-link" href="https://www.thebluealliance.com/event/' + esc(e.key) + '" target="_blank" rel="noopener">TBA 原页 ↗</a>';
  }

  function renderUpcoming() {
    var el = document.getElementById('events-2027');
    el.innerHTML = DATA.upcoming.map(function (ev) {
      return '<a class="up-event" href="' + esc(ev.url) + '" target="_blank" rel="noopener">' +
        '<div class="up-top"><span class="up-code">' + esc(ev.code) + '</span><span class="up-week">2027 · Week ' + ev.week + '</span></div>' +
        '<h3>' + esc(ev.name) + '</h3>' +
        '<p class="up-date">' + ev.startDate.replace(/-/g, '.') + ' — ' + shortDate(ev.endDate) + '</p>' +
        '<p class="up-venue">' + esc(ev.venue) + '</p>' +
        '<div class="up-foot"><span>' + ev.teamCount + ' 支队伍已报名（页面快照）</span><span>FRC Events ↗</span></div>' +
        '</a>';
    }).join('');
  }

  function renderAccount() {
    var el = document.getElementById('account-card');
    var claimed = state.lastClaim === todayKey();
    var bets = Object.keys(state.bets).map(function (k) { return state.bets[k]; });
    var pending = bets.filter(function (b) { return b.status === 'open'; }).length;
    el.innerHTML =
      '<div class="account-top"><div>' +
      '<p class="eyebrow">YOUR DEMO WALLET</p>' +
      '<div class="balance-line"><span class="coin-dot" aria-hidden="true">C</span>' +
      '<span class="balance-num" id="balance-num">' + fmt(state.balance) + '</span><span class="balance-unit">竞猜币</span></div>' +
      '<p class="account-sub">已参与 ' + bets.length + ' 场 · 待结算 ' + pending + ' 场 · 已回放 ' + state.cursor + ' / ' + MATCHES.length + ' 场</p>' +
      '</div><button type="button" class="btn ' + (claimed ? 'btn-ghost' : 'btn-primary') + ' claim-btn" data-action="claim"' +
      (claimed ? ' disabled' : '') + '>' + (claimed ? '今日已领取 ✓' : '领取今日 +100') + '</button></div>' +
      '<div class="stake-row"><span class="stake-label">每次下注</span><div class="chip-group" role="group" aria-label="每次下注金额">' +
      STAKES.map(function (n) {
        var active = state.stake === n;
        return '<button type="button" class="chip' + (active ? ' active' : '') + '" data-action="set-stake" data-stake="' + n + '" aria-pressed="' + active + '">' + n + '</button>';
      }).join('') + '</div><span class="stake-note">单注上限 100 · 下注那一刻锁定赔率</span></div>';
  }

  function renderScorecard() {
    var el = document.getElementById('scorecard');
    var settled = state.cursor;
    var brierModel = 0;
    var brierStat = 0;
    var n = 0;
    for (var i = 0; i < settled; i++) {
      var m = MATCHES[i];
      var pred = state.preds[m.key];
      if (!pred) continue;
      var y = m.winner === 'red' ? 1 : 0;
      brierModel += Math.pow(pred.p - y, 2);
      brierStat += Math.pow(m.statProb - y, 2);
      n++;
    }
    var bets = Object.keys(state.bets).map(function (k) { return state.bets[k]; });
    var mySettled = bets.filter(function (b) { return b.status === 'won' || b.status === 'lost'; });
    var myWins = mySettled.filter(function (b) { return b.status === 'won'; }).length;
    var profit = mySettled.reduce(function (sum, b) { return sum + (b.status === 'won' ? b.payout - b.stake : -b.stake); }, 0);
    var pct = MATCHES.length ? Math.round(settled / MATCHES.length * 100) : 0;
    el.innerHTML =
      '<div class="panel-head"><div><p class="eyebrow">REPLAY SCORECARD</p><h3>回测战绩</h3></div>' +
      '<span class="soft-badge">已回放 ' + settled + ' / ' + MATCHES.length + '</span></div>' +
      '<div class="replay-progress" role="img" aria-label="回放进度 ' + settled + ' / ' + MATCHES.length + '"><span style="width:' + pct + '%"></span></div>' +
      '<div class="metric-grid">' +
      '<div class="metric"><span class="metric-label">我的命中</span><strong>' + myWins + ' / ' + mySettled.length + '</strong><small>已结算的竞猜</small></div>' +
      '<div class="metric"><span class="metric-label">我的净收益</span><strong class="' + (profit >= 0 ? 'up' : 'down') + '">' + (profit >= 0 ? '+' : '') + fmt(profit) + '</strong><small>竞猜币</small></div>' +
      '<div class="metric"><span class="metric-label">模型 Brier</span><strong>' + (n ? (brierModel / n).toFixed(3) : '—') + '</strong><small>越低越好</small></div>' +
      '<div class="metric"><span class="metric-label">Statbotics Brier</span><strong>' + (n ? (brierStat / n).toFixed(3) : '—') + '</strong><small>逐场赛前概率对照</small></div>' +
      '</div>' +
      '<p class="panel-note">模型从 Statbotics 赛前 EPA 出发，用 TBA 官方赛果逐场更新；Statbotics 自己的逐场胜率只用来对照。</p>';
  }

  function teamChips(ids) {
    return ids.map(function (id) {
      var team = TEAMS[id];
      var rating = state.ratings[id];
      return '<span class="team-chip"><span class="team-num">' + id + '</span>' +
        '<span class="team-name">' + esc(team ? team.name : String(id)) + '</span>' +
        '<span class="team-rating">' + rating.toFixed(1) + '</span></span>';
    }).join('');
  }

  function sideButton(match, side, model, bet) {
    var isRed = side === 'red';
    var odd = isRed ? model.red : model.blue;
    var prob = Math.round((isRed ? model.p : 1 - model.p) * 100);
    var selected = bet && bet.side === side;
    var disabled = !!bet;
    var classes = 'team-side ' + side + (selected ? ' has-bet' : '');
    var label = isRed ? 'RED · 红方' : 'BLUE · 蓝方';
    return '<button type="button" class="' + classes + '" data-action="bet" data-match-id="' + match.id + '" data-side="' + side + '"' +
      (disabled ? ' disabled' : '') + ' aria-label="' + (isRed ? '红方' : '蓝方') + ' 赔率 ' + odd.toFixed(2) + '">' +
      '<span class="side-head"><span class="side-name">' + label + '</span><span class="side-prob">' + prob + '%</span></span>' +
      '<span class="team-chips">' + teamChips(isRed ? match.red : match.blue) + '</span>' +
      '<span class="side-odds"><span class="odds-num">' + odd.toFixed(2) + '</span><span class="odds-cap">赔率</span></span></button>';
  }

  function matchCard(match) {
    var model = modelFor(match);
    var bet = state.bets[match.key];
    var bottom;
    if (bet) {
      bottom = '<div class="result-line pending">已猜 ' + sideLabel(bet.side) + ' · ' + bet.stake + ' 币 @ ' + bet.odds.toFixed(2) + ' · 等待结算</div>';
    } else {
      bottom = '<div class="result-line neutral">当前单注 <strong>' + state.stake + '</strong> 币 · 点击上方任一方即可竞猜</div>';
    }
    return '<article class="match-card" data-match-id="' + match.id + '">' +
      '<div class="match-top"><span class="match-left"><span class="match-code">' + esc(match.code) + '</span>' +
      '<span class="match-label">' + esc(match.label) + '</span></span>' +
      '<span class="status-pill open">可竞猜</span></div>' +
      '<div class="duel">' + sideButton(match, 'red', model, bet) + '<div class="vs">VS</div>' +
      sideButton(match, 'blue', model, bet) + '</div>' + bottom +
      '<div class="stat-ref">Statbotics 赛前胜率：红方 ' + Math.round(match.statProb * 100) + '% · 蓝方 ' + Math.round((1 - match.statProb) * 100) + '%</div>' +
      '</article>';
  }

  function renderRecent() {
    var el = document.getElementById('recent-results');
    var start = Math.max(0, state.cursor - 4);
    var list = MATCHES.slice(start, state.cursor).reverse();
    if (!list.length) { el.innerHTML = ''; return; }
    var rows = list.map(function (m) {
      var pred = state.preds[m.key] || { p: 0.5 };
      var bet = state.bets[m.key];
      var pickedCorrect = (pred.p >= 0.5) === (m.winner === 'red');
      var betHtml = '<span class="prob-tag">未参与</span>';
      if (bet) {
        if (bet.status === 'won') {
          betHtml = '<span class="prob-tag win">你：' + sideLabel(bet.side) + ' ' + bet.stake + ' 币 @ ' + bet.odds.toFixed(2) + ' → 返还 ' + fmt(bet.payout) + '</span>';
        } else {
          betHtml = '<span class="prob-tag lose">你：' + sideLabel(bet.side) + ' ' + bet.stake + ' 币 → 未中</span>';
        }
      }
      return '<div class="recent-row">' +
        '<div class="recent-main"><span class="match-code">' + esc(m.code) + '</span>' +
        '<span class="recent-label">' + esc(m.label) + '</span>' +
        '<span class="recent-winner ' + m.winner + '">' + sideLabel(m.winner) + '胜</span>' +
        '<span class="recent-score">' + m.redScore + ' – ' + m.blueScore + '</span></div>' +
        '<div class="recent-meta"><span class="prob-tag ' + (pickedCorrect ? 'ok' : 'miss') + '">模型 ' + Math.round(pred.p * 100) + '%</span>' +
        '<span class="prob-tag">Statbotics ' + Math.round(m.statProb * 100) + '%</span>' + betHtml + '</div></div>';
    }).join('');
    el.innerHTML = '<div class="recent-head"><strong>最近结算</strong><span>真实赛果 · 模型概率 vs Statbotics 赛前概率</span></div>' + rows;
  }

  function renderMatches() {
    var grid = document.getElementById('matches-grid');
    var sub = document.getElementById('match-sub');
    var simBtn = document.getElementById('simulate-next');
    var open = MATCHES.slice(state.cursor, state.cursor + WINDOW_SIZE);
    grid.innerHTML = open.length
      ? open.map(matchCard).join('')
      : '<div class="replay-done"><strong>全部 ' + MATCHES.length + ' 场比赛已回放完成</strong><p>可以点右上角「重置演示」重新开始，或者换不同下注策略再跑一遍。</p></div>';
    sub.textContent = open.length
      ? '回放进度 ' + state.cursor + ' / ' + MATCHES.length + ' · 下面是接下来的 ' + open.length + ' 场真实比赛（第 ' + open[0].id + '–' + open[open.length - 1].id + ' 场）'
      : '全部比赛已回放完成';
    simBtn.disabled = open.length === 0;
    simBtn.textContent = open.length === 0 ? '全部已回放' : '模拟下一场';
    renderRecent();
  }

  function updateThemeButton() {
    var btn = document.getElementById('theme-toggle');
    if (!btn) return;
    var dark = document.documentElement.getAttribute('data-theme') === 'dark';
    btn.textContent = dark ? '☀' : '☾';
    btn.setAttribute('aria-label', dark ? '切换到浅色模式' : '切换到深色模式');
    btn.setAttribute('title', dark ? '切换到浅色模式' : '切换到深色模式');
  }

  function renderAll() {
    renderEventBar();
    renderUpcoming();
    renderAccount();
    renderScorecard();
    renderMatches();
    updateThemeButton();
  }

  function toggleTheme() {
    var next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('frc-tracker-theme', next); } catch (e) { /* ignore */ }
    updateThemeButton();
  }

  function claimDaily() {
    var today = todayKey();
    if (state.lastClaim === today) { toast('今天已经领过了，明天再来'); return; }
    state.balance += 100;
    state.lastClaim = today;
    saveState();
    renderAll();
    toast('已领取今日 +100 竞猜币');
  }

  function setStake(value) {
    var n = Number(value);
    if (STAKES.indexOf(n) === -1) return;
    state.stake = n;
    saveState();
    renderAll();
  }

  function placeBet(matchId, side) {
    var index = MATCHES.findIndex(function (m) { return m.id === matchId; });
    if (index === -1) return;
    if (index < state.cursor) { toast('这场已经结算了', 'error'); return; }
    if (index >= state.cursor + WINDOW_SIZE) { toast('这场比赛还没排到可竞猜的窗口里', 'error'); return; }
    var match = MATCHES[index];
    if (state.bets[match.key]) { toast('本场你已经猜过了', 'error'); return; }
    if (state.balance < state.stake) { toast('竞猜币不够啦 · 领取今日的 100 币或重置演示', 'error'); return; }
    var model = modelFor(match);
    var odd = side === 'red' ? model.red : model.blue;
    state.balance -= state.stake;
    state.bets[match.key] = {
      side: side,
      stake: state.stake,
      odds: odd,
      placedAt: Date.now(),
      status: 'open',
      payout: 0
    };
    saveState();
    renderAll();
    toast('已猜' + sideLabel(side) + ' · ' + state.stake + ' 币 @ ' + odd.toFixed(2));
  }

  function simulateNext() {
    if (state.cursor >= MATCHES.length) { toast('全部比赛已经回放完啦 · 重置演示可以再来一次'); return; }
    var match = MATCHES[state.cursor];
    var model = modelFor(match);
    state.preds[match.key] = model;
    var outcome = match.winner === 'red' ? 1 : 0;

    // Update all six teams a little toward the actual result (TBA official).
    match.red.forEach(function (id) { state.ratings[id] += K * (outcome - model.p); });
    match.blue.forEach(function (id) { state.ratings[id] += K * ((1 - outcome) - (1 - model.p)); });

    var bet = state.bets[match.key];
    if (bet && bet.status === 'open') {
      if (bet.side === match.winner) {
        bet.status = 'won';
        bet.payout = Math.floor(bet.stake * bet.odds + 1e-9);
        state.balance += bet.payout;
      } else {
        bet.status = 'lost';
        bet.payout = 0;
      }
    }
    state.cursor += 1;
    saveState();
    renderAll();

    var message = match.code + '：' + sideLabel(match.winner) + '胜 ' + match.redScore + '–' + match.blueScore;
    if (bet) message += bet.status === 'won' ? ' · 你猜中了，返还 ' + bet.payout + ' 币' : ' · 这局没猜中';
    toast(message, bet && bet.status === 'lost' ? 'error' : undefined);
  }

  function resetDemo() {
    if (!window.confirm('确定重置演示吗？会清空竞猜、余额、模型评分和回放进度。')) return;
    state = freshState();
    saveState();
    renderAll();
    toast('演示已重置');
  }

  document.addEventListener('click', function (event) {
    var el = event.target.closest ? event.target.closest('[data-action]') : null;
    if (!el) return;
    var action = el.getAttribute('data-action');
    if (action === 'theme') { toggleTheme(); return; }
    if (action === 'reset') { resetDemo(); return; }
    if (action === 'claim') { claimDaily(); return; }
    if (action === 'set-stake') { setStake(el.getAttribute('data-stake')); return; }
    if (action === 'bet') { placeBet(Number(el.getAttribute('data-match-id')), el.getAttribute('data-side')); return; }
    if (action === 'simulate') { simulateNext(); return; }
  });

  renderAll();
})();
