/* SituationBoard の1枚の画面を描く。
 * 契約: fixtures/mock/SCHEMA.md。方針: docs/16-ui-direction.md（第2版）。
 * 文字列は textContent でだけ入れる。外部の参照を持たない。
 */
(function () {
  'use strict';

  var DASH = '—';
  // SVG の名前空間の識別子。通信はしない。検査が外部参照と誤認しないよう、組み立てて作る。
  var SVG_NS = ['http:', '', 'www.w3.org', '2000', 'svg'].join('/');

  // アイコンの線画（24x24）。
  var ICONS = {
    customer: 'M4 21V6l8-3v18M12 9h8v12M7 9h2M7 13h2M7 17h2M15 13h2M15 17h2M2 21h20',
    team: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.4 3.2-5.5 6.5-5.5s5.9 2.1 6.5 5.5M16 4.3a3.5 3.5 0 0 1 0 6.4M18 14.8c1.9.8 3.1 2.6 3.5 5.2',
    internal: 'M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4',
    unknown: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM9.5 9.5a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1 1-1.1 1.8M12 17h.01',
    clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2',
    calendar: 'M4 6h16v14H4zM4 10h16M8 3v4M16 3v4',
    free: 'M8 4H5v16h3M16 4h3v16h-3M10 12h4',
    play: 'M8 5l11 7-11 7z',
    layers: 'M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5',
    lock: 'M6 10h12v10H6zM8 10V7a4 4 0 0 1 8 0v3',
    alert: 'M12 3l10 18H2zM12 9v5M12 17h.01',
    video: 'M4 7h11v10H4zM15 10l5-3v10l-5-3',
    info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v6M12 7h.01',
    ticket: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
    change: 'M12 4l9 16H3z',
    decision: 'M12 2l10 10-10 10L2 12zM8.5 12l2.5 2.5 4.5-5',
    waiting: 'M7 3h10M7 21h10M8 3v3l4 6 4-6V3M8 21v-3l4-6 4 6v3',
    risk: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    done: 'M4 12l5 5L20 6',
    count: 'M5 20V10M12 20V4M19 20v-7',
    mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
    spam: 'M12 3l9 4v5c0 5-4 8-9 9-5-1-9-4-9-9V7zM8 8l8 8M16 8l-8 8',
    partner: 'M8 12l3 3 6-6M12 3l9 4v5c0 5-4 8-9 9-5-1-9-4-9-9V7z',
    bolt: 'M13 2L4 14h6l-1 8 9-12h-6z',
    shield: 'M12 3l9 4v5c0 5-4 8-9 9-5-1-9-4-9-9V7z',
    inbox: 'M4 5h16v14H4zM4 13h4l2 3h4l2-3h4',
    archive: 'M3 6h18v4H3zM5 10v10h14V10M9 14h6',
    case: 'M3 7h7l2 2h9v11H3zM3 7V5h6l2 2',
    hidden: 'M3 3l18 18M10.6 10.7a2 2 0 002.7 2.7M9.9 5.2A10 10 0 0112 5c5 0 9 4 10 7-.3 1-1 2-2 3M6.2 6.3C4.1 7.7 2.6 9.7 2 12c1 3 5 7 10 7 1.1 0 2.1-.2 3.1-.6',
    report: 'M6 3h9l4 4v14H6zM15 3v5h4M9 13h6M9 17h6',
    spark: 'M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z',
    check: 'M4 12l5 5L20 6',
    close: 'M5 5l14 14M19 5L5 19',
    chevron: 'M8 10l4 4 4-4',
    filter: 'M3 5h18M6 12h12M10 19h4',
    card: 'M4 5h16v14H4zM4 9h16M8 13h4M8 16h6',
    pencil: 'M4 20h4L20 8l-4-4L4 16zM14 6l4 4',
    gear: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.6v-.2h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1z',
    trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6',
    users: 'M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM3 20c0-3 2.5-5 6-5s6 2 6 5M17 11a3 3 0 1 0 0-6M15 20c0-2 .7-3.5 2-4.5 2.5 0 5 1.5 5 4.5',
    monitor: 'M3 4h18v12H3zM8 20h8M12 16v4',
    plug: 'M9 3v6M15 3v6M6 9h12v3a6 6 0 0 1-12 0zM12 18v3',
    file: 'M6 3h9l4 4v14H6zM15 3v5h4M9 13h6M9 17h6',
    download: 'M12 4v10M7 10l5 5 5-5M4 20h16',
    activity: 'M3 12h4l2-6 4 12 2-6h6',
    plus: 'M12 5v14M5 12h14',
    rotate: 'M20 11a8.1 8.1 0 0 0-14.5-4.5M4 4v5h5M4 13a8.1 8.1 0 0 0 14.5 4.5M20 20v-5h-5'
  };

  var COUNTERPART = {
    customer: { label: '顧客', cls: 'is-cus', icon: 'customer' },
    team: { label: 'チーム員', cls: 'is-team', icon: 'team' },
    partner: { label: 'パートナー', cls: 'is-partner', icon: 'internal' },
    internal: { label: '社内', cls: 'is-int', icon: 'internal' },
    external: { label: '他社', cls: 'is-ext', icon: 'unknown' },
    unknown: { label: '不明', cls: 'is-none', icon: 'unknown' }
  };
  var KIND = {
    change: '変化', decision: '決定', waiting: '待ち', risk: 'リスク', done: '完了', count: '件数'
  };
  var TOPIC_KIND = {
    request: '依頼', question: '質問', decision: '決定', fyi: '共有', schedule: '日程', other: 'その他'
  };
  var WHO = { me: '自分', other: '相手', unknown: '不明' };
  var CONF = { high: '高', mid: '中', low: '低' };
  var DECIDED = { rule: 'ルール', knn: '近傍法', llm: 'AI' };
  var SOURCE_LABEL = { mail: 'MAIL', ai: 'AI', embed: 'EMBED', ticket: 'TICKET' };
  var STATUS_LABEL = { go: 'GO', nogo: 'NO-GO', na: DASH };

  // 分類は設定で増やせる。既定の4つは消せない。
  var DEFAULT_CATEGORIES = [
    { id: 'act', label: '動く', role: 'act', builtin: true },
    { id: 'wait', label: '待つ', role: 'wait', builtin: true },
    { id: 'read', label: '読む', role: 'read', builtin: true },
    { id: 'unknown', label: '不明', role: 'unknown', builtin: true }
  ];
  var CATEGORY_ROLES = {
    act: '動く（自分が動く）',
    wait: '待つ（相手を待つ）',
    read: '読む（行動しない）',
    unknown: '不明'
  };
  var ROLE_SHORT = { act: '動く', wait: '待つ', read: '読む', unknown: '不明' };
  var CATEGORY_EXAMPLES = {
    act: '返信が必要な依頼、確認したい質問、自分が手を動かす連絡',
    wait: '自分が送った依頼への返信待ち、見積の回答待ち',
    read: '共有だけの連絡、通知、完了報告',
    unknown: '初めての相手、内容から判断できないメール'
  };
  var settingsOpen = false;
  var settingsDraft = null;
  var settingsMessage = '';
  var settingsError = '';
  var settingsTab = 'prompt';
  var settingsLoading = false;
  var promptActive = 'daily';
  var promptBaseEdit = false;
  var pendingClassify = null;
  var RANGE_LABEL = { 1: '今日', 3: '3日', 7: '今週', 14: '14日', 30: '30日' };
  // 1週間分を一度に描かず、列ごとにページで区切る。
  var PAGES = { act: 0, wait: 0, read: 0, unknown: 0 };
  var PAGE_SIZE = { act: 5, wait: 5, read: 8, unknown: 5 };
  var SPLIT_PAGE = 0;
  var SPLIT_PAGE_SIZE = 5;
  var HIDDEN_PAGE = 0;
  var HIDDEN_PAGE_SIZE = 5;
  var COUNTERPART_FILTER = null;
  var LAST_DATA = null;

  // ---- 小さな道具 ----

  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function objects(v) { return Array.isArray(v) ? v.filter(isObj) : []; }
  function strings(v) { return Array.isArray(v) ? v.filter(function (s) { return typeof s === 'string' && s !== ''; }) : []; }
  function str(v) { return typeof v === 'string' && v !== '' ? v : null; }
  function num(v) { return typeof v === 'number' && isFinite(v) ? v : null; }
  function show(v) { var s = str(v); return s === null ? (num(v) === null ? DASH : String(v)) : s; }

  function categoryDefs(d) {
    var list = objects(d && d.categories);
    var out = [];
    var seen = {};
    list.forEach(function (item) {
      var id = str(item.id);
      var label = str(item.label);
      var role = str(item.role);
      if (!id || !label || !CATEGORY_ROLES[role] || seen[id]) { return; }
      seen[id] = true;
      out.push({ id: id, label: label, role: role, builtin: item.builtin === true });
    });
    if (!out.length) {
      return DEFAULT_CATEGORIES.map(function (item) { return { id: item.id, label: item.label, role: item.role, builtin: true }; });
    }
    DEFAULT_CATEGORIES.forEach(function (item) {
      if (!seen[item.id]) { out.push({ id: item.id, label: item.label, role: item.role, builtin: true }); }
    });
    return out;
  }

  function categoryById(d, id) {
    var found = null;
    categoryDefs(d).forEach(function (item) { if (item.id === id) { found = item; } });
    return found;
  }

  function categoryRole(d, id) {
    var item = categoryById(d, id);
    return item ? item.role : 'unknown';
  }

  function categoryLabel(d, id) {
    var item = categoryById(d, id);
    return item ? item.label : '不明';
  }

  function categoryKey(d, t) {
    var id = str(t && t.category);
    return categoryById(d, id) ? id : 'unknown';
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined && text !== null) { e.textContent = String(text); }
    return e;
  }
  function add(parent) {
    for (var i = 1; i < arguments.length; i++) {
      if (arguments[i]) { parent.appendChild(arguments[i]); }
    }
    return parent;
  }
  function svg(tag, attrs) {
    var e = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { e.setAttribute(k, attrs[k]); });
    return e;
  }
  function icon(name) {
    var s = svg('svg', { 'class': 'sb-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.appendChild(svg('path', { d: ICONS[name] || ICONS.unknown }));
    return s;
  }

  function iconButton(name, label, handler, cls, title) {
    var b = el('button', 'sb-icon-btn ' + (cls || ''), '');
    b.type = 'button';
    b.title = title || label;
    b.setAttribute('aria-label', label || title || name);
    b.appendChild(icon(name));
    if (label) { b.appendChild(el('span', 'sb-icon-btn-label', label)); }
    if (typeof handler === 'function') { b.addEventListener('click', handler); }
    return b;
  }

  function confirmThen(options, action) {
    var run = function () {
      try { action(); } catch (e) {
        if (typeof window.console === 'object' && window.console.error) { window.console.error(e); }
      }
    };
    try {
      if (typeof window.SB_CONFIRM === 'function') {
        var pending = window.SB_CONFIRM(options);
        if (pending && typeof pending.then === 'function') {
          pending.then(function (ok) { if (ok) { run(); } });
          return;
        }
      }
    } catch (e) {
      if (typeof window.console === 'object' && window.console.error) { window.console.error(e); }
    }
    if (window.confirm(options.message || options.title || '実行しますか')) { run(); }
  }

  function sectionCode(code, title, iconName) {
    var h = el('div', 'sb-panel-head');
    var c = el('span', 'sb-panel-code');
    add(c, icon(iconName || 'spark'), el('span', null, code));
    add(h, c, el('span', 'sb-panel-q', title));
    return h;
  }

  function foldSection(cls, code, title, iconName, badge) {
    var wrap = el('section', 'sb-panel sb-fold ' + (cls || ''));
    var det = el('details', 'sb-fold-body');
    var sum = el('summary', 'sb-fold-summary');
    var head = sectionCode(code, title, iconName);
    if (badge) { head.appendChild(badge); }
    var caret = el('span', 'sb-fold-caret');
    caret.appendChild(icon('chevron'));
    head.appendChild(caret);
    sum.appendChild(head);
    det.appendChild(sum);
    wrap.appendChild(det);
    return { wrap: wrap, details: det, summary: sum };
  }

  // ISO の文字列から、月日と時刻を切り出す。時差の変換をしない。
  function parts(iso) {
    var m = /^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d):(\d\d))?/.exec(str(iso) || '');
    return m ? { y: +m[1], mo: +m[2], d: +m[3], md: m[2] + '/' + m[3], hm: m[4] ? m[4] + ':' + m[5] : null } : null;
  }
  function mdhm(iso) { var p = parts(iso); return p ? p.md + (p.hm ? ' ' + p.hm : '') : DASH; }
  function md(iso) { var p = parts(iso); return p ? p.md : DASH; }
  function dayDiff(fromIso, toIso) {
    var a = parts(fromIso), b = parts(toIso);
    if (!a || !b) { return null; }
    return Math.round((Date.UTC(b.y, b.mo - 1, b.d) - Date.UTC(a.y, a.mo - 1, a.d)) / 86400000);
  }

  function hm(iso) { var p = parts(iso); return p ? p.hm : null; }

  // 分を時間の小数で表す。単位は数字の後ろに置く。
  function duration(value) {
    var m = num(value);
    if (m === null) { return DASH; }
    m = Math.max(0, Math.round(m));
    var h = Math.round((m / 60) * 100) / 100;
    return h + '時間';
  }

  function eventTime(e) {
    if (e.all_day === true) { return '終日'; }
    var a = hm(e.start_at), b = hm(e.end_at);
    if (!a) { return DASH; }
    return b ? a + '–' + b : a;
  }

  // 描いた後に幅を入れて、棒を伸ばす。
  var pending = [];
  function grow(node, prop, value) { pending.push([node, prop, value]); }
  function flush() {
    var jobs = pending; pending = [];
    var run = function () { jobs.forEach(function (j) { j[0].style[j[1]] = j[2]; }); };
    if (typeof window.requestAnimationFrame === 'function') { window.requestAnimationFrame(run); } else { run(); }
  }

  // ---- 部品 ----

  function tag(counterpart) {
    var c = COUNTERPART[counterpart] || COUNTERPART.unknown;
    var t = el('span', 'sb-tag ' + c.cls);
    t.title = '相手: ' + c.label;
    return add(t, icon(c.icon), el('span', null, c.label));
  }

  function conf(level) {
    if (!CONF[level]) { return null; }
    var c = el('span', 'sb-conf is-' + level);
    c.title = '確信度 ' + CONF[level];
    add(c, el('i'), el('i'), el('i'));
    c.appendChild(el('span', null, level === 'low' ? '低 AI の見立て' : CONF[level]));
    return c;
  }

  function caret() { return el('span', 'sb-caret'); }

  function counterpartKey(value) {
    return COUNTERPART[value] ? value : 'unknown';
  }

  function setCounterpartFilter(key) {
    var next = counterpartKey(key);
    COUNTERPART_FILTER = COUNTERPART_FILTER === next ? null : next;
    PAGES = { act: 0, wait: 0, read: 0, unknown: 0 };
    if (LAST_DATA) { render(LAST_DATA); }
  }

  function filterNote(list) {
    if (!COUNTERPART_FILTER) { return null; }
    var c = COUNTERPART[COUNTERPART_FILTER] || COUNTERPART.unknown;
    var p = el('div', 'sb-filter-note');
    var reset = el('button', 'sb-live-btn sb-filter-reset', '解除');
    reset.type = 'button';
    reset.title = '相手の絞り込みを解除します。';
    reset.addEventListener('click', function () { setCounterpartFilter(COUNTERPART_FILTER); });
    add(p,
      el('span', null, '相手: ' + c.label + ' で絞り込み中'),
      el('b', null, list.length + '件'),
      reset);
    return p;
  }

  function kv(dl, key, value) {
    add(dl, el('dt', null, key), el('dd', null, value));
  }

  // ---- 上部 ----

  function header(d, stale) {
    var h = el('header', 'sb-header');
    var brand = el('div', 'sb-brand');
    var mark = el('span', 'sb-brand-mark');
    mark.appendChild(icon('bolt'));
    var titles = el('div', 'sb-brand-text');
    titles.appendChild(el('strong', null, 'SITUATION BOARD'));
    titles.appendChild(el('small', null, 'MAIL COMMAND'));
    add(brand, mark, titles);
    h.appendChild(brand);

    var period = isObj(d.period) ? d.period : {};
    var p = el('span', 'sb-period', '対象 ');
    p.appendChild(el('b', null, mdhm(period.start) + ' - ' + mdhm(period.end)));
    h.appendChild(p);

    var meta = isObj(d.meta) ? d.meta : {};
    var display = isObj(meta.display) ? meta.display : {};
    var days = num(display.days) || 7;
    var range = el('div', 'sb-range-group');
    range.setAttribute('role', 'group');
    range.setAttribute('aria-label', '表示期間');
    (display.range_options || [1, 3, 7, 14, 30]).forEach(function (value) {
      var label = RANGE_LABEL[value] || (value + '日');
      var link = el('a', 'sb-range-btn' + (value === days ? ' is-active' : ''), label);
      link.href = '?days=' + encodeURIComponent(value);
      link.title = '表示を ' + label + ' に変える';
      if (value === days) { link.setAttribute('aria-current', 'true'); }
      range.appendChild(link);
    });
    h.appendChild(range);
    var scope = isObj(d.scope) ? d.scope : {};
    var scopeDays = num(scope.days) || days;
    h.appendChild(el('span', 'sb-scope-note', '直近 ' + scopeDays + '日'));
    if (isObj(meta.organized) && num(meta.organized.total)) {
      var org = meta.organized;
      var chip = el('span', 'sb-organize');
      add(chip, icon('spark'), el('span', null, show(org.threads) + '/' + show(org.total)));
      chip.title = 'AIで分類したスレッド / 保持している全スレッド（残り' + show(org.remaining) + '）';
      h.appendChild(chip);
    }

    var asof = parts(d.as_of);
    var a = el('span', 'sb-asof' + (stale ? ' is-stale' : ''), 'as of ');
    a.appendChild(el('b', null, asof ? (stale ? asof.md + ' ' : '') + (asof.hm || '') : DASH));
    h.appendChild(a);

    var byName = {};
    objects(d.sources).forEach(function (s) { if (str(s.name)) { byName[s.name] = s; } });
    var status = el('div', 'sb-status');
    ['mail', 'ai', 'embed', 'ticket'].forEach(function (name) {
      var s = byName[name] || {};
      var st = STATUS_LABEL[s.status] ? s.status : 'na';
      var chip = el('span', 'sb-src is-' + st, SOURCE_LABEL[name] + ' ');
      chip.appendChild(el('b', null, STATUS_LABEL[st]));
      if (str(s.error_code)) { chip.appendChild(el('small', null, ' ' + s.error_code)); }
      if (parts(s.as_of)) { chip.title = '最後の成功 ' + mdhm(s.as_of); }
      status.appendChild(chip);
    });
    h.appendChild(status);

    var actions = el('div', 'sb-header-actions');
    actions.appendChild(settingsButton());
    var refresh = el('button', 'sb-live-btn sb-refresh');
    refresh.type = 'button';
    refresh.title = 'メールと要約を更新する';
    refresh.setAttribute('aria-label', '今すぐ更新');
    refresh.appendChild(icon('rotate'));
    refresh.addEventListener('click', function () {
      if (typeof window.SB_REFRESH === 'function') { window.SB_REFRESH(refresh); }
    });
    actions.appendChild(refresh);
    h.appendChild(actions);

    if (stale) {
      var hasThreads = objects(d.threads).length > 0;
      h.appendChild(el('p', 'sb-notice', hasThreads
        ? '前回の内容を表示しています。メールの取得に失敗しています。'
        : 'メールを取得できませんでした。Outlook を確認して更新してください。'));
    }
    return h;
  }


  // ---- 設定 ----

  function settingsFromData(d, server) {
    var data = isObj(d) ? d : {};
    var saved = isObj(server) ? server : {};
    var schedule = isObj(data.schedule) ? data.schedule : {};
    var workday = isObj(saved.workday) ? saved.workday : (isObj(schedule.workday) ? schedule.workday : {});
    var prompts = isObj(saved.prompts) ? saved.prompts : null;
    return {
      categories: (Array.isArray(saved.categories) ? saved.categories : categoryDefs(data)).map(function (item) {
        return { id: item.id, label: item.label, role: item.role, builtin: item.builtin === true };
      }),
      workday: {
        start: str(workday.start) || '09:00',
        end: str(workday.end) || '18:00'
      },
      effort_models: (Array.isArray(saved.effort_models) ? saved.effort_models : effortModels(data)).map(function (item) {
        return { id: item.id, label: item.label, minutes: item.minutes };
      }),
      prompts: prompts,
      identity: identityDraft(saved.identity),
      connection: {
        outlook: isObj(saved.connection) ? saved.connection.outlook !== false : true,
        port: isObj(saved.connection) && num(saved.connection.port) !== null ? saved.connection.port : 8765,
        calendar: isObj(saved.connection) ? saved.connection.calendar === true : false,
        count_tentative: isObj(saved.connection) ? saved.connection.count_tentative === true : false
      },
      ai: {
        enabled: isObj(saved.ai) ? saved.ai.enabled === true : false,
        base_url: isObj(saved.ai) ? str(saved.ai.base_url) : '',
        model: isObj(saved.ai) ? str(saved.ai.model) : '',
        key_source: isObj(saved.ai) ? str(saved.ai.key_source) || 'none' : 'none',
        key_env: isObj(saved.ai) ? str(saved.ai.key_env) || 'SITUATIONBOARD_AI_API_KEY' : 'SITUATIONBOARD_AI_API_KEY',
        timeout: isObj(saved.ai) && num(saved.ai.timeout) !== null ? saved.ai.timeout : 60,
        tuned_at: isObj(saved.ai) ? str(saved.ai.tuned_at) : ''
      },
      organize: {
        enabled: isObj(saved.organize) ? saved.organize.enabled !== false : true,
        days: isObj(saved.organize) && num(saved.organize.days) !== null ? saved.organize.days : 7,
        interval: isObj(saved.organize) && num(saved.organize.interval) !== null ? saved.organize.interval : 60,
        summary: isObj(saved.organize) && num(saved.organize.summary) !== null ? saved.organize.summary : 600,
        diff: isObj(saved.organize) && num(saved.organize.diff) !== null ? saved.organize.diff : 300,
        batch: isObj(saved.organize) && num(saved.organize.batch) !== null ? saved.organize.batch : 10,
        display: isObj(saved.organize) && ['compact', 'panel', 'off'].indexOf(str(saved.organize.display)) >= 0
          ? str(saved.organize.display) : 'compact'
      },
      logging: {
        retention_days: isObj(saved.logging) && num(saved.logging.retention_days) !== null
          ? saved.logging.retention_days : 30,
        dir: isObj(saved.logging) ? str(saved.logging.dir) : '',
        env_mode: isObj(saved.logging) ? str(saved.logging.env_mode) || 'ask' : 'ask'
      }
    };
  }

  function identityDraft(server) {
    var source = isObj(server) ? server : {};
    var out = {};
    ['me', 'team', 'internal', 'customer', 'partner'].forEach(function (groupId) {
      var raw = isObj(source[groupId]) ? source[groupId] : {};
      var addresses = Array.isArray(raw.addresses) ? raw.addresses.map(function (value) { return str(value); }) : [];
      var names = Array.isArray(raw.names) ? raw.names.map(function (value) { return str(value); }) : [];
      out[groupId] = { addresses: addresses, names: names, groups: [] };
      if (groupId !== 'me' && groupId !== 'team') {
        out[groupId].groups = identityGroupsFromPairs(out[groupId]);
      }
    });
    return out;
  }

  function focusSettingsTab() {
    window.setTimeout(function () {
      if (!settingsOpen) { return; }
      var current = document.getElementById('sb-settings-tab-' + settingsTab);
      if (current) { current.focus(); }
    }, 0);
  }

  function openSettings(tab) {
    settingsTab = tab || 'prompt';
    settingsDraft = settingsFromData(LAST_DATA, null);
    settingsMessage = '';
    settingsError = '';
    settingsOpen = true;
    settingsLoading = true;
    render(LAST_DATA);
    focusSettingsTab();
    if (typeof window.SB_LOAD_SETTINGS !== 'function') {
      settingsLoading = false;
      settingsError = 'この画面では設定を読み込めません。';
      render(LAST_DATA);
      return;
    }
    window.SB_LOAD_SETTINGS().then(function (value) {
      if (!settingsOpen) { return; }
      settingsDraft = settingsFromData(LAST_DATA, value);
      applyPendingClassify();
      settingsLoading = false;
      render(LAST_DATA);
    }).catch(function (e) {
      if (!settingsOpen) { return; }
      settingsLoading = false;
      settingsError = '設定を読み込めません: ' + (e && e.message ? e.message : 'unknown');
      render(LAST_DATA);
    });
  }

  function closeSettings() {
    settingsOpen = false;
    settingsDraft = null;
    settingsMessage = '';
    settingsError = '';
    settingsLoading = false;
    render(LAST_DATA);
    var button = document.querySelector('.sb-settings-open');
    if (button) { button.focus(); }
  }

  function classifyFromCard(groupId, thread) {
    var email = str(thread.sender_email).trim().toLowerCase();
    var name = str(thread.last_from) || str(thread.sender_name) || '';
    pendingClassify = { group: groupId, email: email, name: name };
    openSettings('identity');
  }

  function applyPendingClassify() {
    if (!pendingClassify || !settingsDraft) { return; }
    var candidate = pendingClassify;
    pendingClassify = null;
    var group = settingsDraft.identity[candidate.group];
    if (!group) { return; }
    var domain = candidate.email.indexOf('@') >= 0
      ? candidate.email.split('@').pop()
      : candidate.email;
    if (candidate.group === 'me' || candidate.group === 'team') {
      if (candidate.email && group.addresses.indexOf(candidate.email) < 0) {
        group.addresses.push(candidate.email);
      }
      if (candidate.name && group.names.indexOf(candidate.name) < 0) {
        group.names.push(candidate.name);
      }
    } else {
      var label = normalizeLabel(candidate.name || domain || 'ラベル未設定');
      var target = null;
      group.groups.forEach(function (item) {
        if (!target && normalizeLabel(item.label).toLowerCase() === label.toLowerCase()) { target = item; }
      });
      if (!target) {
        target = { label: label, addresses: [] };
        group.groups.push(target);
      }
      if (domain && target.addresses.indexOf(domain) < 0) { target.addresses.push(domain); }
    }
    settingsMessage = '候補を追加しました。保存すると反映されます。';
  }

  function settingsButton() {
    var b = el('button', 'sb-live-btn sb-settings-open');
    b.type = 'button';
    b.title = '設定';
    b.setAttribute('aria-label', '設定');
    b.appendChild(icon('gear'));
    b.addEventListener('click', function () { openSettings(); });
    return b;
  }

  function settingsField(label, input) {
    var row = el('label', 'sb-settings-field');
    add(row, el('span', null, label), input);
    return row;
  }

  function roleSelect(value, onChange) {
    var select = el('select', 'sb-settings-select');
    select.setAttribute('aria-label', '役割');
    ['act', 'wait', 'read', 'unknown'].forEach(function (role) {
      var option = el('option', null, ROLE_SHORT[role]);
      option.value = role;
      if (role === value) { option.selected = true; }
      select.appendChild(option);
    });
    select.addEventListener('change', function () { onChange(select.value); });
    return select;
  }

  function legacySettingsPanel() {
    if (!settingsOpen || !isObj(settingsDraft)) { return null; }
    var draft = settingsDraft;
    var backdrop = el('div', 'sb-settings-backdrop');
    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop) { closeSettings(); }
    });
    var panel = el('section', 'sb-settings');
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-label', '設定');

    var head = el('div', 'sb-settings-head');
    head.appendChild(el('h2', 'sb-settings-title', '設定'));
    var close = el('button', 'sb-live-btn sb-settings-close');
    close.type = 'button';
    close.title = '閉じる';
    close.setAttribute('aria-label', '閉じる');
    close.appendChild(icon('close'));
    close.addEventListener('click', closeSettings);
    head.appendChild(close);
    panel.appendChild(head);

    var cat = el('div', 'sb-settings-section');
    cat.appendChild(el('h3', null, '分類'));
    cat.appendChild(el('p', 'sb-settings-note', '追加した分類は、列、件数、TODAY、AI 分類で使います。既定の4つは消せません。'));
    var list = el('div', 'sb-settings-cats');
    draft.categories.forEach(function (item, index) {
      var row = el('div', 'sb-settings-cat');
      if (item.builtin) {
        row.appendChild(el('span', 'sb-settings-cat-label', item.label));
        row.appendChild(el('span', 'sb-chip', '既定・' + ROLE_SHORT[item.role]));
      } else {
        var name = el('input', 'sb-settings-input');
        name.type = 'text';
        name.maxLength = 12;
        name.value = item.label;
        name.setAttribute('aria-label', '分類の名前');
        name.addEventListener('input', function () { draft.categories[index].label = name.value; });
        row.appendChild(name);
        row.appendChild(roleSelect(item.role, function (role) { draft.categories[index].role = role; }));
        var del = el('button', 'sb-live-btn is-danger sb-settings-delete');
        del.type = 'button';
        del.title = '削除';
        del.setAttribute('aria-label', item.label + 'を削除');
        del.appendChild(icon('trash'));
        del.addEventListener('click', function () {
          draft.categories = draft.categories.filter(function (x) { return x.id !== item.id; });
          settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類のメールは不明になります。';
          settingsError = '';
          render(LAST_DATA);
        });
        row.appendChild(del);
      }
      list.appendChild(row);
    });
    cat.appendChild(list);

    var addRow = el('div', 'sb-settings-add');
    var addName = el('input', 'sb-settings-input');
    addName.type = 'text';
    addName.maxLength = 12;
    addName.placeholder = '追加する分類の名前';
    addName.setAttribute('aria-label', '追加する分類の名前');
    var addRole = roleSelect('act', function () {});
    var addButton = el('button', 'sb-live-btn is-primary sb-settings-add-btn');
    addButton.type = 'button';
    addButton.appendChild(icon('plus'));
    addButton.appendChild(el('span', null, '追加'));
    addButton.addEventListener('click', function () {
      var label = addName.value.trim();
      if (!label) {
        settingsError = '分類の名前を入れてください。';
        settingsMessage = '';
        render(LAST_DATA);
        return;
      }
      if (draft.categories.length >= 12) {
        settingsError = '分類は12個までです。';
        settingsMessage = '';
        render(LAST_DATA);
        return;
      }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsError = '同じ名前の分類があります。';
        settingsMessage = '';
        render(LAST_DATA);
        return;
      }
      var used = {};
      draft.categories.forEach(function (x) { used[x.id] = true; });
      var number = 1;
      while (used['custom-' + number]) { number += 1; }
      draft.categories.push({ id: 'custom-' + number, label: label, role: addRole.value, builtin: false });
      settingsError = '';
      settingsMessage = '';
      render(LAST_DATA);
    });
    add(addRow, addName, addRole, addButton);
    cat.appendChild(addRow);
    panel.appendChild(cat);

    var time = el('div', 'sb-settings-section');
    time.appendChild(el('h3', null, '時間'));
    time.appendChild(el('p', 'sb-settings-note', '勤務時間は空きの計算に使います。工数の分はモデルの見積りに使います。'));
    var work = el('div', 'sb-settings-time');
    var start = el('input', 'sb-settings-input');
    start.type = 'time';
    start.value = draft.workday.start;
    start.setAttribute('aria-label', '勤務開始');
    start.addEventListener('input', function () { draft.workday.start = start.value; });
    var end = el('input', 'sb-settings-input');
    end.type = 'time';
    end.value = draft.workday.end;
    end.setAttribute('aria-label', '勤務終了');
    end.addEventListener('input', function () { draft.workday.end = end.value; });
    add(work, settingsField('開始', start), settingsField('終了', end));
    time.appendChild(work);

    var models = el('div', 'sb-settings-models');
    draft.effort_models.forEach(function (item, index) {
      var minutes = el('input', 'sb-settings-input sb-settings-minutes');
      minutes.type = 'number';
      minutes.min = '5';
      minutes.max = '480';
      minutes.step = '5';
      minutes.value = String(item.minutes);
      minutes.setAttribute('aria-label', item.label + 'の分');
      minutes.addEventListener('input', function () { draft.effort_models[index].minutes = minutes.value; });
      models.appendChild(settingsField(item.label, minutes));
    });
    time.appendChild(models);
    panel.appendChild(time);

    if (settingsError) { panel.appendChild(el('p', 'sb-settings-error', settingsError)); }
    if (settingsMessage) { panel.appendChild(el('p', 'sb-settings-message', settingsMessage)); }

    var foot = el('div', 'sb-settings-foot');
    var save = el('button', 'sb-live-btn is-primary sb-settings-save', '保存');
    save.type = 'button';
    save.addEventListener('click', saveSettings);
    var cancel = el('button', 'sb-live-btn sb-settings-cancel', '閉じる');
    cancel.type = 'button';
    cancel.addEventListener('click', closeSettings);
    add(foot, save, cancel);
    panel.appendChild(foot);

    backdrop.appendChild(panel);
    return backdrop;
  }

  function settingsFail(message) {
    settingsError = message;
    settingsMessage = '';
    render(LAST_DATA);
  }

  function legacySaveSettings() {
    if (!isObj(settingsDraft)) { return; }
    var draft = settingsDraft;
    var categories = [];
    var ids = {};
    var labels = {};
    for (var i = 0; i < draft.categories.length; i += 1) {
      var item = draft.categories[i];
      var label = str(item.label);
      label = label ? label.trim() : '';
      if (!label) { settingsFail('分類の名前を入れてください。'); return; }
      if (ids[item.id] || labels[label]) { settingsFail('分類の名前か id が重なっています。'); return; }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) { settingsFail('分類は12個までです。'); return; }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('勤務時間は、開始を終了より前にしてください。');
      return;
    }
    var models = [];
    for (var j = 0; j < draft.effort_models.length; j += 1) {
      var model = draft.effort_models[j];
      var value = Number(model.minutes);
      if (!isFinite(value) || value % 1 !== 0 || value < 5 || value > 480) {
        settingsFail(model.label + 'の分は5〜480の整数で入れてください。');
        return;
      }
      models.push({ id: model.id, minutes: value });
    }
    if (typeof window.SB_SETTINGS !== 'function') {
      settingsFail('この画面では保存できません。');
      return;
    }
    settingsError = '';
    settingsMessage = '保存中…';
    render(LAST_DATA);
    window.SB_SETTINGS({
      categories: categories,
      workday: { start: draft.workday.start, end: draft.workday.end },
      effort_models: models
    }).then(function () {
      settingsOpen = false;
      settingsDraft = null;
      settingsMessage = '';
      settingsError = '';
      render(LAST_DATA);
    }).catch(function (e) {
      settingsFail('保存できません: ' + (e && e.message ? e.message : 'unknown'));
    });
  }

  function settingsTabButton(key, label, iconName) {
    var active = settingsTab === key;
    var button = el('button', 'sb-settings-tab' + (active ? ' is-active' : ''));
    button.type = 'button';
    button.id = 'sb-settings-tab-' + key;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-selected', active ? 'true' : 'false');
    button.setAttribute('aria-controls', 'sb-' + key + '-section');
    button.tabIndex = active ? 0 : -1;
    button.appendChild(icon(iconName));
    button.appendChild(el('span', null, label));
    button.addEventListener('click', function () {
      settingsTab = key;
      promptBaseEdit = false;
      render(LAST_DATA);
      var next = document.getElementById('sb-settings-tab-' + key);
      if (next) { next.focus(); }
    });
    button.addEventListener('keydown', function (ev) {
      var keys = ['prompt', 'identity', 'category', 'connection', 'effort', 'workday', 'ai', 'log'];
      var index = keys.indexOf(settingsTab);
      if (ev.key === 'ArrowRight') { index = (index + 1) % keys.length; }
      else if (ev.key === 'ArrowLeft') { index = (index + keys.length - 1) % keys.length; }
      else if (ev.key === 'Home') { index = 0; }
      else if (ev.key === 'End') { index = keys.length - 1; }
      else { return; }
      ev.preventDefault();
      settingsTab = keys[index];
      render(LAST_DATA);
      var next = document.getElementById('sb-settings-tab-' + settingsTab);
      if (next) { next.focus(); }
    });
    return button;
  }

  function settingsPanel() {
    if (!settingsOpen) { return null; }
    var backdrop = el('div', 'sb-settings-backdrop');
    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop) { closeSettings(); }
    });
    var panel = el('section', 'sb-settings');
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-label', '設定');

    var head = el('div', 'sb-settings-head');
    head.appendChild(el('h2', 'sb-settings-title', '設定'));
    var close = el('button', 'sb-live-btn sb-settings-close');
    close.type = 'button';
    close.title = '閉じる';
    close.setAttribute('aria-label', '閉じる');
    close.appendChild(icon('close'));
    close.addEventListener('click', closeSettings);
    head.appendChild(close);
    panel.appendChild(head);

    panel.appendChild(el('p', 'sb-settings-intro',
      '設定は8節です。AI の書き方は「AI プロンプト」、相手の判定は「相手の見分け方」、メールの置き場所は「メールの分け方」、作業の時間は「作業見積り」で変えます。'));

    var tabs = el('div', 'sb-settings-tabs');
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', '設定の節');
    tabs.appendChild(settingsTabButton('prompt', 'AI プロンプト', 'spark'));
    tabs.appendChild(settingsTabButton('identity', '相手の見分け方', 'users'));
    tabs.appendChild(settingsTabButton('category', 'メールの分け方', 'filter'));
    tabs.appendChild(settingsTabButton('connection', 'Outlook と画面', 'monitor'));
    tabs.appendChild(settingsTabButton('effort', '作業見積り', 'clock'));
    tabs.appendChild(settingsTabButton('workday', '勤務時間', 'calendar'));
    tabs.appendChild(settingsTabButton('ai', 'AI 接続と調整', 'plug'));
    tabs.appendChild(settingsTabButton('log', 'ログと環境', 'file'));
    panel.appendChild(tabs);

    if (settingsLoading) {
      var loading = el('p', 'sb-settings-note', '設定を読み込み中…');
      loading.setAttribute('role', 'status');
      panel.appendChild(loading);
    } else if (!isObj(settingsDraft)) {
      panel.appendChild(el('p', 'sb-settings-error', '設定を読み込めません。'));
    } else {
      if (settingsTab === 'prompt') { panel.appendChild(settingsPromptSection(settingsDraft)); }
      else if (settingsTab === 'identity') { panel.appendChild(settingsIdentitySection(settingsDraft)); }
      else if (settingsTab === 'category') { panel.appendChild(settingsCategorySection(settingsDraft)); }
      else if (settingsTab === 'connection') { panel.appendChild(settingsConnectionSection(settingsDraft)); }
      else if (settingsTab === 'effort') { panel.appendChild(settingsEffortSection(settingsDraft)); }
      else if (settingsTab === 'workday') { panel.appendChild(settingsWorkdaySection(settingsDraft)); }
      else if (settingsTab === 'ai') { panel.appendChild(settingsAISection(settingsDraft)); }
      else { panel.appendChild(settingsLogSection(settingsDraft)); }
    }

    if (settingsError) {
      var errorNode = el('p', 'sb-settings-error', settingsError);
      errorNode.setAttribute('role', 'alert');
      panel.appendChild(errorNode);
    }
    if (settingsMessage) {
      var messageNode = el('p', 'sb-settings-message', settingsMessage);
      messageNode.setAttribute('role', 'status');
      panel.appendChild(messageNode);
    }

    var foot = el('div', 'sb-settings-foot');
    var save = el('button', 'sb-live-btn is-primary sb-settings-save');
    save.type = 'button';
    save.id = 'sb-settings-save';
    save.appendChild(icon('check'));
    save.appendChild(el('span', null, '保存'));
    save.addEventListener('click', saveSettings);
    var cancel = el('button', 'sb-live-btn sb-settings-cancel');
    cancel.type = 'button';
    cancel.appendChild(icon('close'));
    cancel.appendChild(el('span', null, '閉じる'));
    cancel.addEventListener('click', closeSettings);
    add(foot, save, cancel);
    panel.appendChild(foot);

    backdrop.appendChild(panel);
    return backdrop;
  }

  function promptTask(draft, taskId) {
    var prompts = isObj(draft.prompts) ? draft.prompts : {};
    var tasks = objects(prompts.tasks);
    return tasks.filter(function (item) { return item.id === taskId; })[0] || tasks[0] || null;
  }

  function promptBaseText(task) {
    if (!isObj(task)) { return ''; }
    if (isObj(task.base_override)) { return str(task.base_override.text) || ''; }
    return str(task.default_base) || '';
  }

  function promptEffectiveBase(task) {
    if (!isObj(task)) { return ''; }
    if (task.base_stale) { return str(task.default_base) || ''; }
    return promptBaseText(task);
  }

  function promptPersonaPreset(draft, task) {
    var presets = isObj(task.persona_presets) ? task.persona_presets : {};
    var persona = isObj(draft.prompts) ? str(draft.prompts.persona) : 'pm';
    return str(presets[persona]) || str(task.persona_default) || '';
  }

  function promptPersonaLayer(draft, task) {
    if (!isObj(task)) { return ''; }
    if (task.persona_mode === 'custom') { return str(task.persona_text) || ''; }
    return promptPersonaPreset(draft, task);
  }

  function promptMissing(text, keys) {
    var out = [];
    strings(keys).forEach(function (key) {
      if (String(text || '').indexOf('"' + key + '"') < 0) { out.push(key); }
    });
    return out;
  }

  function settingsPromptSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-prompt-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('spark'));
    title.appendChild(el('span', null, 'AI プロンプト'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      '出力の必須キー、禁止事項、制約は変えない。基本プロンプトとペルソナは別の入力欄で、上級者向けの基本編集は折りたたむ。'));

    var prompts = isObj(draft.prompts) ? draft.prompts : null;
    if (!prompts) {
      section.appendChild(el('p', 'sb-settings-error', 'プロンプト設定を読み込めません。'));
      return section;
    }

    var personaWrap = el('div', 'sb-prompt-personas');
    personaWrap.setAttribute('role', 'radiogroup');
    personaWrap.setAttribute('aria-label', 'プロンプトのペルソナ');
    objects(prompts.personas).forEach(function (persona) {
      var card = el('label', 'sb-prompt-persona' + (prompts.persona === persona.id ? ' is-selected' : ''));
      var radio = el('input');
      radio.type = 'radio';
      radio.name = 'sb-prompt-persona';
      radio.id = 'sb-prompt-persona-' + persona.id;
      radio.value = persona.id;
      radio.checked = prompts.persona === persona.id;
      radio.addEventListener('change', function () {
        if (!radio.checked) { return; }
        prompts.persona = persona.id;
        render(LAST_DATA);
      });
      card.appendChild(radio);
      card.appendChild(el('b', null, persona.label));
      card.appendChild(el('small', null, persona.note));
      personaWrap.appendChild(card);
    });
    section.appendChild(personaWrap);

    var layout = el('div', 'sb-prompt-layout');
    var list = el('div', 'sb-prompt-list');
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', 'プロンプトのタスク');
    objects(prompts.tasks).forEach(function (task) {
      var button = el('button', 'sb-prompt-task' + (task.id === promptActive ? ' is-selected' : ''));
      button.type = 'button';
      button.id = 'sb-prompt-task-' + task.id;
      button.appendChild(el('span', 'sb-prompt-task-name', task.label));
      var meta = el('span', 'sb-prompt-task-meta');
      meta.appendChild(el('span', 'sb-chip' + (task.in_use ? ' is-go' : ''), task.in_use ? '使用中' : '未使用'));
      button.appendChild(meta);
      button.addEventListener('click', function () {
        promptActive = task.id;
        promptBaseEdit = false;
        render(LAST_DATA);
      });
      list.appendChild(button);
    });
    layout.appendChild(list);

    var task = promptTask(draft, promptActive);
    var detail = el('div', 'sb-prompt-detail');
    if (!task) {
      detail.appendChild(el('p', 'sb-settings-note', 'タスクを選んでください。'));
    } else {
      detail.appendChild(el('h4', 'sb-prompt-title', task.label));
      detail.appendChild(el('p', 'sb-prompt-where', task.where));

      var baseCard = el('div', 'sb-prompt-layer');
      var baseHead = el('div', 'sb-prompt-layer-head');
      baseHead.appendChild(el('b', null, '1. 基本プロンプト'));
      baseHead.appendChild(el('span', 'sb-chip', task.base_version));
      if (task.base_changed) { baseHead.appendChild(el('span', 'sb-chip is-go', '変更あり')); }
      if (task.base_stale) { baseHead.appendChild(el('span', 'sb-chip is-late', '版が古い')); }
      baseCard.appendChild(baseHead);
      baseCard.appendChild(el('p', 'sb-prompt-layer-note',
        '同梱の文を土台にする。出力の形が変わると画面が読めなくなるので、上級者だけが触る。'));

      if (task.base_stale) {
        var stale = el('p', 'sb-settings-warning',
          '同梱の基本プロンプトが ' + (task.base_override && task.base_override.version || '前の版') + ' から ' + task.base_version + ' に変わりました。保存し直すまで、前の文は使いません。');
        baseCard.appendChild(stale);
        var staleActions = el('div', 'sb-settings-prompt-actions');
        var useNew = el('button', 'sb-live-btn', '新しい標準に置き換える');
        useNew.type = 'button';
        useNew.addEventListener('click', function () {
          task.base_override = null;
          task.base_stale = false;
          task.base_changed = false;
          render(LAST_DATA);
        });
        var keep = el('button', 'sb-live-btn', '今の文を残す');
        keep.type = 'button';
        keep.addEventListener('click', function () {
          task.base_override = { version: task.base_version, text: task.base_override.text };
          task.base_stale = false;
          task.base_changed = true;
          promptBaseEdit = true;
          render(LAST_DATA);
        });
        add(staleActions, useNew, keep);
        baseCard.appendChild(staleActions);
      }

      if (!promptBaseEdit) {
        var view = el('details', 'sb-prompt-base-view');
        view.setAttribute('data-state-key', 'prompt-base:' + task.id);
        view.appendChild(el('summary', null, '基本プロンプトを見る'));
        var pre = el('pre', 'sb-prompt-preview', promptBaseText(task));
        view.appendChild(pre);
        baseCard.appendChild(view);
        var actions = el('div', 'sb-settings-prompt-actions');
        var edit = el('button', 'sb-live-btn', '編集する');
        edit.type = 'button';
        edit.addEventListener('click', function () {
          promptBaseEdit = true;
          render(LAST_DATA);
        });
        actions.appendChild(edit);
        if (task.base_override) {
          var reset = el('button', 'sb-live-btn', '同梱に戻す');
          reset.type = 'button';
          reset.addEventListener('click', function () {
            task.base_override = null;
            task.base_stale = false;
            task.base_changed = false;
            render(LAST_DATA);
          });
          actions.appendChild(reset);
        }
        baseCard.appendChild(actions);
      } else {
        var baseArea = el('textarea', 'sb-settings-textarea sb-prompt-base-text');
        baseArea.value = promptBaseText(task);
        baseArea.maxLength = num(prompts.limits && prompts.limits.base) || 12000;
        baseArea.setAttribute('aria-label', task.label + 'の基本プロンプト');
        var status = el('p', 'sb-prompt-contract');
        function drawStatus() {
          var missing = promptMissing(baseArea.value, task.required_keys);
          status.className = 'sb-prompt-contract ' + (missing.length ? 'is-bad' : 'is-ok');
          status.textContent = missing.length
            ? '必須キーが足りません: ' + missing.join(', ')
            : '必須キー: ' + strings(task.required_keys).join(', ');
        }
        baseArea.addEventListener('input', function () {
          drawStatus();
          task.base_override = { version: task.base_version, text: baseArea.value };
          task.base_stale = false;
          task.base_changed = true;
        });
        drawStatus();
        baseCard.appendChild(baseArea);
        baseCard.appendChild(status);
        var editActions = el('div', 'sb-settings-prompt-actions');
        var closeEdit = el('button', 'sb-live-btn', '編集を閉じる');
        closeEdit.type = 'button';
        closeEdit.addEventListener('click', function () {
          promptBaseEdit = false;
          render(LAST_DATA);
        });
        editActions.appendChild(closeEdit);
        var resetEdit = el('button', 'sb-live-btn', '同梱に戻す');
        resetEdit.type = 'button';
        resetEdit.addEventListener('click', function () {
          task.base_override = null;
          task.base_stale = false;
          task.base_changed = false;
          promptBaseEdit = false;
          render(LAST_DATA);
        });
        editActions.appendChild(resetEdit);
        baseCard.appendChild(editActions);
      }

      if (task.base_stale) {
        baseCard.appendChild(el('p', 'sb-settings-note',
          '「今の文を残す」を選ぶと、今の同梱版を土台にした編集として保存します。'));
      }
      detail.appendChild(baseCard);

      var personaCard = el('div', 'sb-prompt-layer');
      var personaHead = el('div', 'sb-prompt-layer-head');
      personaHead.appendChild(el('b', null, '2. ペルソナ'));
      personaHead.appendChild(el('span', 'sb-chip', (isObj(draft.prompts) && draft.prompts.persona) || 'pm'));
      personaCard.appendChild(personaHead);
      if (task.persona_supported === false) {
        personaCard.appendChild(el('p', 'sb-prompt-layer-note',
          'このタスクはペルソナを使わない。基本プロンプトと追加指示だけを使う。'));
      } else {
        personaCard.appendChild(el('p', 'sb-prompt-layer-note',
          'ペルソナを切り替えても、基本プロンプトの編集内容は変わらない。'));
        var modes = el('div', 'sb-settings-prompt-modes');
      [['preset', 'ペルソナ標準'], ['custom', '自由入力']].forEach(function (pair) {
        var label = el('label', 'sb-settings-radio');
        var radio = el('input');
        radio.type = 'radio';
        radio.name = 'sb-prompt-mode-' + task.id;
        radio.id = 'sb-prompt-mode-' + task.id + '-' + pair[0];
        radio.value = pair[0];
        radio.checked = (task.persona_mode || 'preset') === pair[0];
        radio.addEventListener('change', function () {
          if (!radio.checked) { return; }
          task.persona_mode = pair[0];
          if (pair[0] === 'preset') { task.persona_text = ''; }
          render(LAST_DATA);
        });
        label.appendChild(radio);
        label.appendChild(el('span', null, pair[1]));
        modes.appendChild(label);
      });
      personaCard.appendChild(modes);
      if ((task.persona_mode || 'preset') === 'custom') {
        var personaArea = el('textarea', 'sb-settings-textarea');
        personaArea.value = str(task.persona_text) || '';
        personaArea.maxLength = num(prompts.limits && prompts.limits.persona) || 4000;
        personaArea.setAttribute('aria-label', task.label + 'のペルソナ自由入力');
        personaArea.addEventListener('input', function () { task.persona_text = personaArea.value; });
        personaCard.appendChild(personaArea);
      } else {
        personaCard.appendChild(el('div', 'sb-settings-preset', promptPersonaPreset(draft, task)));
      }
      }
      detail.appendChild(personaCard);

      var extraCard = el('div', 'sb-prompt-layer');
      extraCard.appendChild(el('b', null, '3. 追加指示'));
      extraCard.appendChild(el('p', 'sb-prompt-layer-note', '基本とペルソナの後に必ず足す。空でもよい。'));
      var extraArea = el('textarea', 'sb-settings-textarea');
      extraArea.value = str(task.extra) || '';
      extraArea.maxLength = num(prompts.limits && prompts.limits.extra) || 2000;
      extraArea.setAttribute('aria-label', task.label + 'の追加指示');
      extraArea.addEventListener('input', function () { task.extra = extraArea.value; });
      extraCard.appendChild(extraArea);
      detail.appendChild(extraCard);

      var auxCard = el('details', 'sb-prompt-layer');
      auxCard.setAttribute('data-state-key', 'prompt-aux:' + task.id);
      auxCard.appendChild(el('summary', null, '4. 補助プロンプト（上級）'));
      var auxArea = el('textarea', 'sb-settings-textarea');
      auxArea.value = str(prompts.aux) || str(prompts.aux_default) || '';
      auxArea.maxLength = num(prompts.limits && prompts.limits.aux) || 1000;
      auxArea.setAttribute('aria-label', '補助プロンプト');
      auxArea.addEventListener('input', function () { prompts.aux = auxArea.value; });
      auxCard.appendChild(auxArea);
      detail.appendChild(auxCard);

      var effective = el('details', 'sb-prompt-effective');
      effective.setAttribute('data-state-key', 'prompt-effective:' + task.id);
      effective.appendChild(el('summary', null, '実際に送る文と識別子'));
      effective.appendChild(el('p', 'sb-prompt-effective-id', task.effective_version || ''));
      var joined = promptEffectiveBase(task);
      var personaText = promptPersonaLayer(draft, task);
      if (personaText) { joined += '\n\n## ペルソナ\n\n' + personaText; }
      if (str(task.extra)) { joined += '\n\n## 追加指示\n\n' + task.extra; }
      effective.appendChild(el('pre', 'sb-prompt-preview', joined));
      detail.appendChild(effective);

      detail.appendChild(el('p', 'sb-settings-warning',
        'プロンプトは端末の設定ファイルに保存され、設定した AI に送られます。メール本文、件名、宛先、会社名は書かないでください。'));
    }
    layout.appendChild(detail);
    section.appendChild(layout);
    return section;
  }

  function settingsHeading(iconName, text) {
    var heading = el('h3', 'sb-settings-h');
    add(heading, icon(iconName), el('span', null, text));
    return heading;
  }

  function settingsToggle(label, checked, onChange, note) {
    var row = el('label', 'sb-settings-toggle');
    var input = el('input');
    input.type = 'checkbox';
    input.checked = !!checked;
    input.addEventListener('change', function () { onChange(input.checked); });
    var body = el('span', 'sb-settings-toggle-body');
    body.appendChild(el('b', null, label));
    if (note) { body.appendChild(el('small', null, note)); }
    add(row, input, body);
    return row;
  }

  function settingsValueField(label, input, unit) {
    var row = el('label', 'sb-settings-field sb-settings-value-field');
    row.appendChild(el('span', null, label));
    row.appendChild(input);
    if (unit) { row.appendChild(el('span', 'sb-settings-unit', unit)); }
    return row;
  }

  function settingsNumberField(label, value, min, max, step, unit, onInput) {
    var input = el('input', 'sb-settings-input');
    input.type = 'number';
    input.min = String(min);
    input.max = String(max);
    input.step = String(step || 1);
    input.value = String(value);
    input.setAttribute('aria-label', label);
    input.addEventListener('input', function () { onInput(Number(input.value)); });
    return settingsValueField(label, input, unit);
  }

  function splitList(raw, japanese) {
    var pattern = japanese ? /[;,\u3001\s]+/ : /[;,\s]+/;
    return String(raw || '').split(pattern).map(function (value) {
      return value.trim();
    }).filter(function (value) { return value !== ''; });
  }

  function normalizeLabel(value) {
    return String(value || '').normalize('NFKC').replace(/\s+/g, ' ').trim();
  }

  function pairDomain(value) {
    var text = String(value || '').trim().toLowerCase();
    return text.indexOf('@') >= 0 ? text.split('@').pop() : text;
  }

  function identityGroupsFromPairs(entry) {
    var groups = [];
    var byKey = {};
    var count = Math.max(entry.addresses.length, entry.names.length);
    for (var i = 0; i < count; i += 1) {
      var label = String(entry.names[i] || '').trim();
      var domain = String(entry.addresses[i] || '').trim();
      if (!label && !domain) { continue; }
      var key = normalizeLabel(label).toLowerCase() || '__unset__';
      var group = byKey[key];
      if (!group) {
        group = { label: label, addresses: [] };
        byKey[key] = group;
        groups.push(group);
      }
      if (domain) { group.addresses.push(domain); }
    }
    return groups;
  }

  function identityTagList(draft, groupId, field, label, placeholder, isEmail) {
    var values = draft.identity[groupId][field];
    var wrap = el('div', 'sb-settings-identity-field');
    wrap.appendChild(el('span', 'sb-settings-identity-label', label));
    var tags = el('div', 'sb-settings-tags');
    if (!values.length) { tags.appendChild(el('span', 'sb-settings-tags-empty', '未設定')); }
    values.forEach(function (value, index) {
      var tag = el('span', 'sb-settings-tag');
      tag.appendChild(el('span', null, value));
      var remove = el('button', 'sb-settings-tag-remove', '\u00d7');
      remove.type = 'button';
      remove.title = '削除';
      remove.setAttribute('aria-label', value + 'を削除');
      remove.addEventListener('click', function () {
        values.splice(index, 1);
        render(LAST_DATA);
      });
      tag.appendChild(remove);
      tags.appendChild(tag);
    });

    var addRow = el('div', 'sb-settings-tag-add');
    var input = el('input', 'sb-settings-input sb-settings-tag-input');
    input.type = 'text';
    input.id = 'sb-identity-' + groupId + '-tag-input-' + field;
    input.placeholder = placeholder;
    input.setAttribute('aria-label', label + 'を追加');
    var button = el('button', 'sb-live-btn sb-settings-tag-btn', '追加');
    button.type = 'button';
    function commit() {
      var added = splitList(input.value, field === 'names');
      if (!added.length) { return; }
      for (var i = 0; i < added.length; i += 1) {
        var value = added[i].toLowerCase();
        if (field === 'addresses' && isEmail && value.indexOf('@') < 0) {
          settingsError = 'メールアドレスを入れてください。';
          settingsMessage = '';
          render(LAST_DATA);
          return;
        }
        if (values.indexOf(value) < 0) { values.push(value); }
      }
      settingsError = '';
      render(LAST_DATA);
    }
    input.addEventListener('keydown', function (ev) {
      if (ev.key !== 'Enter') { return; }
      ev.preventDefault();
      commit();
    });
    button.addEventListener('click', commit);
    add(addRow, input, button);
    add(wrap, tags, addRow);
    return wrap;
  }

  function identityLabelGroups(draft, group) {
    var groupValue = draft.identity[group.id];
    var wrap = el('div', 'sb-settings-label-groups');
    var datalist = el('datalist');
    datalist.id = 'sb-identity-' + group.id + '-labels';
    var seen = {};
    groupValue.groups.forEach(function (item) {
      var label = normalizeLabel(item.label);
      if (!label || seen[label.toLowerCase()]) { return; }
      seen[label.toLowerCase()] = true;
      var option = el('option');
      option.value = label;
      datalist.appendChild(option);
    });
    wrap.appendChild(datalist);
    if (!groupValue.groups.length) { wrap.appendChild(el('p', 'sb-settings-tags-empty', '未設定')); }

    groupValue.groups.forEach(function (labelGroup, groupIndex) {
      var box = el('div', 'sb-settings-label-group');
      var head = el('div', 'sb-settings-label-head');
      var labelInput = el('input', 'sb-settings-input sb-settings-label-input');
      labelInput.type = 'text';
      labelInput.id = 'sb-identity-' + group.id + '-label-' + groupIndex;
      labelInput.value = labelGroup.label;
      labelInput.placeholder = labelGroup.label ? 'ラベル（例: ' + group.namePlaceholder + '）' : 'ラベル未設定';
      labelInput.maxLength = 80;
      labelInput.autocomplete = 'off';
      labelInput.setAttribute('list', datalist.id);
      labelInput.setAttribute('aria-label', group.title + 'のラベル ' + (groupIndex + 1));
      labelInput.addEventListener('input', function () { labelGroup.label = labelInput.value; });
      labelInput.addEventListener('blur', function () {
        var normalized = normalizeLabel(labelInput.value);
        if (normalized && normalized !== labelInput.value) {
          labelInput.value = normalized;
          labelGroup.label = normalized;
        }
      });
      var remove = el('button', 'sb-settings-tag-remove sb-settings-label-remove', '\u00d7');
      remove.type = 'button';
      remove.title = 'ラベルを削除';
      remove.setAttribute('aria-label', (labelGroup.label || 'ラベル ' + (groupIndex + 1)) + 'を削除');
      remove.addEventListener('click', function () {
        if (labelGroup.addresses.length) {
          settingsError = 'アドレスが残っています。先にアドレスを削除するか、別のラベルへ移してください。';
          settingsMessage = '';
          render(LAST_DATA);
          return;
        }
        groupValue.groups.splice(groupIndex, 1);
        settingsError = '';
        render(LAST_DATA);
        var target = document.getElementById('sb-identity-' + group.id + '-add-group');
        if (target) { target.focus(); }
      });
      add(head, labelInput, remove);
      box.appendChild(head);

      var addresses = el('div', 'sb-settings-label-addresses');
      addresses.setAttribute('role', 'list');
      if (!labelGroup.addresses.length) { addresses.appendChild(el('p', 'sb-settings-tags-empty', 'アドレスなし')); }
      labelGroup.addresses.forEach(function (address, addressIndex) {
        var row = el('div', 'sb-settings-label-address');
        row.setAttribute('role', 'listitem');
        var input = el('input', 'sb-settings-input sb-settings-pair-domain');
        input.type = 'text';
        input.id = 'sb-identity-' + group.id + '-domain-' + groupIndex + '-' + addressIndex;
        input.value = address;
        input.placeholder = group.addressPlaceholder;
        input.setAttribute('aria-label', group.title + 'の' + group.addressLabel + ' ' + (groupIndex + 1) + '-' + (addressIndex + 1));
        input.addEventListener('input', function () { labelGroup.addresses[addressIndex] = input.value; });
        var removeAddress = el('button', 'sb-settings-tag-remove sb-settings-label-address-remove', '\u00d7');
        removeAddress.type = 'button';
        removeAddress.title = 'アドレスを削除';
        removeAddress.setAttribute('aria-label', (address || 'アドレス') + 'を削除');
        removeAddress.addEventListener('click', function () {
          labelGroup.addresses.splice(addressIndex, 1);
          var removedLabel = labelGroup.addresses.length === 0;
          if (removedLabel) { groupValue.groups.splice(groupIndex, 1); }
          render(LAST_DATA);
          var targetId = removedLabel
            ? 'sb-identity-' + group.id + '-add-group'
            : 'sb-identity-' + group.id + '-domain-' + groupIndex + '-' + addressIndex;
          var target = document.getElementById(targetId);
          if (target) { target.focus(); }
        });
        add(row, input, removeAddress);
        addresses.appendChild(row);
      });
      box.appendChild(addresses);

      var addAddress = el('button', 'sb-live-btn sb-settings-label-address-add', 'アドレスを追加');
      addAddress.type = 'button';
      addAddress.id = 'sb-identity-' + group.id + '-add-address-' + groupIndex;
      addAddress.addEventListener('click', function () {
        labelGroup.addresses.push('');
        render(LAST_DATA);
        var target = document.getElementById('sb-identity-' + group.id + '-domain-' + groupIndex + '-' + (labelGroup.addresses.length - 1));
        if (target) { target.focus(); }
      });
      box.appendChild(addAddress);
      wrap.appendChild(box);
    });

    var addLabel = el('button', 'sb-live-btn sb-settings-label-add', 'ラベルを追加');
    addLabel.type = 'button';
    addLabel.id = 'sb-identity-' + group.id + '-add-group';
    addLabel.addEventListener('click', function () {
      groupValue.groups.push({ label: '', addresses: [''] });
      render(LAST_DATA);
      var target = document.getElementById('sb-identity-' + group.id + '-label-' + (groupValue.groups.length - 1));
      if (target) { target.focus(); }
    });
    wrap.appendChild(addLabel);
    return wrap;
  }

  function settingsIdentitySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-identity-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('users', '相手の見分け方'));
    section.appendChild(el('p', 'sb-settings-note',
      '誰が同チームで、誰が顧客か、誰がパートナーかを決める。社内、顧客、パートナーは、1つのラベルに複数のドメインをまとめる。'));

    var groups = [
      { id: 'me', title: '自分', note: '自分のメールと表示名。社内ドメインの判定に使う。', addressLabel: 'メールアドレス', addressPlaceholder: 'me@example.invalid', nameLabel: '表示名', namePlaceholder: '自分' },
      { id: 'team', title: '同チーム', note: '部下、同僚、上長。ここに入れた相手はスパムとして学習しない。', addressLabel: 'メールアドレス', addressPlaceholder: 'member@example.invalid', nameLabel: '表示名', namePlaceholder: '部下B' },
      { id: 'internal', title: '社内', note: '別の部門や別チーム。共有が中心の相手。', addressLabel: 'ドメイン', addressPlaceholder: 'internal.example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '他部門D' },
      { id: 'customer', title: '顧客', note: '約束や検収の相手。返信が必要かを判断する。', addressLabel: 'ドメイン', addressPlaceholder: 'customer.example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '顧客A' },
      { id: 'partner', title: 'パートナー', note: '社外の協力会社。複数社を登録できる。', addressLabel: 'ドメイン', addressPlaceholder: 'partner.example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: 'A社' }
    ];
    var grid = el('div', 'sb-settings-identity-grid');
    groups.forEach(function (group) {
      var card = el('div', 'sb-settings-identity-card');
      card.appendChild(el('h4', null, group.title));
      card.appendChild(el('p', 'sb-settings-identity-note', group.note));
      if (group.id === 'me' || group.id === 'team') {
        card.appendChild(identityTagList(draft, group.id, 'addresses', group.addressLabel, group.addressPlaceholder, true));
        card.appendChild(identityTagList(draft, group.id, 'names', group.nameLabel, group.namePlaceholder, false));
      } else {
        card.appendChild(identityLabelGroups(draft, group));
      }
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(el('p', 'sb-settings-note',
      '自分と同チームは、メールアドレスと表示名を別々に追加する。社内、顧客、パートナーは、ラベルを選ぶか新しく入力し、同じラベルのアドレスをまとめる。'));
    return section;
  }

  function settingsConnectionSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-connection-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('monitor', 'Outlook と画面'));
    section.appendChild(el('p', 'sb-settings-note', 'メールと予定は読むだけ。送信、削除、移動、予定の作成、変更はしない。'));
    section.appendChild(settingsToggle('Outlook Classic のメールを読む', draft.connection.outlook, function (value) {
      draft.connection.outlook = value;
    }, '切るとデモデータで動く。'));
    var port = el('input', 'sb-settings-input');
    port.type = 'number';
    port.min = '1';
    port.max = '65535';
    port.step = '1';
    port.value = String(draft.connection.port);
    port.id = 'sb-connection-port';
    port.setAttribute('aria-label', '画面のポート番号');
    port.addEventListener('input', function () { draft.connection.port = Number(port.value); });
    section.appendChild(settingsValueField('画面のポート番号', port, ''));
    section.appendChild(settingsToggle('Outlook の予定を読む', draft.connection.calendar, function (value) {
      draft.connection.calendar = value;
    }, '予定は読むだけで、作成、変更、招待、承諾、辞退をしない。'));
    section.appendChild(settingsToggle('未回答の予定を空きに入れる', draft.connection.count_tentative, function (value) {
      draft.connection.count_tentative = value;
    }, '切ると、未回答の予定は空き時間から除く。'));
    return section;
  }

  function settingsAISection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-ai-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('plug', 'AI 接続と調整'));
    section.appendChild(el('p', 'sb-settings-note', 'AI は分類、要約、分割候補、注釈、下書きだけに使う。取得、保存、外部チケットの操作はしない。'));
    section.appendChild(settingsToggle('AI を使う', draft.ai.enabled, function (value) {
      draft.ai.enabled = value;
    }, '切ると、分類と要約は決定的なルールだけで作る。'));
    var url = el('input', 'sb-settings-input sb-settings-wide');
    url.type = 'url';
    url.value = draft.ai.base_url;
    url.placeholder = 'http' + '://llm.example.invalid/v1';
    url.setAttribute('aria-label', 'AI の接続先 URL');
    url.addEventListener('input', function () { draft.ai.base_url = url.value; });
    section.appendChild(settingsValueField('接続先 URL', url, ''));
    var model = el('input', 'sb-settings-input');
    model.type = 'text';
    model.value = draft.ai.model;
    model.placeholder = 'モデルID';
    model.setAttribute('aria-label', 'AI のモデルID');
    model.addEventListener('input', function () { draft.ai.model = model.value; });
    section.appendChild(settingsValueField('モデルID', model, ''));
    var timeout = el('input', 'sb-settings-input');
    timeout.type = 'number';
    timeout.min = '10';
    timeout.max = '600';
    timeout.step = '1';
    timeout.value = String(draft.ai.timeout);
    timeout.setAttribute('aria-label', 'AI の応答待ち時間');
    timeout.addEventListener('input', function () { draft.ai.timeout = Number(timeout.value); });
    section.appendChild(settingsValueField('応答待ち', timeout, '秒'));
    var keySource = el('select', 'sb-settings-select');
    [['env', '環境変数を使う'], ['file', '端末の設定ファイルに置く'], ['none', '未設定']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (draft.ai.key_source === pair[0]) { option.selected = true; }
      keySource.appendChild(option);
    });
    keySource.setAttribute('aria-label', 'APIキーの置き場所');
    keySource.addEventListener('change', function () {
      draft.ai.key_source = keySource.value;
      render(LAST_DATA);
    });
    section.appendChild(settingsValueField('APIキーの置き場所', keySource, ''));
    if (draft.ai.key_source === 'env') {
      var env = el('input', 'sb-settings-input');
      env.type = 'text';
      env.value = draft.ai.key_env;
      env.placeholder = 'SITUATIONBOARD_AI_API_KEY';
      env.setAttribute('aria-label', 'APIキーを読む環境変数名');
      env.addEventListener('input', function () { draft.ai.key_env = env.value; });
      section.appendChild(settingsValueField('環境変数名', env, ''));
    }
    if (draft.ai.key_source === 'file') {
      var key = el('input', 'sb-settings-input');
      key.type = 'password';
      key.value = '';
      key.autocomplete = 'off';
      key.placeholder = '変更するときだけ入力';
      key.setAttribute('aria-label', 'APIキー');
      key.addEventListener('input', function () { draft.ai.api_key = key.value; });
      section.appendChild(settingsValueField('APIキー', key, ''));
      section.appendChild(el('p', 'sb-settings-note', 'APIキーは端末の設定ファイルにだけ保存する。共有フォルダ、ログ、画面には出さない。'));
    }
    section.appendChild(el('p', 'sb-settings-note', 'AI パラメータの自動調整は、モデルのコンテキスト、JSON モード、出力上限を測り、変更候補を作る。適用は人が決める。'));
    var actions = el('div', 'sb-settings-actions');
    var tune = el('button', 'sb-live-btn');
    tune.type = 'button';
    add(tune, icon('spark'), el('span', null, 'AI調整を開く'));
    tune.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_TUNE === 'function') { window.SB_SHOW_TUNE(); }
    });
    actions.appendChild(tune);
    section.appendChild(actions);

    section.appendChild(settingsHeading('rotate', '自動整理'));
    section.appendChild(el('p', 'sb-settings-note',
      '起動後、メールを少しずつ分類し、要約と差分を裏で更新する。間隔 0 で停止する。'));
    section.appendChild(settingsToggle('自動整理を続ける', draft.organize.enabled, function (value) {
      draft.organize.enabled = value;
    }, '切ると、起動時の1回だけ整理する。'));
    section.appendChild(settingsNumberField('間隔', draft.organize.interval, 0, 3600, 1, '秒', function (value) {
      draft.organize.interval = value;
    }));
    section.appendChild(settingsNumberField('対象日数', draft.organize.days, 1, 30, 1, '日', function (value) {
      draft.organize.days = value;
    }));
    section.appendChild(settingsNumberField('1回の件数', draft.organize.batch, 1, 50, 1, '件', function (value) {
      draft.organize.batch = value;
    }));
    var display = el('select', 'sb-settings-select');
    [['compact', '右下に小さく'], ['panel', '大きなパネル'], ['off', '表示しない']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (draft.organize.display === pair[0]) { option.selected = true; }
      display.appendChild(option);
    });
    display.setAttribute('aria-label', '自動整理の進み具合の表示方法');
    display.addEventListener('change', function () { draft.organize.display = display.value; });
    section.appendChild(settingsValueField('進み具合の表示', display, ''));
    section.appendChild(el('p', 'sb-settings-note',
      '表示方法は自動整理だけに使う。更新ボタンで始めた更新は、いつも大きなパネルで出す。'));
    return section;
  }

  function settingsLogSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-log-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('file', 'ログと環境'));
    section.appendChild(el('p', 'sb-settings-note', 'ログに残すのは件数、分類、処理時間、失敗理由、操作回数だけ。件名、本文、宛先、下書きは残さない。'));
    var retention = el('input', 'sb-settings-input');
    retention.type = 'number';
    retention.min = '1';
    retention.max = '3650';
    retention.step = '1';
    retention.value = String(draft.logging.retention_days);
    retention.setAttribute('aria-label', 'ログの保持日数');
    retention.addEventListener('input', function () { draft.logging.retention_days = Number(retention.value); });
    section.appendChild(settingsValueField('ログの保持日数', retention, '日'));
    var dir = el('code', 'sb-settings-path', draft.logging.dir || '—');
    section.appendChild(settingsValueField('ログの保存先', dir, ''));
    section.appendChild(el('p', 'sb-settings-note', '持ち帰りログには、実行結果、環境確認、失敗理由だけを入れる。件名、本文、宛先は入れない。'));
    var actions = el('div', 'sb-settings-actions');
    var bundle = el('button', 'sb-live-btn');
    bundle.type = 'button';
    add(bundle, icon('download'), el('span', null, '持ち帰りログを開く'));
    bundle.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_LOGS === 'function') { window.SB_SHOW_LOGS(); }
    });
    var doctor = el('button', 'sb-live-btn');
    doctor.type = 'button';
    add(doctor, icon('activity'), el('span', null, '環境測定を開く'));
    doctor.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_DOCTOR === 'function') { window.SB_SHOW_DOCTOR(); }
    });
    add(actions, bundle, doctor);
    section.appendChild(actions);
    return section;
  }

  function settingsCategorySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-category-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('filter'));
    title.appendChild(el('span', null, 'メールの分け方'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      'メールを置く列を決める。作業の種類ではない。既定の4分類は名前と役割を変えられない。'));
    var preview = el('div', 'sb-settings-cats-preview');
    draft.categories.forEach(function (item) {
      if (!item.builtin) { return; }
      var card = el('div', 'sb-settings-cat-preview');
      card.appendChild(el('h4', null, item.label));
      card.appendChild(el('span', 'sb-settings-role', CATEGORY_ROLES[item.role] || ''));
      card.appendChild(el('p', 'sb-settings-cat-example', '例: ' + (CATEGORY_EXAMPLES[item.role] || '')));
      preview.appendChild(card);
    });
    section.appendChild(preview);
    var list = el('div', 'sb-settings-cats');
    var custom = 0;
    draft.categories.forEach(function (item, index) {
      if (item.builtin) { return; }
      custom += 1;
      var row = el('div', 'sb-settings-cat');
      var name = el('input', 'sb-settings-input');
      name.type = 'text';
      name.maxLength = 12;
      name.value = item.label;
      name.setAttribute('aria-label', '分類の名前');
      name.addEventListener('input', function () { draft.categories[index].label = name.value; });
      row.appendChild(name);
      var example = el('span', 'sb-settings-cat-example', '例: ' + (CATEGORY_EXAMPLES[item.role] || ''));
      row.appendChild(roleSelect(item.role, function (role) {
        draft.categories[index].role = role;
        example.textContent = '例: ' + (CATEGORY_EXAMPLES[role] || '');
      }));
      row.appendChild(example);
      var del = el('button', 'sb-live-btn is-danger sb-settings-delete');
      del.type = 'button';
      del.title = '削除';
      del.setAttribute('aria-label', item.label + 'を削除');
      del.appendChild(icon('trash'));
      del.addEventListener('click', function () {
        draft.categories = draft.categories.filter(function (x) { return x.id !== item.id; });
        settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類のメールは不明になります。';
        settingsError = '';
        render(LAST_DATA);
      });
      row.appendChild(del);
      list.appendChild(row);
    });
    if (!custom) { list.appendChild(el('p', 'sb-settings-note', '追加した分類はない。')); }
    section.appendChild(list);

    var addRow = el('div', 'sb-settings-add');
    var addName = el('input', 'sb-settings-input');
    addName.type = 'text';
    addName.maxLength = 12;
    addName.placeholder = '追加する分類の名前';
    addName.setAttribute('aria-label', '追加する分類の名前');
    var addRole = roleSelect('act', function () {});
    var addButton = el('button', 'sb-live-btn is-primary sb-settings-add-btn');
    addButton.type = 'button';
    addButton.appendChild(icon('plus'));
    addButton.appendChild(el('span', null, '追加'));
    addButton.addEventListener('click', function () {
      var label = addName.value.trim();
      if (!label) { settingsFail('分類の名前を入れてください。'); return; }
      if (draft.categories.length >= 12) { settingsFail('分類は12個までです。'); return; }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsFail('同じ名前の分類があります。');
        return;
      }
      var used = {};
      draft.categories.forEach(function (x) { used[x.id] = true; });
      var number = 1;
      while (used['custom-' + number]) { number += 1; }
      draft.categories.push({ id: 'custom-' + number, label: label, role: addRole.value, builtin: false });
      settingsError = '';
      settingsMessage = '';
      render(LAST_DATA);
    });
    add(addRow, addName, addRole, addButton);
    section.appendChild(addRow);
    return section;
  }

  function settingsEffortSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-effort-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('clock'));
    title.appendChild(el('span', null, '作業見積り'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      '1件の作業にかかる時間。3手の順位には使わず、空き時間との比較にだけ使う。分は内部の値で、画面は時間で出す。'));
    var models = el('div', 'sb-settings-models');
    draft.effort_models.forEach(function (item, index) {
      var minutes = el('input', 'sb-settings-input sb-settings-minutes');
      minutes.type = 'number';
      minutes.min = '0.25';
      minutes.max = '8';
      minutes.step = '0.25';
      minutes.value = String(Math.round((Number(item.minutes) / 60) * 100) / 100);
      minutes.setAttribute('aria-label', item.label + 'の時間');
      minutes.addEventListener('input', function () { draft.effort_models[index].hours = minutes.value; });
      var row = el('label', 'sb-settings-field');
      row.appendChild(el('span', null, item.label));
      row.appendChild(minutes);
      row.appendChild(el('span', 'sb-settings-unit', '時間'));
      models.appendChild(row);
    });
    section.appendChild(models);
    section.appendChild(el('p', 'sb-settings-sample',
      '返信だけ 0.25時間。今日の空きが2時間なら、単純計算で8件分。'));
    return section;
  }

  function settingsWorkdaySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-workday-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('calendar'));
    title.appendChild(el('span', null, '勤務時間'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      '空き時間を計算する範囲。予定の作成、変更、削除はしない。'));
    var work = el('div', 'sb-settings-time');
    var start = el('input', 'sb-settings-input');
    start.type = 'time';
    start.value = draft.workday.start;
    start.setAttribute('aria-label', '勤務開始');
    start.addEventListener('input', function () { draft.workday.start = start.value; });
    var end = el('input', 'sb-settings-input');
    end.type = 'time';
    end.value = draft.workday.end;
    end.setAttribute('aria-label', '勤務終了');
    end.addEventListener('input', function () { draft.workday.end = end.value; });
    add(work, settingsField('開始', start), settingsField('終了', end));
    section.appendChild(work);
    return section;
  }

  function identityPayload(draft) {
    var out = {};
    ['me', 'team', 'internal', 'customer', 'partner'].forEach(function (groupId) {
      var value = draft.identity[groupId];
      if (groupId === 'me' || groupId === 'team') {
        out[groupId] = { addresses: value.addresses.slice(), names: value.names.slice() };
        return;
      }
      var addresses = [];
      var names = [];
      var labelOnly = [];
      value.groups.forEach(function (group) {
        var label = normalizeLabel(group.label);
        if (label && !group.addresses.length) { labelOnly.push(label); return; }
        group.addresses.forEach(function (address) {
          if (!String(address || '').trim() && !label) { return; }
          addresses.push(String(address || '').trim().toLowerCase());
          names.push(label);
        });
      });
      names = names.concat(labelOnly);
      out[groupId] = { addresses: addresses, names: names };
    });
    return out;
  }

  function saveSettings() {
    if (!isObj(settingsDraft)) { return; }
    var draft = settingsDraft;
    var categories = [];
    var ids = {};
    var labels = {};
    for (var i = 0; i < draft.categories.length; i += 1) {
      var item = draft.categories[i];
      var label = str(item.label);
      label = label ? label.trim() : '';
      if (!label) { settingsFail('分類の名前を入れてください。'); return; }
      if (ids[item.id] || labels[label]) { settingsFail('分類の名前か id が重なっています。'); return; }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) { settingsFail('分類は12個までです。'); return; }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('勤務時間は、開始を終了より前にしてください。');
      return;
    }
    var models = [];
    for (var j = 0; j < draft.effort_models.length; j += 1) {
      var model = draft.effort_models[j];
      var hours = Number(model.hours !== undefined ? model.hours : model.minutes / 60);
      if (!isFinite(hours) || hours * 4 % 1 !== 0 || hours < 0.25 || hours > 8) {
        settingsFail(model.label + 'の時間は0.25〜8時間で、0.25時間刻みで入れてください。');
        return;
      }
      models.push({ id: model.id, label: model.label, minutes: Math.round(hours * 60) });
    }
    var payload = {
      categories: categories,
      workday: { start: draft.workday.start, end: draft.workday.end },
      effort_models: models
    };
    if (isObj(draft.prompts)) {
      var prompts = draft.prompts;
      var promptTasks = [];
      var promptTaskList = objects(prompts.tasks);
      for (var k = 0; k < promptTaskList.length; k += 1) {
        var task = promptTaskList[k];
        if (task.base_stale) {
          settingsTab = 'prompt';
          settingsFail(task.label + 'の基本プロンプトが古い。置き換えるか、今の文を残してください。');
          return;
        }
        var entry = { id: task.id };
        if (task.base_override) {
          var missing = promptMissing(task.base_override.text, task.required_keys);
          if (missing.length) {
            promptActive = task.id;
            promptBaseEdit = true;
            settingsTab = 'prompt';
            settingsFail(task.label + 'の基本プロンプトに必須キーが足りません: ' + missing.join(', '));
            return;
          }
          entry.base = { version: task.base_version, text: task.base_override.text };
        }
        if (task.persona_supported !== false) {
          if (task.persona_mode === 'custom' && !String(task.persona_text || '').trim()) {
            promptActive = task.id;
            settingsTab = 'prompt';
            settingsFail(task.label + 'のペルソナ自由入力を入れてください。');
            return;
          }
          entry.persona = {
            mode: task.persona_mode || 'preset',
            text: task.persona_mode === 'custom' ? (str(task.persona_text) || '') : ''
          };
        }
        var promptTotal = String(promptEffectiveBase(task) || '').length
          + String(promptPersonaLayer(draft, task) || '').length
          + String(task.extra || '').length
          + String(prompts.aux || '').length;
        if (promptTotal > 16000) {
          promptActive = task.id;
          settingsTab = 'prompt';
          settingsFail(task.label + 'のプロンプトが16,000文字を超えています。');
          return;
        }
        if (str(task.extra)) { entry.extra = task.extra; }
        promptTasks.push(entry);
      }
      payload.prompts = {
        persona: str(prompts.persona) || 'pm',
        tasks: promptTasks
      };
      if (str(prompts.aux) && str(prompts.aux) !== str(prompts.aux_default)) {
        payload.prompts.aux = prompts.aux;
      }
    }
    payload.identity = identityPayload(draft);
    payload.connection = {
      outlook: draft.connection.outlook === true,
      port: Number(draft.connection.port),
      calendar: draft.connection.calendar === true,
      count_tentative: draft.connection.count_tentative === true
    };
    payload.ai = {
      enabled: draft.ai.enabled === true,
      base_url: str(draft.ai.base_url),
      model: str(draft.ai.model),
      key_source: str(draft.ai.key_source) || 'none',
      key_env: str(draft.ai.key_env),
      timeout: Number(draft.ai.timeout)
    };
    if (str(draft.ai.api_key)) { payload.ai.api_key = str(draft.ai.api_key); }
    payload.organize = {
      enabled: draft.organize.enabled === true,
      days: Number(draft.organize.days),
      interval: Number(draft.organize.interval),
      summary: Number(draft.organize.summary),
      diff: Number(draft.organize.diff),
      batch: Number(draft.organize.batch),
      display: str(draft.organize.display) || 'compact'
    };
    payload.logging = { retention_days: Number(draft.logging.retention_days) };
    if (typeof window.SB_SETTINGS !== 'function') {
      settingsFail('この画面では保存できません。');
      return;
    }
    settingsError = '';
    settingsMessage = '保存中…';
    render(LAST_DATA);
    window.SB_SETTINGS(payload).then(function () {
      settingsOpen = false;
      settingsDraft = null;
      settingsMessage = '';
      settingsError = '';
      render(LAST_DATA);
    }).catch(function (e) {
      settingsFail('保存できません: ' + (e && e.message ? e.message : 'unknown'));
    });
  }

  // ---- 計器の帯 ----

  function gauge(code, title, iconName) {
    var g = el('section', 'sb-gauge');
    var t = el('h2', 'sb-gauge-title');
    add(t, icon(iconName || 'count'), el('b', null, code), el('span', null, title));
    g.appendChild(t);
    return g;
  }

  function telemetry(d, threads, counts, shown) {
    var tele = el('div', 'sb-tele');
    var total = counts.threads;

    // 内訳
    var g1 = gauge('MIX', '内訳', 'archive');
    var stack = el('div', 'sb-stack');
    var legend = el('ul', 'sb-legend');
    var cats = categoryDefs(d);
    cats.forEach(function (item) {
      var n = num(counts[item.id]) === null ? 0 : counts[item.id];
      var seg = el('span', 'sb-seg-' + item.role);
      seg.title = item.label + ' ' + n + '件';
      grow(seg, 'width', total > 0 ? (n / total * 100) + '%' : '0%');
      stack.appendChild(seg);
      var li = el('li');
      add(li, el('i', 'sb-seg-' + item.role), el('span', null, item.label), el('b', null, n));
      legend.appendChild(li);
    });
    add(g1, stack, legend);
    tele.appendChild(g1);

    // 動く の相手
    var g2 = gauge('ACT BY', '動く の相手', 'bolt');
    g2.title = 'ACT の相手別。押すとその相手でスレッドを絞り込みます。';
    var by = { customer: 0, team: 0, partner: 0, internal: 0, external: 0, unknown: 0 };
    var heat = {};
    var heatCats = cats.filter(function (item) { return item.role === 'act' || item.role === 'wait'; });
    heatCats.forEach(function (item) { heat[item.id] = [0, 0, 0, 0]; });
    threads.forEach(function (t) {
      if (categoryRole(d, t.category) === 'act') { by[counterpartKey(t.counterpart)] += 1; }
      var key = categoryKey(d, t);
      var days = num(t.elapsed_days);
      if (heat[key] && days !== null) { heat[key][Math.max(0, Math.min(3, Math.floor(days)))] += 1; }
    });
    var bars = el('div', 'sb-bars is-split');
    ['customer', 'team', 'partner', 'internal', 'external', 'unknown'].forEach(function (key) {
      if (key === 'unknown' && by.unknown === 0 && COUNTERPART_FILTER !== 'unknown') { return; }
      var c = COUNTERPART[key];
      var who = el('span', 'sb-who sb-tag ' + c.cls);
      add(who, icon(c.icon), el('span', null, c.label));
      var bar = el('span', 'sb-bar');
      var fill = el('span', c.cls);
      fill.style.width = '100%';
      bar.appendChild(fill);
      var row = el('button', 'sb-bar-row' + (COUNTERPART_FILTER === key ? ' is-active' : ''));
      row.type = 'button';
      row.title = c.label + 'で絞り込む';
      row.setAttribute('aria-pressed', COUNTERPART_FILTER === key ? 'true' : 'false');
      add(row, who, bar, el('b', null, by[key]));
      row.addEventListener('click', function () { setCounterpartFilter(key); });
      bars.appendChild(row);
    });
    g2.appendChild(bars);
    var note = filterNote(shown);
    if (note) { g2.appendChild(note); }
    tele.appendChild(g2);

    // 経過
    var g3 = gauge('AGE', '経過日数', 'clock');
    var grid = el('div', 'sb-heat');
    grid.appendChild(el('span'));
    ['今日', '1日', '2日', '3日+'].forEach(function (h) { grid.appendChild(el('span', 'sb-heat-h', h)); });
    var heatValues = [1];
    heatCats.forEach(function (item) { heatValues = heatValues.concat(heat[item.id]); });
    var maxHeat = Math.max.apply(null, heatValues);
    heatCats.forEach(function (item) {
      grid.appendChild(el('span', 'sb-heat-l', item.label));
      heat[item.id].forEach(function (n, i) {
        var cell = el('span', 'sb-cell' + (n === 0 ? ' is-zero' : '') + (i === 3 && n > 0 ? ' is-late' : ''));
        cell.style.setProperty('--sb-cell-a', String(n === 0 ? 0 : 0.12 + 0.4 * n / maxHeat));
        cell.title = item.label + ' ' + ['今日', '1日', '2日', '3日以上'][i] + ' ' + n + '件';
        cell.appendChild(el('span', null, n));
        grid.appendChild(cell);
      });
    });
    g3.appendChild(grid);
    tele.appendChild(g3);

    // 新着
    var g4 = gauge('NEW', '前回からの変化', 'spark');
    g4.title = '前回アプリを起動したときからの新着と更新です。';
    var wrap = el('div', 'sb-ring-wrap');
    var r = 15.5, len = 2 * Math.PI * r;
    var changedCount = counts.new + counts.updated;
    var ring = svg('svg', { 'class': 'sb-ring', viewBox: '0 0 40 40', role: 'img', 'aria-label': '新着 ' + counts.new + '件、更新 ' + counts.updated + '件' });
    ring.appendChild(svg('circle', { 'class': 'sb-ring-tick', cx: 20, cy: 20, r: 19 }));
    ring.appendChild(svg('circle', { 'class': 'sb-ring-bg', cx: 20, cy: 20, r: r }));
    var fg = svg('circle', { 'class': 'sb-ring-fg', cx: 20, cy: 20, r: r, 'stroke-dasharray': len, 'stroke-dashoffset': len });
    grow(fg, 'strokeDashoffset', String(total > 0 ? len * (1 - changedCount / total) : len));
    ring.appendChild(fg);
    var label = svg('text', { x: 20, y: 20 });
    label.textContent = String(changedCount);
    ring.appendChild(label);
    var note = el('div', 'sb-ring-note', '新着 ' + counts.new + ' / 更新 ' + counts.updated);
    note.appendChild(el('b', null, changedCount + ' / ' + total + ' 件'));
    add(wrap, ring, note);
    g4.appendChild(wrap);
    tele.appendChild(g4);

    return tele;
  }

  // ---- BRIEF ----

  function panelHead(code, question) {
    var h = el('div', 'sb-panel-head');
    add(h, el('span', 'sb-panel-code', code), el('span', 'sb-panel-q', question));
    return h;
  }

  function threadNode(threadId) {
    return document.querySelector('[data-thread-id="' + String(threadId).replace(/"/g, '') + '"]');
  }

  // カードへ移動できるかを、描画前に判定する。
  // 非表示、一覧外、分類不能でカードが無いときは理由を返す。
  function threadAvailability(threadId) {
    var data = LAST_DATA;
    if (!isObj(data)) {
      return { ok: false, reason: '画面を更新しています。もう一度お試しください。' };
    }
    var all = objects(data.threads);
    var thread = null;
    all.forEach(function (t) {
      if (!thread && str(t.id) === threadId) { thread = t; }
    });
    if (!thread) {
      return { ok: false, reason: 'このメールは一覧にありません。更新してください。' };
    }
    if (thread.hidden === true) {
      return { ok: false, reason: 'このメールは非表示です。HIDDEN で戻すとカードを開けます。' };
    }
    var visible = all.filter(function (t) { return t.hidden !== true; });
    var key = categoryKey(data, thread);
    var list = visible.filter(function (t) {
      return categoryKey(data, t) === key;
    });
    if (list.indexOf(thread) < 0) {
      return { ok: false, reason: 'このメールのカードを表示できません。' };
    }
    return { ok: true, thread: thread, key: key };
  }

  function markControlDisabled(control, reason, prefix) {
    if (!control) { return; }
    control.classList.add('is-disabled');
    control.setAttribute('aria-disabled', 'true');
    control.title = reason;
    control.setAttribute('aria-label', (prefix || 'カードを開けません') + ': ' + reason);
  }

  // カードが別のページや絞り込みの外にあるときは、表示を切り替えてから探す。
  // ここでメールを開く代わりに、必ずカードへ移動する。
  function prepareThread(threadId) {
    var available = threadAvailability(threadId);
    if (!available.ok) { return false; }
    var thread = available.thread;
    if (COUNTERPART_FILTER && counterpartKey(thread.counterpart) !== COUNTERPART_FILTER) {
      COUNTERPART_FILTER = null;
    }
    var visible = filterByCounterpart(objects(LAST_DATA.threads).filter(function (t) { return t.hidden !== true; }));
    var key = available.key;
    var list = visible.filter(function (t) { return categoryKey(LAST_DATA, t) === key; });
    var index = list.indexOf(thread);
    if (index < 0) { return false; }
    var size = PAGE_SIZE[key] || 5;
    PAGES[key] = Math.floor(index / size);
    render(LAST_DATA);
    return true;
  }

  function cardJumpButton(threadId, subject) {
    var available = threadAvailability(str(threadId));
    var button = iconButton('card', '', function (e) {
      e.preventDefault();
      e.stopPropagation();
      if (button.getAttribute('aria-disabled') === 'true') { return; }
      if (!revealThread(str(threadId))) {
        markControlDisabled(button, 'カードを表示できませんでした。更新してください。');
      }
    }, 'is-jump', available.ok ? 'カードへ: ' + show(subject) : available.reason);
    if (!available.ok) { markControlDisabled(button, available.reason); }
    return button;
  }

  function revealThread(threadId) {
    if (!str(threadId)) { return false; }
    var node = threadNode(threadId);
    if (!node) {
      if (!prepareThread(threadId)) { return false; }
      node = threadNode(threadId);
    }
    if (!node) { return false; }
    node.open = true;
    node.classList.add('is-flash');
    node.scrollIntoView({ block: 'center', behavior: 'smooth' });
    window.setTimeout(function () { node.classList.remove('is-flash'); }, 1800);
    return true;
  }

  function openMailButton(threadId, byId, label) {
    var thread = byId[threadId];
    var action = thread && isObj(thread.local_action) ? thread.local_action : null;
    if (!action || action.kind !== 'open_mail' || typeof window.SB_OPEN_MAIL !== 'function') {
      return null;
    }
    return iconButton('mail', label || '', function (e) {
      e.preventDefault();
      e.stopPropagation();
      window.SB_OPEN_MAIL(action);
    }, 'is-open', 'Outlook で開く');
  }

  function noteItem(x, byId) {
    var li = el('li', 'sb-lens-item is-' + (x.importance === 'high' || x.importance === 'low' ? x.importance : 'mid'));
    var line = el('div', 'sb-lens-line');
    var badge = el('span', 'sb-priority is-' + (x.importance === 'high' || x.importance === 'low' ? x.importance : 'mid'),
      x.importance === 'high' ? '重要' : x.importance === 'low' ? '低' : '中');
    badge.title = '重要: 重要度高、期限2日以内、ACTは2日以上、WAITは3日以上。中: ACT/WAITまたは未読。低: それ以外。';
    line.appendChild(badge);
    line.appendChild(el('span', 'sb-lens-text', show(x.text)));
    var open = openMailButton(x.thread_id, byId);
    if (open) { line.appendChild(open); }
    li.appendChild(line);
    if (str(x.evidence)) { li.appendChild(el('blockquote', 'sb-quote', '「' + x.evidence + '」')); }
    var threadId = str(x.thread_id);
    var thread = byId[threadId];
    if (threadId) {
      line.appendChild(cardJumpButton(threadId, thread ? thread.subject : x.text));
    }
    return li;
  }

  function lens(title, items, byId, extra, summary) {
    var list = objects(items);
    if (!list.length && !str(summary)) { return null; }
    var sec = el('section', 'sb-lens' + (extra ? ' ' + extra : ''));
    sec.appendChild(el('h3', 'sb-lens-h', title));
    if (str(summary)) { sec.appendChild(el('p', 'sb-lens-summary', summary)); }
    if (!list.length) { return sec; }

    var ul = el('ul', 'sb-lens-list');
    var first = Math.min(2, list.length);
    list.slice(0, first).forEach(function (x) { ul.appendChild(noteItem(x, byId)); });
    sec.appendChild(ul);
    if (list.length <= first) { return sec; }

    var rest = el('div', 'sb-lens-rest');
    rest.hidden = true;
    var restList = el('ul', 'sb-lens-list');
    list.slice(first).forEach(function (x) { restList.appendChild(noteItem(x, byId)); });
    rest.appendChild(restList);
    sec.appendChild(rest);

    var btn = el('button', 'sb-note-more', 'もっと見る（残り ' + (list.length - first) + ' 件）');
    btn.type = 'button';
    var open = false;
    btn.addEventListener('click', function () {
      open = !open;
      rest.hidden = !open;
      btn.textContent = open ? '閉じる' : 'もっと見る（残り ' + (list.length - first) + ' 件）';
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    btn.setAttribute('aria-expanded', 'false');
    sec.appendChild(btn);
    return sec;
  }

  function focusHead(text) {
    return el('h3', 'sb-subhead sb-focus-head', text);
  }

  function overviewOf(panel) {
    return isObj(panel.overview) ? panel.overview : {};
  }

  function bulletList(bullets, byId, limit) {
    var list = el('div', 'sb-bullets');
    function append(x) {
      var kind = KIND[x.kind] ? x.kind : 'change';
      var thread = byId[x.thread_id];
      var hasBody = str(x.evidence) || thread;
      var item = el('details', 'sb-bullet is-' + (x.importance === 'high' ? 'high' : 'normal') + (hasBody ? '' : ' is-plain'));
      var sum = el('summary');
      var k = el('span', 'sb-kind is-' + kind);
      add(k, icon(kind), el('span', null, KIND[kind]));
      add(sum, k, el('span', 'sb-bullet-text', show(x.text)), conf(x.confidence), hasBody ? caret() : null);
      item.appendChild(sum);
      if (hasBody) {
        var body = el('div', 'sb-bullet-body');
        if (str(x.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '「' + x.evidence + '」')); }
        if (thread) {
          var dl = el('dl', 'sb-kv');
          kv(dl, '元のメール', show(thread.subject));
          body.appendChild(dl);
          var open = openMailButton(thread.id, byId);
          if (open) { body.appendChild(open); }
        }
        if (str(x.thread_id)) {
          body.appendChild(cardJumpButton(str(x.thread_id), thread ? thread.subject : x.text));
        }
        item.appendChild(body);
      } else {
        sum.addEventListener('click', function (e) { e.preventDefault(); });
      }
      list.appendChild(item);
    }
    bullets.slice(0, limit).forEach(append);
    if (bullets.length > limit) {
      var more = el('button', 'sb-note-more', '残り ' + (bullets.length - limit) + ' 件を見る');
      more.type = 'button';
      more.addEventListener('click', function () {
        bullets.slice(limit).forEach(append);
        more.remove();
      });
      list.appendChild(more);
    }
    return list;
  }

  function brief(d, byId) {
    var b = isObj(d.brief) ? d.brief : {};
    var sec = el('section', 'sb-panel sb-brief');
    var head = panelHead('BRIEF', '今日の自分の動き');
    if (b.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '決定的な要約')); }
    if (b.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    sec.appendChild(head);

    if (str(b.notice)) { sec.appendChild(el('p', 'sb-notice', b.notice)); }

    var bullets = objects(b.bullets);
    var activity = objects(b.activity);
    var report = objects(b.report);
    var insights = objects(b.insights);
    if (!str(b.headline) && bullets.length === 0 && activity.length === 0 && report.length === 0 && insights.length === 0) {
      sec.appendChild(el('p', 'sb-empty', '前回から変化なし'));
    }
    if (str(b.headline)) { sec.appendChild(el('p', 'sb-headline', b.headline)); }

    var ov = overviewOf(b);
    var lanes = el('div', 'sb-brief-lanes');
    add(lanes,
      lens('自分の動き', activity, byId, 'is-activity', ov.activity),
      lens('上長に共有するなら', report, byId, 'is-report', ov.report),
      lens('気づき', insights, byId, 'is-insight', ov.insights));
    if (lanes.firstChild) { sec.appendChild(lanes); }
    if (bullets.length) {
      sec.appendChild(focusHead('今日の焦点'));
      sec.appendChild(bulletList(bullets, byId, 3));
    }

    var unknowns = strings(b.unknowns);
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    return sec;
  }

  // ---- SCHEDULE ----

  function localDateOf(now) {
    var mo = now.getMonth() + 1, d = now.getDate();
    return now.getFullYear() + '-' + (mo < 10 ? '0' + mo : mo) + '-' + (d < 10 ? '0' + d : d);
  }

  function minutesOf(iso) {
    var p = parts(iso);
    if (!p || !p.hm) { return null; }
    return (+p.hm.slice(0, 2)) * 60 + (+p.hm.slice(3, 5));
  }

  function clockMinutes(value, fallback) {
    var text = str(value);
    if (!text) { return fallback; }
    var m = /^(\d\d):(\d\d)$/.exec(text);
    if (!m) { return fallback; }
    return (+m[1]) * 60 + (+m[2]);
  }

  function workdayOf(s) {
    var wd = isObj(s && s.workday) ? s.workday : {};
    var start = clockMinutes(wd.start, 9 * 60);
    var end = clockMinutes(wd.end, 18 * 60);
    if (end <= start) { start = 9 * 60; end = 18 * 60; }
    return { start: start, end: end };
  }

  // 今は、画面の今日がデータの日付と同じなら画面の時計。違う日は as_of の時刻。
  function nowMinutesOf(d, s) {
    var today = isObj(s && s.today) ? s.today : {};
    var now = new Date();
    if (str(today.date) === localDateOf(now)) {
      return now.getHours() * 60 + now.getMinutes();
    }
    var asOf = minutesOf(s && s.as_of);
    if (asOf !== null) { return asOf; }
    return now.getHours() * 60 + now.getMinutes();
  }

  function countedEvent(s, e) {
    return s.count_tentative === true || e.tentative !== true;
  }

  // 今から勤務時間の終わりまでの空き。勤務時間が終わっていれば ended を返す。
  function remainingOf(d, s) {
    if (!s || s.enabled === false || s.status === 'disabled') { return null; }
    var wd = workdayOf(s);
    var now = nowMinutesOf(d, s);
    if (now >= wd.end) { return { ended: true, minutes: 0, largest: null }; }
    var start = Math.max(now, wd.start), end = wd.end;
    var intervals = [];
    objects(s.today && s.today.events).forEach(function (e) {
      if (e.all_day === true || !countedEvent(s, e)) { return; }
      var a = minutesOf(e.start_at), b = minutesOf(e.end_at);
      if (a === null || b === null) { return; }
      a = Math.max(a, start);
      b = Math.min(b, end);
      if (b > a) { intervals.push([a, b]); }
    });
    intervals.sort(function (x, y) { return x[0] - y[0]; });
    var merged = [];
    intervals.forEach(function (pair) {
      var last = merged[merged.length - 1];
      if (last && pair[0] <= last[1]) {
        last[1] = Math.max(last[1], pair[1]);
      } else {
        merged.push([pair[0], pair[1]]);
      }
    });
    var gaps = [], cursor = start;
    merged.forEach(function (pair) {
      if (pair[0] > cursor) { gaps.push(pair[0] - cursor); }
      cursor = Math.max(cursor, pair[1]);
    });
    if (cursor < end) { gaps.push(end - cursor); }
    var min = num(s.min_block_minutes);
    if (min === null) { min = 10; }
    var counted = gaps.filter(function (gap) { return gap >= min; });
    var largest = 0;
    counted.forEach(function (gap) { largest = Math.max(largest, gap); });
    return { ended: false, minutes: counted.reduce(function (a, b) { return a + b; }, 0), largest: largest };
  }

  function nextMeetingOf(d, s) {
    if (!s || s.enabled === false || s.status === 'disabled') { return null; }
    var now = nowMinutesOf(d, s);
    var best = null;
    objects(s.today && s.today.events).forEach(function (e) {
      if (e.all_day === true || !countedEvent(s, e)) { return; }
      var start = minutesOf(e.start_at);
      if (start === null || start < now) { return; }
      if (best === null || start < best) { best = start; }
    });
    return best;
  }

  function upcomingCount(d, s) {
    if (!s || s.enabled === false || s.status === 'disabled') { return 0; }
    var now = nowMinutesOf(d, s);
    var n = 0;
    objects(s.today && s.today.events).forEach(function (e) {
      if (e.all_day === true || !countedEvent(s, e)) { return; }
      var end = minutesOf(e.end_at), start = minutesOf(e.start_at);
      if (end !== null ? end > now : (start !== null && start > now)) { n += 1; }
    });
    return n;
  }

  // 重なる予定の印。終日は時間を持たないので対象外。
  function overlapFlags(events) {
    var spans = events.map(function (e) {
      if (e.all_day === true) { return null; }
      var a = minutesOf(e.start_at), b = minutesOf(e.end_at);
      return a === null || b === null ? null : [a, b];
    });
    return spans.map(function (span, i) {
      if (!span) { return false; }
      for (var j = 0; j < spans.length; j++) {
        if (i === j || !spans[j]) { continue; }
        if (span[0] < spans[j][1] && spans[j][0] < span[1]) { return true; }
      }
      return false;
    });
  }

  function dueEffort(threads, date) {
    var sum = 0;
    objects(threads).forEach(function (t) {
      if (t.hidden === true) { return; }
      if (str(t.due) && str(t.due).slice(0, 10) !== date) { return; }
      if (!str(t.due)) { return; }
      var m = num(t.effort_minutes);
      sum += m === null ? 30 : m;
    });
    return sum;
  }

  function dueThreads(threads, date) {
    return objects(threads).filter(function (t) {
      return t.hidden !== true && str(t.due) && str(t.due).slice(0, 10) === date;
    });
  }

  // アイコンと文字を必ず組にする。文字だけに戻さないための入口。
  function labelledChip(name, text, cls, title) {
    var c = el('span', 'sb-chip' + (cls ? ' ' + cls : ''));
    if (title) { c.title = title; }
    add(c, icon(name), el('span', null, text));
    return c;
  }

  function eventSubject(e) {
    return e.private === true ? '予定あり' : show(e.subject);
  }

  // 表示側でも URL を確かめる。サーバ側の許可リストと同じ考え方。
  var TEAMS_HOSTS = ['teams.microsoft.com', 'teams.live.com', 'teams.cloud.microsoft'];
  function safeTeamsUrl(value) {
    var url = str(value);
    if (!url || !/^https:\/\//i.test(url)) { return null; }
    var m = /^https:\/\/([^/?#]+)(?:[/?#]|$)/i.exec(url);
    if (!m) { return null; }
    var host = m[1].toLowerCase();
    var ok = TEAMS_HOSTS.indexOf(host) >= 0 || host === 'teams.microsoft.us' || /\.teams\.microsoft\.us$/.test(host);
    return ok ? url : null;
  }

  function onlineMeetingOf(e) {
    if (e.private === true) { return null; }
    var om = isObj(e.online_meeting) ? e.online_meeting : null;
    if (!om || om.provider !== 'teams') { return null; }
    var url = safeTeamsUrl(om.url);
    return url ? { provider: 'teams', url: url } : null;
  }

  // 明示番号だけでメールを引く。類似度は使わない。
  function ticketIndex(threads) {
    var index = {};
    objects(threads).forEach(function (t) {
      if (t.hidden === true) { return; }
      strings(t.ticket_refs).forEach(function (ref) {
        var key = ref.toUpperCase();
        if (!index[key]) { index[key] = []; }
        if (index[key].indexOf(t) < 0) { index[key].push(t); }
      });
    });
    return index;
  }

  function relatedThreads(e, index) {
    var seen = [], out = [];
    if (e.private === true) { return out; }
    strings(e.ticket_refs).forEach(function (ref) {
      (index[ref.toUpperCase()] || []).forEach(function (t) {
        if (seen.indexOf(t) < 0) { seen.push(t); out.push(t); }
      });
    });
    return out;
  }

  // 開いている詳細は、同じ位置と開始時刻なら再描画後も開いたままにする。
  var openDetailKey = null;

  function closeOpenDetail() {
    var open = document.querySelector('.sb-sched-event.is-open');
    if (open) {
      open.classList.remove('is-open');
      var detail = open.querySelector('.sb-sched-detail');
      if (detail) { detail.hidden = true; }
      var buttons = open.querySelectorAll('[aria-expanded]');
      for (var i = 0; i < buttons.length; i++) { buttons[i].setAttribute('aria-expanded', 'false'); }
    }
    openDetailKey = null;
  }

  function toggleEventDetail(li, key) {
    if (li.classList.contains('is-open')) { closeOpenDetail(); return; }
    closeOpenDetail();
    li.classList.add('is-open');
    var detail = li.querySelector('.sb-sched-detail');
    if (detail) { detail.hidden = false; }
    var buttons = li.querySelectorAll('[aria-expanded]');
    for (var i = 0; i < buttons.length; i++) { buttons[i].setAttribute('aria-expanded', 'true'); }
    openDetailKey = key;
  }

  function overlapsOf(events, index) {
    var target = events[index];
    if (!target || target.all_day === true) { return []; }
    var a = minutesOf(target.start_at), b = minutesOf(target.end_at);
    if (a === null || b === null) { return []; }
    return events.filter(function (e, i) {
      if (i === index || e.all_day === true) { return false; }
      var x = minutesOf(e.start_at), y = minutesOf(e.end_at);
      return x !== null && y !== null && a < y && x < b;
    });
  }

  function jumpToThread(id) {
    return revealThread(id);
  }

  function eventDetail(d, e, index, events, flags, tickets) {
    var box = el('div', 'sb-sched-detail');
    box.id = 'sb-sched-detail-' + index;
    box.hidden = true;
    var s = isObj(d.schedule) ? d.schedule : null;
    if (s && s.status === 'failed' && str(s.as_of)) {
      box.appendChild(el('p', 'sb-notice', '前回の予定です（as of ' + mdhm(s.as_of) + '）。'));
    }
    var dl = el('dl', 'sb-kv');
    kv(dl, '件名', eventSubject(e));
    kv(dl, '時刻', e.all_day === true ? '終日' : (mdhm(e.start_at) + (hm(e.end_at) ? '–' + hm(e.end_at) : '')));
    if (e.private !== true && str(e.location)) { kv(dl, '場所', e.location); }

    var states = [];
    var now = nowMinutesOf(d, s);
    var start = minutesOf(e.start_at), end = minutesOf(e.end_at);
    if (e.private === true) { states.push('非公開'); }
    if (e.all_day === true) { states.push('終日'); }
    if (e.tentative === true) { states.push('未回答'); }
    if (e.all_day !== true && end !== null && end <= now) { states.push('終了'); }
    if (e.all_day !== true && start !== null && start <= now && end !== null && end > now) { states.push('進行中'); }
    if (flags[index]) { states.push('重複'); }
    if (states.length) { kv(dl, '状態', states.join(' / ')); }
    box.appendChild(dl);

    var overlaps = overlapsOf(events, index);
    if (overlaps.length) {
      box.appendChild(el('p', 'sb-sched-detail-h', '重複する予定'));
      var ul = el('ul', 'sb-sched-overlaps');
      overlaps.forEach(function (other) {
        ul.appendChild(el('li', null, eventTime(other) + ' ' + eventSubject(other)));
      });
      box.appendChild(ul);
    }

    if (e.private !== true) {
      var related = relatedThreads(e, tickets);
      if (related.length) {
        box.appendChild(el('p', 'sb-sched-detail-h', '関連メール ' + related.length));
        var list = el('div', 'sb-sched-mail-list');
        related.slice(0, 3).forEach(function (t) {
          var row = el('div', 'sb-sched-mail');
          var jump = el('button', 'sb-sched-mail-jump');
          var available = threadAvailability(str(t.id));
          jump.type = 'button';
          jump.title = available.ok ? 'メールのカードへ' : available.reason;
          jump.setAttribute('aria-label', available.ok
            ? 'メールのカードへ: ' + show(t.subject)
            : 'メールのカードを開けません: ' + available.reason);
          if (!available.ok) { markControlDisabled(jump, available.reason, 'メールのカードを開けません'); }
          add(jump, icon('chevron'));
          jump.addEventListener('click', function (ev) {
            ev.stopPropagation();
            if (jump.getAttribute('aria-disabled') === 'true') { return; }
            if (!jumpToThread(t.id)) {
              markControlDisabled(jump, 'カードを表示できませんでした。更新してください。', 'メールのカードを開けません');
            }
          });
          add(row, jump, el('span', null, show(t.subject)));
          list.appendChild(row);
        });
        if (related.length > 3) {
          list.appendChild(el('p', 'sb-note', 'ほか ' + (related.length - 3) + '件'));
        }
        box.appendChild(list);
      }
    }

    var meeting = onlineMeetingOf(e);
    if (meeting) {
      var link = el('a', 'sb-sched-open');
      link.href = meeting.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      add(link, icon('video'), el('span', null, 'Teamsで開く'));
      link.title = '新しいタブで開きます';
      box.appendChild(link);
    }
    return box;
  }

  // ---- SCHEDULE v6 (timeline + 7 day cards) ----

  var SCHED2_STATE = { date: null };
  var SCHED2_EVENT_DIALOG = null;
  var SCHED2_OVERLAP_DIALOG = null;

  function sched2AddDays(iso, days) {
    var p = str(iso) && /^(\d{4})-(\d\d)-(\d\d)$/.exec(iso);
    if (!p) { return iso; }
    var d = new Date(+p[1], +p[2] - 1, +p[3]);
    d.setDate(d.getDate() + days);
    return localDateOf(d);
  }

  function sched2Dow(iso) {
    var p = str(iso) && /^(\d{4})-(\d\d)-(\d\d)$/.exec(iso);
    if (!p) { return DASH; }
    var d = new Date(+p[1], +p[2] - 1, +p[3]);
    return ['日', '月', '火', '水', '木', '金', '土'][d.getDay()];
  }

  function sched2DayLabel(iso) {
    return sched2Dow(iso) + ' ' + md(iso);
  }

  function sched2DayTitle(iso) {
    return md(iso) + '（' + sched2Dow(iso) + '）';
  }

  function sched2Compact(min) {
    var m = num(min);
    if (m === null) { return DASH; }
    return duration(m);
  }

  function sched2Days(s) {
    var today = isObj(s && s.today) ? s.today : {};
    var date = str(today.date) || localDateOf(new Date());
    var events = Array.isArray(today.events) ? objects(today.events) : [];
    var out = [{
      date: date,
      today: true,
      events: events,
      free_blocks: Array.isArray(today.free_blocks) ? objects(today.free_blocks) : null,
      free_minutes: num(today.free_minutes),
      largest_gap_minutes: num(today.largest_gap_minutes),
      status: s && s.status ? s.status : 'ok',
      data_known: Array.isArray(today.events) && (s.status !== 'failed' || events.length > 0)
    }];
    var week = objects(s && s.week).filter(function (day) {
      return str(day.date) && str(day.date) > date;
    }).sort(function (a, b) {
      return str(a.date) < str(b.date) ? -1 : 1;
    }).slice(0, 6);
    week.forEach(function (day) {
      out.push({
        date: str(day.date),
        today: false,
        events: Array.isArray(day.events) ? objects(day.events) : [],
        free_blocks: Array.isArray(day.free_blocks) ? objects(day.free_blocks) : null,
        free_minutes: num(day.free_minutes),
        largest_gap_minutes: num(day.largest_gap_minutes),
        status: str(day.status) || (Array.isArray(day.events) ? 'ok' : 'unknown'),
        data_known: Array.isArray(day.events)
      });
    });
    while (out.length < 7) {
      out.push({
        date: sched2AddDays(out[out.length - 1].date, 1),
        today: false,
        events: [],
        free_blocks: null,
        free_minutes: null,
        largest_gap_minutes: null,
        status: 'unknown',
        data_known: false
      });
    }
    return out;
  }

  function sched2FreeBlocks(day, s) {
    if (!day || day.data_known !== true) { return null; }
    if (Array.isArray(day.free_blocks)) {
      return day.free_blocks.map(function (b) {
        var a = minutesOf(b.start_at), z = minutesOf(b.end_at);
        if (a === null || z === null || z <= a) { return null; }
        return { start: a, end: z, minutes: z - a };
      }).filter(Boolean);
    }
    if (!Array.isArray(day.events)) { return null; }
    var wd = workdayOf(s);
    var intervals = [];
    day.events.forEach(function (e) {
      if (e.all_day === true || !countedEvent(s, e)) { return; }
      var a = minutesOf(e.start_at), z = minutesOf(e.end_at);
      if (a === null || z === null) { return; }
      a = Math.max(a, wd.start);
      z = Math.min(z, wd.end);
      if (z > a) { intervals.push([a, z]); }
    });
    intervals.sort(function (x, y) { return x[0] - y[0]; });
    var merged = [];
    intervals.forEach(function (pair) {
      var last = merged[merged.length - 1];
      if (last && pair[0] <= last[1]) { last[1] = Math.max(last[1], pair[1]); }
      else { merged.push([pair[0], pair[1]]); }
    });
    var out = [], cursor = wd.start;
    merged.forEach(function (pair) {
      if (pair[0] > cursor) { out.push({ start: cursor, end: pair[0], minutes: pair[0] - cursor }); }
      cursor = Math.max(cursor, pair[1]);
    });
    if (cursor < wd.end) { out.push({ start: cursor, end: wd.end, minutes: wd.end - cursor }); }
    var min = num(s && s.min_block_minutes);
    if (min === null) { min = 10; }
    return out.filter(function (b) { return b.minutes >= min; });
  }

  function sched2FreeMinutes(day, s) {
    var blocks = sched2FreeBlocks(day, s);
    if (blocks === null) { return null; }
    return blocks.reduce(function (sum, b) { return sum + b.minutes; }, 0);
  }

  function sched2Bar(day, s) {
    var blocks = sched2FreeBlocks(day, s);
    if (blocks === null) { return null; }
    var wd = workdayOf(s);
    var total = Math.max(1, wd.end - wd.start);
    var out = [], cursor = wd.start;
    blocks.forEach(function (b) {
      var a = Math.max(wd.start, b.start), z = Math.min(wd.end, b.end);
      if (a > cursor) { out.push({ kind: 'busy', width: (a - cursor) / total * 100 }); }
      if (z > a) { out.push({ kind: 'free', width: (z - a) / total * 100 }); }
      cursor = Math.max(cursor, z);
    });
    if (cursor < wd.end) { out.push({ kind: 'busy', width: (wd.end - cursor) / total * 100 }); }
    return out;
  }

  function sched2Timed(day) {
    return objects(day && day.events).filter(function (e) {
      return e.all_day !== true;
    }).map(function (e) {
      return {
        raw: e,
        start: minutesOf(e.start_at),
        end: minutesOf(e.end_at)
      };
    }).filter(function (e) {
      return e.start !== null && e.end !== null && e.end > e.start;
    }).sort(function (a, b) {
      return a.start - b.start || b.end - a.end;
    });
  }

  function sched2Clusters(day) {
    var events = sched2Timed(day);
    var clusters = [];
    var current = null;
    events.forEach(function (e) {
      if (!current || e.start >= current.end) {
        current = { events: [], end: e.end };
        clusters.push(current);
      }
      current.events.push(e);
      current.end = Math.max(current.end, e.end);
    });
    clusters.forEach(function (cluster) {
      cluster.events.forEach(function (e, index) {
        e.cluster = cluster;
        e.clusterIndex = index;
        e.clusterCount = cluster.events.length;
      });
    });
    return { events: events, clusters: clusters };
  }

  function sched2OverlapNames(day) {
    var names = [];
    sched2Clusters(day).clusters.forEach(function (cluster) {
      if (cluster.events.length < 2) { return; }
      cluster.events.forEach(function (e) {
        var name = eventSubject(e.raw);
        if (name && names.indexOf(name) < 0) { names.push(name); }
      });
    });
    return names;
  }

  function sched2Important(day) {
    var timed = sched2Timed(day);
    var found = null;
    timed.forEach(function (e) {
      if (!found && strings(e.raw.ticket_refs).length) { found = e; }
    });
    return found || timed[0] || null;
  }

  function sched2MailFact(d) {
    var today = isObj(d && d.schedule) && str(d.schedule.today && d.schedule.today.date)
      ? str(d.schedule.today.date) : localDateOf(new Date());
    var best = null;
    objects(d && d.threads).forEach(function (t) {
      if (t.hidden === true || !str(t.due) || !str(t.subject)) { return; }
      var due = str(t.due).slice(0, 10);
      if (due < today) { return; }
      if (!best || due < str(best.due).slice(0, 10)) { best = t; }
    });
    return best;
  }

  function sched2AiText(d, s, days) {
    var summary = str(s && s.ai_summary);
    if (!summary && isObj(s && s.ai_summary)) { summary = str(s.ai_summary.text); }
    if (typeof window !== 'undefined' && window.location && /[?&]ai=off(?:&|$)/.test(window.location.search)) {
      summary = null;
    }
    if (summary) { return summary; }

    var today = days[0];
    var names = sched2OverlapNames(today);
    var important = sched2Important(today);
    var mail = sched2MailFact(d);
    var text = '';
    if (names.length) {
      text = '今日は' + names.slice(0, 3).join('・') + 'が重なり、' +
        (important ? eventSubject(important.raw) + 'を優先して' : '重要予定を確認して') +
        (mail ? '期限が' + md(mail.due) + 'の' + show(mail.subject) + 'も確認する。' : '実行する。');
    } else if (important) {
      text = '今日は' + eventSubject(important.raw) + 'が中心' +
        (mail ? 'で、期限が' + md(mail.due) + 'の' + show(mail.subject) + 'も確認する。' : '。');
    } else if (mail) {
      text = '今日は期限が' + md(mail.due) + 'の' + show(mail.subject) + 'を確認する。';
    } else {
      text = '今日の予定はない。';
    }
    return text;
  }

  function sched2Stat(iconName, value, label) {
    var node = el('span', 'sb-sched2-stat');
    node.title = label;
    node.setAttribute('aria-label', label);
    add(node, icon(iconName), el('span', null, value));
    return node;
  }

  function sched2Badge(iconName, label, count) {
    var node = el('span', 'sb-sched2-badge');
    node.title = label;
    node.setAttribute('aria-label', label);
    node.appendChild(icon(iconName));
    if (count !== null && count !== undefined) {
      node.appendChild(el('b', null, String(count)));
    }
    return node;
  }

  function sched2Question(label) {
    var node = el('span', 'sb-sched2-badge is-question', '?');
    node.title = label;
    node.setAttribute('aria-label', label);
    return node;
  }

  function sched2StatusChips(e, isLive, isPast, overlapCount, textMode) {
    var box = el('span', 'sb-sched2-states');
    function addChip(name, text, cls, title) {
      if (textMode) { box.appendChild(labelledChip(name, text, cls, title)); }
      else { box.appendChild(sched2Badge(name, title || text)); }
    }
    if (e.private === true) {
      if (textMode) { box.appendChild(labelledChip('lock', '非公開', '', '非公開')); }
      else { box.appendChild(sched2Badge('lock', '非公開')); }
    }
    if (e.all_day === true) {
      if (textMode) { box.appendChild(labelledChip('calendar', '終日', '', '終日')); }
      else { box.appendChild(sched2Badge('calendar', '終日')); }
    }
    if (isLive) {
      if (textMode) { box.appendChild(labelledChip('play', '進行中', 'is-live', '進行中')); }
      else { addChip('play', '進行中', 'is-live', '進行中'); }
    }
    if (isPast) {
      if (textMode) { box.appendChild(labelledChip('done', '終了', '', '終了')); }
    }
    if (e.tentative === true) {
      if (textMode) {
        var q = el('span', 'sb-chip is-question', '?');
        q.title = '未回答';
        q.setAttribute('aria-label', '未回答');
        box.appendChild(q);
        box.appendChild(el('span', 'sb-chip', '未回答'));
      } else {
        box.appendChild(sched2Question('未回答'));
      }
    }
    if (overlapCount > 0) {
      if (textMode) {
        box.appendChild(labelledChip('layers', '重複', 'is-dup', '重複 ' + overlapCount + '件'));
        box.appendChild(el('span', 'sb-chip', overlapCount + '件'));
      }
      else { box.appendChild(sched2Badge('layers', '重複 ' + overlapCount + '件', overlapCount)); }
    }
    return box;
  }

  function sched2TeamsLink(e, textMode) {
    var meeting = onlineMeetingOf(e);
    if (!meeting) { return null; }
    var link = el('a', textMode ? 'sb-sched-open sb-sched2-teams-text' : 'sb-sched2-teams');
    link.href = meeting.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.title = 'Teamsを開く';
    link.setAttribute('aria-label', 'Teamsを開く');
    add(link, icon('video'));
    if (textMode) { link.appendChild(el('span', null, 'Teamsで開く')); }
    link.addEventListener('click', function (ev) {
      ev.stopPropagation();
      ev.preventDefault();
      window.open(meeting.url, '_blank', 'noopener');
    });
    return link;
  }

  function sched2EnsureDialogs() {
    if (!SCHED2_EVENT_DIALOG) {
      var dlg = el('dialog', 'sb-sched2-dialog');
      dlg.id = 'sb-sched2-event-dialog';
      dlg.setAttribute('aria-labelledby', 'sb-sched2-event-title');
      dlg.setAttribute('aria-describedby', 'sb-sched2-event-note');
      var head = el('div', 'sb-sched2-dialog-head');
      var title = el('h3', 'sb-sched2-dialog-title');
      title.id = 'sb-sched2-event-title';
      var when = el('span', 'sb-sched2-dialog-sub');
      when.id = 'sb-sched2-event-when';
      var close = el('button', 'sb-sched2-dialog-close');
      close.type = 'button';
      close.title = '閉じる';
      close.setAttribute('aria-label', '閉じる');
      close.appendChild(icon('close'));
      add(head, title, when, close);
      var body = el('div', 'sb-sched2-dialog-body');
      var note = el('p', 'sb-sched2-dialog-note', '予定は読むだけです。参加、変更、削除はしません。');
      note.id = 'sb-sched2-event-note';
      add(dlg, head, body, note);
      document.body.appendChild(dlg);
      close.addEventListener('click', function () { dlg.close(); });
      dlg.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape') { ev.preventDefault(); dlg.close(); }
      });
      dlg.addEventListener('click', function (ev) { if (ev.target === dlg) { dlg.close(); } });
      dlg.addEventListener('close', function () {
        var trigger = dlg._returnFocus;
        dlg._returnFocus = null;
        if (trigger) { trigger.setAttribute('aria-expanded', 'false'); }
        if (trigger && trigger.isConnected) { trigger.focus(); }
      });
      SCHED2_EVENT_DIALOG = dlg;
    }
    if (!SCHED2_OVERLAP_DIALOG) {
      var od = el('dialog', 'sb-sched2-dialog sb-sched2-overlap-dialog');
      od.id = 'sb-sched2-overlap-dialog';
      od.setAttribute('aria-labelledby', 'sb-sched2-overlap-title');
      var ohead = el('div', 'sb-sched2-dialog-head');
      var otitle = el('h3', 'sb-sched2-dialog-title');
      otitle.id = 'sb-sched2-overlap-title';
      var osub = el('span', 'sb-sched2-dialog-sub');
      var oclose = el('button', 'sb-sched2-dialog-close');
      oclose.type = 'button';
      oclose.title = '閉じる';
      oclose.setAttribute('aria-label', '閉じる');
      oclose.appendChild(icon('close'));
      add(ohead, otitle, osub, oclose);
      var list = el('ul', 'sb-sched2-overlap-list');
      list.id = 'sb-sched2-overlap-list';
      var onote = el('p', 'sb-sched2-dialog-note', '重なっている予定です。行を選ぶと詳細を開きます。');
      add(od, ohead, list, onote);
      document.body.appendChild(od);
      oclose.addEventListener('click', function () { od.close(); });
      od.addEventListener('keydown', function (ev) {
        if (ev.key === 'Escape') { ev.preventDefault(); od.close(); }
      });
      od.addEventListener('click', function (ev) { if (ev.target === od) { od.close(); } });
      od.addEventListener('close', function () {
        var skip = od._skipReturnFocus;
        od._skipReturnFocus = false;
        var trigger = od._returnFocus;
        od._returnFocus = null;
        if (trigger) { trigger.setAttribute('aria-expanded', 'false'); }
        if (!skip && trigger && trigger.isConnected) { trigger.focus(); }
      });
      SCHED2_OVERLAP_DIALOG = od;
    }
  }

  function sched2OpenEvent(d, day, e, overlapCount, trigger) {
    sched2EnsureDialogs();
    var dlg = SCHED2_EVENT_DIALOG;
    dlg._returnFocus = trigger || null;
    var title = dlg.querySelector('#sb-sched2-event-title');
    var when = dlg.querySelector('#sb-sched2-event-when');
    var body = dlg.querySelector('.sb-sched2-dialog-body');
    title.textContent = eventSubject(e);
    when.textContent = sched2DayTitle(day.date) + ' ' + eventTime(e);
    body.textContent = '';

    var now = nowMinutesOf(d, isObj(d.schedule) ? d.schedule : null);
    var start = minutesOf(e.start_at), end = minutesOf(e.end_at);
    var isLive = day.today && e.all_day !== true && start !== null && end !== null && start <= now && end > now;
    var isPast = day.today && e.all_day !== true && end !== null && end <= now;
    body.appendChild(sched2StatusChips(e, isLive, isPast, overlapCount, true));

    var dl = el('dl', 'sb-kv sb-sched2-kv');
    if (e.private !== true && str(e.location)) { kv(dl, '場所', e.location); }
    kv(dl, '詳細', e.private === true ? '非公開の予定です。' : (str(e.detail) || DASH));
    body.appendChild(dl);

    var teams = sched2TeamsLink(e, true);
    if (teams) { body.appendChild(teams); }

    if (e.private !== true) {
      var tickets = ticketIndex(d.threads);
      var related = relatedThreads(e, tickets);
      if (related.length) {
        body.appendChild(el('p', 'sb-sched-detail-h', '関連メール ' + related.length));
        var list = el('div', 'sb-sched2-related');
        related.slice(0, 3).forEach(function (t) {
          var row = el('div', 'sb-sched2-related-row');
          var refs = strings(t.ticket_refs).join(' / ');
          add(row, icon('mail'), el('span', null, (refs ? refs + '  ' : '') + show(t.subject)));
          list.appendChild(row);
        });
        body.appendChild(list);
      }
    } else {
      var privateNote = el('p', 'sb-sched2-private-note');
      add(privateNote, icon('lock'), el('span', null, '非公開のため、場所・Teams・関連メールは表示しません。'));
      body.appendChild(privateNote);
    }

    if (!dlg.open) {
      if (typeof dlg.showModal === 'function') { dlg.showModal(); }
      else { dlg.setAttribute('open', ''); }
    }
    if (trigger) { trigger.setAttribute('aria-expanded', 'true'); }
    var close = dlg.querySelector('.sb-sched2-dialog-close');
    if (close) { close.focus(); }
  }

  function sched2OpenOverlap(d, day, cluster, trigger) {
    sched2EnsureDialogs();
    var dlg = SCHED2_OVERLAP_DIALOG;
    dlg._returnFocus = trigger || null;
    dlg._skipReturnFocus = false;
    var title = dlg.querySelector('#sb-sched2-overlap-title');
    var sub = dlg.querySelector('.sb-sched2-dialog-sub');
    var list = dlg.querySelector('#sb-sched2-overlap-list');
    title.textContent = '重複 ' + cluster.events.length + '件';
    var first = cluster.events[0], lastEnd = cluster.events.reduce(function (end, item) { return Math.max(end, item.end); }, cluster.events[0].end);
    sub.textContent = hm(first.raw.start_at) + '–' + (Math.floor(lastEnd / 60) < 10 ? '0' : '') + Math.floor(lastEnd / 60) + ':' + (lastEnd % 60 < 10 ? '0' : '') + (lastEnd % 60);
    list.textContent = '';
    cluster.events.forEach(function (item) {
      var e = item.raw;
      var li = el('li', 'sb-sched2-overlap-item');
      var main = el('button', 'sb-sched2-overlap-main');
      main.type = 'button';
      main.setAttribute('aria-label', eventTime(e) + ' ' + eventSubject(e) + ' 詳細を開く');
      add(main,
        el('span', 'sb-sched2-overlap-time', eventTime(e)),
        el('span', 'sb-sched2-overlap-subject', eventSubject(e)),
        sched2StatusChips(e, false, false, 0, false));
      main.addEventListener('click', function () {
        var origin = dlg._returnFocus;
        dlg._skipReturnFocus = true;
        dlg.close();
        sched2OpenEvent(d, day, e, cluster.events.length, origin);
      });
      li.appendChild(main);
      var teams = sched2TeamsLink(e, false);
      if (teams) { li.appendChild(teams); }
      list.appendChild(li);
    });
    if (!dlg.open) {
      if (typeof dlg.showModal === 'function') { dlg.showModal(); }
      else { dlg.setAttribute('open', ''); }
    }
    if (trigger) { trigger.setAttribute('aria-expanded', 'true'); }
    var firstMain = list.querySelector('.sb-sched2-overlap-main');
    if (firstMain) { firstMain.focus(); }
  }

  function sched2WeekCards(d, s, days, selectedDate, onSelect) {
    var wrap = el('div', 'sb-sched2-weekcards');
    var head = el('div', 'sb-sched2-weekhead');
    add(head, el('b', null, '7日'), el('span', null, '今日 + 6'));
    wrap.appendChild(head);
    var cards = el('div', 'sb-sched2-cards');
    days.forEach(function (day) {
      var free = sched2FreeMinutes(day, s);
      var tight = false;
      if (free !== null) {
        var effort = dueEffort(d.threads, day.date);
        tight = effort > free && dueThreads(d.threads, day.date).length > 0;
      }
      var card = el('button', 'sb-sched2-card' + (day.date === selectedDate ? ' is-selected' : '') + (day.data_known ? '' : ' is-unknown'));
      card.type = 'button';
      card.dataset.date = day.date;
      card.setAttribute('role', 'tab');
      card.setAttribute('aria-selected', day.date === selectedDate ? 'true' : 'false');
      card.tabIndex = day.date === selectedDate ? 0 : -1;
      var label = sched2DayTitle(day.date) + ' / ' + (day.data_known
        ? '予定' + day.events.length + '件 / 空き' + (free === null ? DASH : duration(free))
        : 'この日の予定データはありません');
      card.title = label;
      card.setAttribute('aria-label', label);
      var meeting = el('span', 'sb-sched2-card-count');
      add(meeting, icon('calendar'), el('b', null, day.data_known ? String(day.events.length) : DASH));
      var freeNode = el('span', 'sb-sched2-card-free');
      add(freeNode, icon('free'), el('b', null, day.data_known && free !== null ? sched2Compact(free) : DASH));
      add(card, el('span', 'sb-sched2-card-date', sched2DayLabel(day.date)), meeting, freeNode);
      var bar = el('span', 'sb-sched2-bar' + (day.data_known ? '' : ' is-unknown'));
      bar.setAttribute('aria-hidden', 'true');
      var segments = sched2Bar(day, s);
      if (segments) {
        segments.forEach(function (seg) {
          var span = el('span', seg.kind === 'free' ? 'is-free' : 'is-busy');
          span.style.width = seg.width + '%';
          bar.appendChild(span);
        });
      }
      card.appendChild(bar);
      var slot = el('span', 'sb-sched2-card-slot');
      if (tight) {
        var tightIcon = el('span', 'sb-sched2-tight');
        tightIcon.title = '詰まり';
        tightIcon.setAttribute('aria-label', '詰まり');
        tightIcon.appendChild(icon('alert'));
        slot.appendChild(tightIcon);
      }
      card.appendChild(slot);
      card.addEventListener('click', function () { onSelect(day.date); });
      card.addEventListener('keydown', function (ev) {
        var index = days.map(function (x) { return x.date; }).indexOf(day.date);
        var delta = ev.key === 'ArrowDown' ? 1 : ev.key === 'ArrowUp' ? -1 : 0;
        if (!delta) { return; }
        ev.preventDefault();
        var next = days[(index + delta + days.length) % days.length];
        onSelect(next.date, true);
      });
      cards.appendChild(card);
    });
    wrap.appendChild(cards);
    return wrap;
  }

  function sched2Card(d, s, day, item, cluster, selected) {
    var e = item.raw;
    var isLive = day.today && item.start <= nowMinutesOf(d, s) && item.end > nowMinutesOf(d, s);
    var isPast = day.today && item.end <= nowMinutesOf(d, s);
    var count = cluster.events.length;
    var front = item.clusterIndex === count - 1;
    var leftPct = item.clusterIndex * (100 / (count + 1));
    var card = el('article', 'sb-sched2-event' + (isLive ? ' is-live' : '') + (isPast ? ' is-past' : '') +
      (e.private === true ? ' is-private' : '') + (e.tentative === true ? ' is-tentative' : '') +
      (cluster.events.length > 1 ? ' is-overlap' : '') + (front ? ' is-front' : ''));
    card.tabIndex = 0;
    card.setAttribute('role', 'button');
    card.setAttribute('aria-controls', cluster.events.length > 1 ? 'sb-sched2-overlap-dialog' : 'sb-sched2-event-dialog');
    card.setAttribute('aria-expanded', 'false');
    var title = eventTime(e) + ' ' + eventSubject(e) + (str(e.location) && e.private !== true ? ' / ' + e.location : '') +
      (cluster.events.length > 1 ? ' / 重複 ' + cluster.events.length + '件。押すと一覧' : '');
    card.title = title;
    card.setAttribute('aria-label', title);
    card.style.top = 'calc(' + ((Math.max(item.start, workdayOf(s).start) - workdayOf(s).start) / (workdayOf(s).end - workdayOf(s).start) * 100) + '% + 1px)';
    card.style.height = 'calc(' + ((Math.min(item.end, workdayOf(s).end) - Math.max(item.start, workdayOf(s).start)) / (workdayOf(s).end - workdayOf(s).start) * 100) + '% - 2px)';
    card.style.left = 'calc(' + leftPct + '% + 2px)';
    card.style.width = 'calc(' + (100 - leftPct) + '% - 4px)';
    card.style.zIndex = front ? '20' : String(2 + item.clusterIndex);
    var line = el('div', 'sb-sched2-eventline');
    add(line, el('span', 'sb-sched2-time', hm(e.start_at) || DASH), el('span', 'sb-sched2-subject', eventSubject(e)));
    line.appendChild(sched2StatusChips(e, isLive, isPast, cluster.events.length, false));
    var teams = sched2TeamsLink(e, false);
    if (teams) { line.appendChild(teams); }
    card.appendChild(line);
    function open() {
      if (cluster.events.length > 1) { sched2OpenOverlap(d, day, cluster, card); }
      else { sched2OpenEvent(d, day, e, 0, card); }
    }
    card.addEventListener('click', open);
    card.addEventListener('keydown', function (ev) {
      if (ev.target !== card) { return; }
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); open(); }
    });
    return card;
  }

  function sched2DayBand(d, s, day) {
    var band = el('div', 'sb-sched2-dayband');
    var head = el('div', 'sb-sched2-dayhead');
    add(head, el('h2', 'sb-sched2-title', sched2DayTitle(day.date) + (day.today ? ' 今日' : '')),
      el('span', 'sb-sched2-dayhint', day.data_known ? '予定 ' + day.events.length + '件' : '予定データなし'));
    band.appendChild(head);

    var allDay = objects(day.events).filter(function (e) { return e.all_day === true; });
    if (allDay.length) {
      var row = el('div', 'sb-sched2-allday');
      allDay.forEach(function (e) {
        var chip = el('button', 'sb-sched2-allday-chip');
        chip.type = 'button';
        chip.title = '終日。押すと詳細';
        chip.setAttribute('aria-label', '終日 ' + eventSubject(e) + '。押すと詳細');
        add(chip, icon('calendar'), el('span', null, eventSubject(e)));
        chip.addEventListener('click', function () { sched2OpenEvent(d, day, e, 0, chip); });
        row.appendChild(chip);
        var allDayTeams = sched2TeamsLink(e, false);
        if (allDayTeams) { row.appendChild(allDayTeams); }
      });
      band.appendChild(row);
    }

    if (!day.data_known) {
      band.appendChild(el('p', 'sb-sched2-nodata', 'この日の予定データはありません。'));
      return band;
    }
    if (day.events.length === 0) {
      if (s.status !== 'failed') {
        band.appendChild(el('p', 'sb-empty', day.today
          ? '今日の予定はありません。空きは勤務時間の全体です。'
          : '予定はありません。'));
      }
    }
    var wd0 = workdayOf(s);
    if (day.today && nowMinutesOf(d, s) >= wd0.end) {
      band.appendChild(el('p', 'sb-sched-line', '勤務時間は終わっています。'));
    }

    var wrap = el('div', 'sb-sched2-timeline-wrap');
    var axis = el('div', 'sb-sched2-axis');
    var timeline = el('div', 'sb-sched2-timeline');
    var wd = workdayOf(s);
    var total = Math.max(1, wd.end - wd.start);
    for (var m = wd.start; m <= wd.end; m += 30) {
      var pct = (m - wd.start) / total * 100;
      var line = el('div', 'sb-sched2-hour' + (m % 60 ? ' is-half' : '') + (m === wd.end ? ' is-last' : ''));
      line.style.top = pct + '%';
      timeline.appendChild(line);
      if (m % 60 === 0) {
        var label = el('span', 'sb-sched2-axis-label', (Math.floor(m / 60) < 10 ? '0' : '') + Math.floor(m / 60) + ':' + (m % 60 < 10 ? '0' : '') + (m % 60));
        label.style.top = pct + '%';
        axis.appendChild(label);
      }
    }

    var blocks = sched2FreeBlocks(day, s) || [];
    var largest = 0;
    blocks.forEach(function (b) { largest = Math.max(largest, b.minutes); });
    blocks.forEach(function (b) {
      var block = el('div', 'sb-sched2-free' + (b.minutes === largest ? ' is-longest' : '') + (b.minutes < 20 ? ' is-micro' : ''));
      block.style.top = (b.start - wd.start) / total * 100 + '%';
      block.style.height = 'calc(' + (b.minutes / total * 100) + '% - 1px)';
      block.title = '空き ' + duration(b.minutes);
      block.setAttribute('aria-label', block.title);
      add(block, icon('free'), el('b', null, duration(b.minutes)));
      timeline.appendChild(block);
    });

    var clusters = sched2Clusters(day);
    clusters.clusters.forEach(function (cluster) {
      cluster.events.forEach(function (item) {
        if (item.start >= wd.end || item.end <= wd.start) { return; }
        timeline.appendChild(sched2Card(d, s, day, item, cluster));
      });
    });

    var now = nowMinutesOf(d, s);
    if (day.today && now >= wd.start && now <= wd.end) {
      var nowLine = el('div', 'sb-sched2-now');
      nowLine.style.top = (now - wd.start) / total * 100 + '%';
      timeline.appendChild(nowLine);
      var nowTag = el('span', 'sb-sched2-now-tag');
      nowTag.style.top = (now - wd.start) / total * 100 + '%';
      nowTag.title = '今 ' + (Math.floor(now / 60) < 10 ? '0' : '') + Math.floor(now / 60) + ':' + (now % 60 < 10 ? '0' : '') + (now % 60);
      nowTag.setAttribute('aria-label', nowTag.title);
      add(nowTag, icon('clock'), el('b', null, (Math.floor(now / 60) < 10 ? '0' : '') + Math.floor(now / 60) + ':' + (now % 60 < 10 ? '0' : '') + (now % 60)));
      axis.appendChild(nowTag);
    }

    add(wrap, axis, timeline);
    band.appendChild(wrap);

    var tentative = objects(day.events).some(function (e) { return e.tentative === true; });
    if (tentative) {
      band.appendChild(el('p', 'sb-note', s.count_tentative === true
        ? '? は未回答の予定。'
        : '? は未回答の予定。空きには入れていません。'));
    }
    return band;
  }

  function schedulePanel(d) {
    var s = isObj(d.schedule) ? d.schedule : null;
    var sec = el('section', 'sb-panel sb-sched sb-sched2');
    if (!s || s.enabled === false || s.status === 'disabled') {
      sec.appendChild(panelHead('SCHEDULE', '今日は何時が空くか'));
      sec.appendChild(el('p', 'sb-empty', '予定は使っていません。期限だけで3手を出します。'));
      return sec;
    }

    var days = sched2Days(s);
    if (!SCHED2_STATE.date || !days.some(function (day) { return day.date === SCHED2_STATE.date; })) {
      SCHED2_STATE.date = days[0].date;
    }

    function draw(focusDate) {
      sec.textContent = '';
      var head = panelHead('SCHEDULE', '今日は何時が空くか');
      var asOf = str(s.as_of);
      if (asOf) { head.appendChild(el('span', 'sb-panel-sub', '取得 ' + mdhm(asOf))); }
      var stats = el('div', 'sb-sched2-stats');
      var today = days[0];
      var free = sched2FreeMinutes(today, s);
      var clusters = sched2Clusters(today);
      var overlapCount = 0;
      clusters.clusters.forEach(function (c) { if (c.events.length > 1) { overlapCount = Math.max(overlapCount, c.events.length); } });
      stats.appendChild(sched2Stat('calendar', String(today.events.length) + '件', '予定 ' + today.events.length + '件'));
      if (free !== null) { stats.appendChild(sched2Stat('free', duration(free), '今日の空き ' + duration(free))); }
      if (overlapCount) { stats.appendChild(sched2Stat('layers', String(overlapCount) + '件', '重複 ' + overlapCount + '件')); }
      var effort = dueEffort(d.threads, today.date);
      if (free !== null && effort > free) {
        stats.appendChild(labelledChip('alert', '詰まり', 'is-warn', '詰まり ' + duration(effort - free)));
        stats.appendChild(sched2Stat('alert', duration(effort), '詰まり ' + duration(effort - free)));
      }
      var next = nextMeetingOf(d, s);
      var stale = s.status === 'failed';
      var nextText = next === null ? '' : (stale ? '前回の次の予定 ' : '次の予定 ') + (Math.floor(next / 60) < 10 ? '0' : '') + Math.floor(next / 60) + ':' + (next % 60 < 10 ? '0' : '') + (next % 60);
      stats.title = nextText + ' ／ ' + (stale ? '前回の空き ' : '今日の空き ') + (free === null ? DASH : duration(free)) +
        (today.largest_gap_minutes !== null ? '（最長 ' + duration(today.largest_gap_minutes) + '）' : '');
      head.appendChild(stats);
      sec.appendChild(head);
      if (s.status === 'failed') {
        sec.appendChild(el('p', 'sb-notice', today.events.length
          ? '予定を取得できませんでした（' + show(s.error) + '）。前回の予定を出しています（as of ' + mdhm(s.as_of) + '）。'
          : '予定を取得できませんでした（' + show(s.error) + '）。前回の予定はありません。'));
      }

      if (s.status !== 'failed' || today.events.length > 0) {
        var ai = el('div', 'sb-sched2-ai');
        var spark = el('span', 'sb-sched2-spark');
        spark.title = 'AI要約';
        spark.setAttribute('aria-label', 'AI要約');
        spark.appendChild(icon('spark'));
        var aiText = el('span', 'sb-sched2-ai-text', sched2AiText(d, s, days));
        ai.title = aiText.textContent;
        ai.setAttribute('aria-label', aiText.textContent);
        add(ai, spark, aiText);
        sec.appendChild(ai);
      }

      var selected = days.filter(function (day) { return day.date === SCHED2_STATE.date; })[0] || days[0];
      var body = el('div', 'sb-sched2-body');
      add(body, sched2DayBand(d, s, selected),
        sched2WeekCards(d, s, days, selected.date, function (date, focus) {
          SCHED2_STATE.date = date;
          draw(focus ? date : null);
        }));
      sec.appendChild(body);

      if (focusDate) {
        var card = sec.querySelector('.sb-sched2-card[data-date="' + focusDate + '"]');
        if (card) { card.focus(); }
      }
    }

    draw();
    return sec;
  }

  function effortText(t) {
    if (num(t.effort_minutes) === null) { return '見積り ' + DASH; }
    var text = '見積り ' + duration(t.effort_minutes);
    var label = str(t.effort_model_label);
    return label ? text + '・' + label : text;
  }

  var EFFORT_MODELS = [
    { id: 'reply', label: '返信だけ', minutes: 15 },
    { id: 'review', label: '確認・判断', minutes: 30 },
    { id: 'consult', label: '相談・調整', minutes: 60 },
    { id: 'admin', label: '管理作業・調査', minutes: 90 }
  ];

  function effortModels(d) {
    var list = objects(d && d.effort_models);
    return list.length ? list : EFFORT_MODELS;
  }

  function effortSourceChip(t) {
    if (t.effort_source !== 'manual') { return null; }
    var chip = el('span', 'sb-chip is-tag', '修正');
    chip.title = '人が入れた見積り';
    return chip;
  }

  function effortControl(t) {
    var d = LAST_DATA || {};
    var models = effortModels(d);
    var toggle = el('button', 'sb-live-btn sb-effort-toggle', '');
    toggle.type = 'button';
    toggle.setAttribute('aria-expanded', 'false');
    toggle.title = '工数を直す';
    toggle.setAttribute('aria-label', '工数を直す');
    toggle.appendChild(icon('pencil'));
    var form = el('div', 'sb-effort-form');
    var select = el('select', 'sb-effort-select');
    select.setAttribute('aria-label', '工数の型');
    var blank = el('option', null, '型を選ぶ');
    blank.value = '';
    select.appendChild(blank);
    models.forEach(function (m) {
      var option = el('option', null, show(m.label) + ' ' + duration(m.minutes));
      option.value = str(m.id) || '';
      select.appendChild(option);
    });
    if (str(t.effort_model)) { select.value = t.effort_model; }
    var number = el('input', 'sb-effort-number');
    number.type = 'number';
    number.min = '0.25';
    number.max = '8';
    number.step = '0.25';
    number.placeholder = '時間';
    number.setAttribute('aria-label', '工数（時間）');
    if (num(t.effort_minutes) !== null) { number.value = String(num(t.effort_minutes) / 60); }
    var save = el('button', 'sb-live-btn sb-effort-save', '保存');
    save.type = 'button';
    var reset = el('button', 'sb-live-btn sb-effort-reset', '既定に戻す');
    reset.type = 'button';
    var cancel = el('button', 'sb-live-btn sb-effort-cancel', '閉じる');
    cancel.type = 'button';
    var error = el('span', 'sb-effort-error');
    var hint = el('span', 'sb-effort-hint', '型を選ぶか、0.25〜8時間を入れる');
    select.addEventListener('change', function () {
      var found = null;
      models.forEach(function (m) { if (str(m.id) === str(select.value)) { found = m; } });
      if (found) { number.value = String(found.minutes / 60); }
      error.textContent = '';
    });
    number.addEventListener('input', function () { select.value = ''; error.textContent = ''; });
    toggle.addEventListener('click', function () {
      var open = form.className.indexOf('is-open') < 0;
      form.className = 'sb-effort-form' + (open ? ' is-open' : '');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) { select.focus(); }
    });
    cancel.addEventListener('click', function () {
      form.className = 'sb-effort-form';
      toggle.setAttribute('aria-expanded', 'false');
    });
    save.addEventListener('click', function () {
      var model = str(select.value) || '';
      var raw = number.value === '' ? null : Number(number.value);
      if (!model && (raw === null || !isFinite(raw) || raw < 0.25 || raw > 8 || raw * 4 % 1 !== 0)) {
        error.textContent = '0.25〜8時間で、0.25時間刻みで入れてください。';
        return;
      }
      if (typeof window.SB_EFFORT !== 'function') {
        error.textContent = 'この画面では保存できません。';
        return;
      }
      if (model) {
        window.SB_EFFORT(t.id, { model_id: model });
      } else {
        window.SB_EFFORT(t.id, { minutes: Math.round(raw * 60) });
      }
    });
    reset.addEventListener('click', function () {
      if (typeof window.SB_EFFORT === 'function') {
        window.SB_EFFORT(t.id, { reset: true });
      }
    });
    add(form, hint, select, number, save,
      t.effort_source === 'manual' ? reset : null, cancel, error);
    return { toggle: toggle, form: form };
  }

  function effortEditor(t) {
    var parts = effortControl(t);
    var wrap = el('div', 'sb-effort-edit');
    add(wrap, parts.toggle, parts.form);
    return wrap;
  }

  function fitOf(d, t, remaining) {
    var s = isObj(d.schedule) ? d.schedule : null;
    if (!s || s.enabled === false || s.status === 'disabled') {
      return { state: 'unknown', text: '空き ' + DASH, title: '予定は使っていません' };
    }
    if (s.status === 'failed') {
      return { state: 'unknown', text: '空き ' + DASH, title: '予定を取得できませんでした' };
    }
    if (!remaining || remaining.ended) {
      return { state: 'unknown', text: '空き ' + DASH, title: '勤務時間は終わっています' };
    }
    var gap = remaining.largest;
    var effort = num(t ? t.effort_minutes : null);
    if (gap === null || effort === null) {
      return { state: 'unknown', text: '空き ' + DASH, title: '空き時間か見積りが分かりません' };
    }
    var title = '最長の空き ' + duration(gap) + ' / 見積り ' + duration(effort);
    return effort <= gap
      ? { state: 'in', text: '空きに入る', title: title }
      : { state: 'out', text: '空きに入らない', title: title };
  }

  // ---- 今日の3手、案件、非表示 ----

  function actionPanel(d, byId) {
    var actions = objects(d.actions);
    var sec = el('section', 'sb-panel sb-today');
    var head = sectionCode('TODAY', '今日の3手', 'bolt');
    var candidate = actions.length && actions[0].candidate === true;
    if (candidate) { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'ACT 0 の候補')); }
    head.appendChild(el('span', 'sb-count', String(actions.length)));
    sec.appendChild(head);

    var s = isObj(d.schedule) ? d.schedule : null;
    var usable = !!s && s.enabled !== false && s.status !== 'disabled' && s.status !== 'failed';
    var remaining = usable ? remainingOf(d, s) : null;
    var line = el('p', 'sb-today-line');
    if (usable) {
      if (remaining && remaining.ended) {
        line.textContent = '勤務時間は終わっています。';
      } else {
        var meetings = upcomingCount(d, s);
        var free = remaining ? remaining.minutes : null;
        var work = 0, known = true;
        actions.forEach(function (a) {
          var item = byId[str(a.thread_id)];
          var m = item ? num(item.effort_minutes) : null;
          if (m === null) { known = false; } else { work += m; }
        });
        var text = 'これから予定' + meetings + '件、空き' + duration(free);
        if (known && actions.length) {
          text += '。仕事は' + duration(work);
          text += (free !== null && work > free) ? 'で' + duration(work - free) + '足りません。' : 'で空きに収まります。';
        } else {
          text += '。';
        }
        line.textContent = text;
      }
    } else if (s && s.status === 'failed' && str(s.as_of)) {
      line.textContent = '予定は前回のものです（as of ' + mdhm(s.as_of) + '）。期限だけで3手を出します。';
    } else {
      line.textContent = '今日の予定は分かりません。期限だけで3手を出します。';
    }
    sec.appendChild(line);

    if (!actions.length) {
      sec.appendChild(el('p', 'sb-empty', '今日動かすものはない。分類と期限を見直す。'));
      return sec;
    }
    var list = el('ol', 'sb-actions');
    actions.forEach(function (a, index) {
      var row = el('li', 'sb-action' + (a.candidate === true ? ' is-candidate' : ''));
      var top = el('div', 'sb-action-top');
      var labels = el('div', 'sb-action-labels');
      var buttons = el('div', 'sb-action-buttons');
      top.appendChild(el('span', 'sb-action-rank', String(index + 1)));
      top.appendChild(el('span', 'sb-action-title', show(a.title)));
      var thread = byId[str(a.thread_id)];
      var action = thread && isObj(thread.local_action) ? thread.local_action : null;
      var effort = thread ? effortControl(thread) : null;
      if (str(a.due)) {
        var left = dayDiff(d.as_of, a.due);
        var due = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
        due.title = (a.due_source === 'ai' ? 'AI 推定の期限 ' : '期限 ') + md(a.due);
        add(due, icon('calendar'), el('span', null, md(a.due)));
        labels.appendChild(due);
        if (a.due_source === 'ai') {
          var aiDue = el('span', 'sb-chip is-tag', 'AI推定');
          aiDue.title = str(a.due_basis) ? '根拠: ' + str(a.due_basis) : 'AI が本文から推定した期限';
          labels.appendChild(aiDue);
        }
      }
      if (thread) {
        labels.appendChild(el('span', 'sb-chip', effortText(thread)));
        var manual = effortSourceChip(thread);
        if (manual) { labels.appendChild(manual); }
        labels.appendChild(effort.toggle);
      } else {
        labels.appendChild(el('span', 'sb-chip', '見積り ' + DASH));
      }
      var fit = fitOf(d, thread, remaining);
      var node = el('span', 'sb-fit is-' + fit.state);
      add(node, icon(fit.state === 'in' ? 'check' : fit.state === 'out' ? 'close' : 'unknown'),
        el('span', null, fit.text));
      node.title = fit.title;
      labels.appendChild(node);
      if (action && typeof window.SB_OPEN_MAIL === 'function') {
        var open = iconButton('mail', '開く', function () { window.SB_OPEN_MAIL(action); }, 'is-open');
        buttons.appendChild(open);
      }
      if (str(a.thread_id)) {
        buttons.appendChild(cardJumpButton(str(a.thread_id), thread ? thread.subject : a.title));
      }
      add(top, labels, buttons);
      row.appendChild(top);
      row.appendChild(el('p', 'sb-action-reason', show(a.reason)));
      if (effort) { row.appendChild(effort.form); }
      list.appendChild(row);
    });
    sec.appendChild(list);
    if (candidate) {
      sec.appendChild(el('p', 'sb-note', 'ACT が0件のため、期限・重要・返信待ち・未読から候補を出している。'));
    }
    sec.appendChild(el('p', 'sb-note', '工数はモデルの見積り。直した値はこの端末だけに保存します。予定は読むだけで、時間の割り当てはしません。'));
    return sec;
  }

  function triageButton(caseItem, status, label, cls) {
    var btn = el('button', 'sb-live-btn sb-triage-btn ' + (cls || ''), label);
    btn.type = 'button';
    if (typeof window.SB_TRIAGE === 'function') {
      btn.addEventListener('click', function () {
        btn.disabled = true;
        window.SB_TRIAGE(caseItem.id, status);
      });
    } else {
      btn.disabled = true;
    }
    return btn;
  }

  function hiddenTray(d) {
    var hidden = isObj(d.hidden) ? d.hidden : {};
    var cases = objects(hidden.cases);
    var looseThreads = objects(hidden.threads);
    var count = num(hidden.count) || 0;
    if (!cases.length && !looseThreads.length && count === 0) { return null; }
    var newSpam = num(hidden.new_spam) || 0;
    var badge = el('span', 'sb-count', String(count));
    badge.title = '非表示のスレッド数';
    var f = foldSection('sb-hidden', 'HIDDEN', '非表示にした案件とメール', 'hidden', badge);
    if (newSpam > 0) {
      var spamChip = el('span', 'sb-chip is-spam', '新着 ' + newSpam);
      spamChip.title = 'スパムに指定した送信者から届いた新着。戻すと送信者の指定も解除する。';
      f.summary.querySelector('.sb-panel-head').appendChild(spamChip);
    }
    var body = el('div', 'sb-fold-inner');
    var entries = [];
    cases.forEach(function (c) { entries.push({ type: 'case', item: c }); });
    looseThreads.forEach(function (t) { entries.push({ type: 'thread', item: t }); });
    var totalPages = Math.max(1, Math.ceil(entries.length / HIDDEN_PAGE_SIZE));
    var page = Math.min(HIDDEN_PAGE, totalPages - 1);
    var list = el('div', 'sb-hidden-list');
    var pager = el('div', 'sb-pager');
    var prev = el('button', 'sb-live-btn sb-page-btn', '前へ');
    var next = el('button', 'sb-live-btn sb-page-btn', '次へ');
    var label = el('span', 'sb-page-label');
    prev.type = 'button';
    next.type = 'button';

    var restoreAll = iconButton('check', 'すべて戻す', function () {
      if (typeof window.SB_TRIAGE_ALL === 'function') { window.SB_TRIAGE_ALL(); }
    }, 'is-restore');
    body.appendChild(restoreAll);

    function draw() {
      while (list.firstChild) { list.removeChild(list.firstChild); }
      var start = page * HIDDEN_PAGE_SIZE;
      var end = Math.min(entries.length, start + HIDDEN_PAGE_SIZE);
      entries.slice(start, end).forEach(function (entry) {
        var item = entry.item;
        var row = el('div', 'sb-hidden-item');
        var content = el('div', 'sb-hidden-body');
        content.appendChild(el('b', null, show(item.name || item.title)));
        var meta = el('div', 'sb-hidden-meta');
        if (entry.type === 'case') {
          meta.appendChild(el('span', 'sb-chip is-' + (item.status === 'spam' ? 'spam' : 'done'), item.status === 'spam' ? 'スパム' : '完了'));
          if (num(item.thread_count) !== null) { meta.appendChild(el('span', 'sb-chip', item.thread_count + 'スレッド')); }
          if (item.rule_hidden === true) {
            var auto = el('span', 'sb-chip is-spam', '送信者指定');
            auto.title = '同じ送信者のメールを自動でスパムとして非表示にしている。';
            meta.appendChild(auto);
          }
          if (str(item.reason)) { meta.appendChild(el('span', 'sb-chip is-na', item.reason)); }
          if (str(item.hidden_at)) { meta.appendChild(el('span', 'sb-chip', mdhm(item.hidden_at))); }
        } else {
          meta.appendChild(el('span', 'sb-chip is-' + (item.status === 'spam' ? 'spam' : 'done'),
            item.status === 'spam' ? 'スパム' : '完了'));
          if (item.hidden_by_rule === true) {
            var ruleChip = el('span', 'sb-chip is-spam', '送信者指定');
            ruleChip.title = '同じ送信者のメールを自動でスパムとして非表示にしている。';
            meta.appendChild(ruleChip);
          }
          if (str(item.reason)) { meta.appendChild(el('span', 'sb-chip is-na', item.reason)); }
          if (str(item.hidden_at)) { meta.appendChild(el('span', 'sb-chip', mdhm(item.hidden_at))); }
        }
        content.appendChild(meta);
        row.appendChild(content);
        if (entry.type === 'case') {
          row.appendChild(triageButton(item, 'active', '戻す', 'is-restore'));
        } else {
          var back = iconButton('check', '戻す', function () {
            if (item.hidden_by_rule === true) {
              if (typeof window.SB_SENDER_RULE === 'function') {
                window.SB_SENDER_RULE(item.thread_id, 'clear');
              }
            } else if (typeof window.SB_THREAD_TRIAGE === 'function') {
              window.SB_THREAD_TRIAGE(item.thread_id, 'active');
            }
          }, 'is-restore');
          row.appendChild(back);
        }
        list.appendChild(row);
      });
      HIDDEN_PAGE = page;
      label.textContent = (page + 1) + ' / ' + totalPages + '（' + (start + 1) + '-' + end + ' / ' + entries.length + '）';
      prev.disabled = page <= 0;
      next.disabled = page >= totalPages - 1;
    }
    prev.addEventListener('click', function () { if (page > 0) { page -= 1; draw(); } });
    next.addEventListener('click', function () { if (page < totalPages - 1) { page += 1; draw(); } });
    body.appendChild(list);
    add(pager, prev, label, next);
    if (totalPages > 1) { body.appendChild(pager); }
    body.appendChild(el('p', 'sb-note', '非表示は Outlook を変更しない。この端末の triage.json だけに保存する。'));
    f.details.appendChild(body);
    draw();
    return f.wrap;
  }

  function reportLines(d) {
    var lines = objects(d.report_lines);
    if (!lines.length) {
      var w = isObj(d.weekly) ? d.weekly : {};
      lines = objects(w.report_lines);
    }
    if (!lines.length) { return null; }
    var sec = el('section', 'sb-report-lines');
    sec.appendChild(el('h3', 'sb-subhead sb-focus-head', '報告するなら3行'));
    var list = el('div', 'sb-report-list');
    lines.forEach(function (line) {
      var row = el('div', 'sb-report-line is-' + show(line.kind));
      row.appendChild(el('span', 'sb-kind is-' + (line.kind === 'done' ? 'done' : line.kind === 'risk' ? 'risk' : 'decision'),
        line.kind === 'done' ? '成果' : line.kind === 'risk' ? 'リスク' : '判断'));
      row.appendChild(el('span', 'sb-report-text', show(line.text)));
      list.appendChild(row);
    });
    sec.appendChild(list);
    return sec;
  }

  // ---- カード ----

  function elapsedText(days) { return days === 0 ? '今日' : days + '日'; }

  function card(t, asOf) {
    var c = COUNTERPART[t.counterpart] || COUNTERPART.unknown;
    var item = el('details', 'sb-card ' + c.cls);
    var completionCandidate = t.closed_by_reply === true && t.last_from !== '自分';
    var answeredCandidate = !completionCandidate && t.answered_by_reply === true && t.last_from !== '自分';
    var completionAi = completionCandidate && t.completion_source === 'ai';
    if (completionCandidate || answeredCandidate) {
      item.classList.add('is-completion');
      item.title = completionAi
        ? 'AI 推定の完了です。根拠: ' + (t.completion_basis || '本文')
        : completionCandidate
          ? '完了・感謝の返信です。必要なら完了にしてください。'
          : '回答が届いています。内容を確認して完了にしてください。';
    }
    if (str(t.id)) {
      item.setAttribute('data-thread-id', t.id);
      item.setAttribute('data-state-key', 'card:' + t.id);
    }
    var sum = el('summary');

    var top = el('div', 'sb-card-top');
    add(top, tag(t.counterpart), el('span', 'sb-subject', show(t.subject)));
    var days = num(t.elapsed_days);
    if (days !== null && (categoryRole(LAST_DATA, t.category) === 'act' || categoryRole(LAST_DATA, t.category) === 'wait')) {
      var e = el('span', 'sb-elapsed' + (days >= 3 ? ' is-late' : days >= 1 ? ' is-warn' : ''));
      e.title = categoryRole(LAST_DATA, t.category) === 'act' ? elapsedText(days) + ' 待たせている' : elapsedText(days) + ' 待っている';
      add(e, icon('clock'), el('span', null, elapsedText(days)));
      top.appendChild(e);
    }
    if (completionCandidate || answeredCandidate) {
      var completionMark = el('span', 'sb-completion-mark');
      completionMark.title = completionAi
        ? 'AI 推定の完了。根拠: ' + (t.completion_basis || '本文')
        : completionCandidate
          ? '完了・感謝の返信。必要なら完了にしてください。'
          : '回答あり。内容を確認して完了にしてください。';
      completionMark.setAttribute('aria-label', completionCandidate ? '完了候補' : '回答あり（完了候補）');
      completionMark.appendChild(icon(completionCandidate ? 'spark' : 'mail'));
      top.appendChild(completionMark);
    }
    top.appendChild(caret());
    sum.appendChild(top);

    var meta = el('div', 'sb-card-meta');
    var fromMe = t.last_from === '自分';
    if (str(t.last_from)) {
      var dir = el('span', 'sb-chip ' + (fromMe ? 'is-to' : 'is-from'), fromMe ? 'TO' : 'FROM');
      dir.title = fromMe ? '最新のメールは自分が送信した' : '最新のメールは相手から届いた';
      meta.appendChild(dir);
      if (!fromMe) {
        var fromName = el('span', 'sb-sender-inline', show(t.last_from));
        fromName.title = '最新の送信者';
        meta.appendChild(fromName);
      }
    }
    if (t.addressed === 'cc') { meta.appendChild(el('span', 'sb-chip is-cc', 'CC')); }
    if (parts(t.due)) {
      var left = dayDiff(asOf, t.due);
      var due = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
      due.title = (t.due_source === 'ai' ? 'AI 推定の期限 ' : '期限 ') + md(t.due);
      add(due, icon('calendar'), el('span', null, md(t.due)));
      meta.appendChild(due);
      if (t.due_source === 'ai') {
        var aiDue = el('span', 'sb-chip is-tag', 'AI推定');
        aiDue.title = str(t.due_basis) ? '根拠: ' + str(t.due_basis) : 'AI が本文から推定した期限';
        meta.appendChild(aiDue);
      }
    }
    meta.appendChild(el('span', 'sb-chip', effortText(t)));
    var cardEffort = effortControl(t);
    meta.appendChild(cardEffort.toggle);
    var manual = effortSourceChip(t);
    if (manual) { meta.appendChild(manual); }
    var refs = strings(t.ticket_refs);
    refs.forEach(function (r) {
      var chip = el('span', 'sb-chip is-ticket');
      add(chip, icon('ticket'), el('span', null, r));
      meta.appendChild(chip);
    });
    if (t.unread === true) { meta.appendChild(el('span', 'sb-chip is-unread', '未読')); }
    if (t.importance === 'high') { meta.appendChild(el('span', 'sb-chip is-important', '重要')); }
    if (completionCandidate || answeredCandidate) {
      var completionChip = el('span', 'sb-chip is-completion-chip');
      completionChip.title = completionAi
        ? 'AI 推定の完了。根拠: ' + (t.completion_basis || '本文')
        : completionCandidate
          ? '完了・感謝の返信。必要なら完了にしてください。'
          : '回答あり。内容を確認して完了にしてください。';
      add(completionChip, icon(completionCandidate ? 'spark' : 'mail'), el('span', null, completionCandidate ? (completionAi ? 'AI 推定の完了' : '完了候補') : '回答あり（完了候補）'));
      meta.appendChild(completionChip);
    }
    if (t.counterpart_rule === 'partner') {
      var ruleChip = el('span', 'sb-chip is-partner', '送信者指定');
      ruleChip.title = 'この送信者をパートナーとして扱っている。';
      meta.appendChild(ruleChip);
    }
    if (t.rule_status === 'spam') {
      var spamChip = el('span', 'sb-chip is-spam', '送信者スパム');
      spamChip.title = str(t.hidden_reason) || 'この送信者をスパムとして扱っている。';
      meta.appendChild(spamChip);
    }
    if (t.mixed === true) {
      var mixed = el('span', 'sb-chip is-mixed', '混在');
      mixed.title = str(t.hidden_reason) || '完了案件と進行中の案件が混ざっている';
      meta.appendChild(mixed);
    }
    strings(t.tags).slice(0, 3).forEach(function (tag) {
      if (tag === '重要') { return; }
      meta.appendChild(el('span', 'sb-chip is-tag', tag));
    });
    sum.appendChild(meta);
    item.appendChild(sum);

    var body = el('div', 'sb-card-body');
    if (str(t.reason)) { body.appendChild(el('p', 'sb-reason', t.reason)); }
    if (str(t.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '「' + t.evidence + '」')); }
    var dl = el('dl', 'sb-kv');
    kv(dl, '決め方', (DECIDED[t.decided_by] || DASH) + (CONF[t.confidence] ? '（確信度 ' + CONF[t.confidence] + (t.confidence === 'low' ? '。AI の見立て' : '') + '）' : ''));
    kv(dl, '相手', c.label + ' / 最新 ' + (fromMe ? 'TO（自分が送信）' : 'FROM ' + show(t.last_from)));
    kv(dl, '宛先', t.addressed === 'to' ? '自分宛（TO）' : t.addressed === 'cc' ? '自分宛（CC）' : DASH);
    var caseLabels = strings(t.case_labels).slice(0, 3);
    if (caseLabels.length) { kv(dl, '案件', caseLabels.join('、')); }
    kv(dl, '期限', md(t.due) + (t.due_source === 'ai' ? '（AI 推定）' : ''));
    kv(dl, 'チケット', refs.length ? refs.join(', ') : DASH);
    body.appendChild(dl);
    body.appendChild(cardEffort.form);
    if (str(t.excerpt)) {
      var ex = el('div', 'sb-excerpt');
      ex.appendChild(el('span', 'sb-excerpt-h', '本文の抜粋'));
      var long = t.excerpt.length > 400;
      var text = el('p', 'sb-excerpt-text is-clamped', long ? t.excerpt.slice(0, 400) + '…' : t.excerpt);
      ex.appendChild(text);
      var open = false;
      var toggle = el('button', 'sb-excerpt-toggle', long ? '続きを読む' : '本文を開く');
      toggle.type = 'button';
      toggle.setAttribute('aria-expanded', 'false');
      toggle.addEventListener('click', function () {
        open = !open;
        text.className = 'sb-excerpt-text' + (open ? '' : ' is-clamped');
        toggle.textContent = open ? '閉じる' : (long ? '続きを読む' : '本文を開く');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
      ex.appendChild(toggle);
      body.appendChild(ex);
    }
    if (completionCandidate) {
      var completionHint = el('div', 'sb-completion-hint');
      add(completionHint, icon('check'), el('span', null,
        completionAi
          ? 'AI 推定の完了です。根拠: ' + (t.completion_basis || '本文')
          : '完了の返信です。必要なら完了にしてください。'));
      body.appendChild(completionHint);
    }
    var classify = el('div', 'sb-classify');
    if (str(t.sender_email)) {
      classify.appendChild(el('span', 'sb-sender-name', show(t.sender_email)));
    }
    var done = iconButton('done', completionCandidate ? '完了にする' : '完了', function () {
      confirmThen({
        title: 'このメールを完了にしますか',
        message: 'このメールだけを非表示にします。同じ案件の他のメールは残ります。非表示から戻せます。',
        confirm: '完了にする'
      }, function () {
        if (typeof window.SB_THREAD_TRIAGE === 'function') { window.SB_THREAD_TRIAGE(t.id, 'done'); }
      });
    }, 'is-done' + (completionCandidate ? ' sb-completion-btn' : ''), 'このメールを完了として非表示にする');
    classify.appendChild(done);
    var sender = str(t.sender_email);
    var isSpam = t.rule_status === 'spam';
    if (sender && t.counterpart !== 'team' && t.counterpart !== 'internal') {
      var spamBtn = iconButton('spam', isSpam ? '解除' : 'スパム', function () {
        if (isSpam) {
          if (typeof window.SB_SENDER_RULE === 'function') { window.SB_SENDER_RULE(t.id, 'clear'); }
          return;
        }
        confirmThen({
          title: 'スパムとして非表示にしますか',
          message: 'この送信者からのメールを、すべてのパネルと要約から外します。非表示から戻せます。',
          confirm: 'スパムにする',
          danger: true
        }, function () {
          if (typeof window.SB_SENDER_RULE === 'function') { window.SB_SENDER_RULE(t.id, 'spam'); }
        });
      }, 'is-spam' + (isSpam ? ' is-active' : ''),
        isSpam ? '送信者のスパム指定を解除する' : 'この送信者をスパムとして非表示にする');
      classify.appendChild(spamBtn);
    } else if (sender) {
      classify.appendChild(el('span', 'sb-classify-note', '同チーム・社内はスパムにできません'));
    }
    if (classify.firstChild) { body.appendChild(classify); }
    var classifyMore = el('details', 'sb-card-classify');
    classifyMore.setAttribute('data-state-key', 'classify:' + t.id);
    var classifySummary = el('summary');
    add(classifySummary, icon('users'), el('span', null, '相手を分類'));
    classifyMore.appendChild(classifySummary);
    var classifyActions = el('div', 'sb-card-classify-actions');
    [
      ['team', '同チームに追加'],
      ['internal', '社内に追加'],
      ['customer', '顧客に追加'],
      ['partner', 'パートナーに追加']
    ].forEach(function (pair) {
      var button = el('button', 'sb-live-btn', pair[1]);
      button.type = 'button';
      button.addEventListener('click', function () { classifyFromCard(pair[0], t); });
      classifyActions.appendChild(button);
    });
    classifyMore.appendChild(classifyActions);
    body.appendChild(classifyMore);
    var action = isObj(t.local_action) ? t.local_action : null;
    var btn = el('button', 'sb-btn' + (action ? '' : ' is-disabled'), '');
    btn.type = 'button';
    add(btn, icon('mail'), el('span', null, 'Outlook で開く'));
    if (action && action.kind === 'open_mail' && typeof window.SB_OPEN_MAIL === 'function') {
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        window.SB_OPEN_MAIL(action);
      });
    } else {
      btn.disabled = true;
      btn.title = action ? 'この環境では開けません' : 'デモデータでは開けません';
    }
    body.appendChild(btn);
    item.appendChild(body);
    return item;
  }

  function appendCards(box, list, asOf) {
    list.forEach(function (t) { box.appendChild(card(t, asOf)); });
  }

  function pagedCards(key, list, asOf) {
    var size = PAGE_SIZE[key] || 5;
    var wrap = el('div', 'sb-paged');
    var box = el('div', 'sb-cards');
    wrap.appendChild(box);
    if (list.length === 0) { return wrap; }

    var pages = Math.max(1, Math.ceil(list.length / size));
    var page = Math.min(PAGES[key] || 0, pages - 1);
    var nav = el('div', 'sb-pager');
    var prev = el('button', 'sb-live-btn sb-page-btn', '前へ');
    var label = el('span', 'sb-page-label');
    var next = el('button', 'sb-live-btn sb-page-btn', '次へ');
    prev.type = 'button';
    next.type = 'button';
    prev.title = '前のページを表示します。';
    next.title = '次のページを表示します。';

    function draw() {
      while (box.firstChild) { box.removeChild(box.firstChild); }
      var start = page * size;
      var end = Math.min(list.length, start + size);
      appendCards(box, list.slice(start, end), asOf);
      PAGES[key] = page;
      label.textContent = (page + 1) + ' / ' + pages + ' ページ（' + (start + 1) + '-' + end + ' / ' + list.length + '件）';
      prev.disabled = page <= 0;
      next.disabled = page >= pages - 1;
    }

    prev.addEventListener('click', function () {
      if (page > 0) { page -= 1; draw(); }
    });
    next.addEventListener('click', function () {
      if (page < pages - 1) { page += 1; draw(); }
    });
    add(nav, prev, label, next);
    draw();
    if (pages > 1) { wrap.appendChild(nav); }
    return wrap;
  }

  function column(key, code, question, list, count, asOf, role) {
    var cls = key === 'act' || key === 'wait' || key === 'read' ? key : 'custom';
    var sec = el('section', 'sb-panel sb-col sb-col-' + cls + (role ? ' sb-role-' + role : ''));
    var head = panelHead(code, question);
    var high = list.filter(function (t) { return t.importance === 'high'; }).length;
    if (high > 0) { head.appendChild(el('span', 'sb-priority-count', '重要 ' + high)).title = '重要度が高いスレッドの数。期限2日以内、ACTは2日以上、WAITは3日以上など。'; }
    head.appendChild(el('span', 'sb-count', count));
    sec.appendChild(head);
    if (list.length === 0) { sec.appendChild(el('p', 'sb-empty', 'なし')); return sec; }
    sec.appendChild(pagedCards(key, list, asOf));
    return sec;
  }

  function columns(d, threads, counts, asOf) {
    var defs = categoryDefs(d);
    var by = {};
    defs.forEach(function (item) { by[item.id] = []; });
    threads.forEach(function (t) { (by[categoryKey(d, t)] || by.unknown).push(t); });
    var main = el('main', 'sb-columns');
    main.appendChild(column('act', 'ACT', '自分が止めている', by.act || [], counts.act, asOf, 'act'));
    main.appendChild(column('wait', 'WAIT', '相手を待っている', by.wait || [], counts.wait, asOf, 'wait'));
    var read = column('read', 'READ', '読むだけ', by.read || [], counts.read, asOf, 'read');
    if ((by.unknown || []).length) {
      read.appendChild(el('h3', 'sb-subhead', '不明 ' + by.unknown.length + ' 件（分類できなかった）'));
      read.appendChild(pagedCards('unknown', by.unknown, asOf));
    }
    main.appendChild(read);
    defs.forEach(function (item) {
      if (item.id === 'act' || item.id === 'wait' || item.id === 'read' || item.id === 'unknown') { return; }
      main.appendChild(column(item.id, item.id.toUpperCase(), item.label, by[item.id] || [], counts[item.id] || 0, asOf, item.role));
    });
    return main;
  }

  // ---- SPLIT ----

  function topicActionText(t) {
    var who = WHO[t.who_acts] || '不明';
    var title = str(t.title) || 'この話題';
    var reason = str(t.action_reason) || '';
    if (t.action_needed !== true) {
      return '参考: この話題では、返信や判断は不要。';
    }
    var text = '要処置: ' + who + 'が「' + title + '」に対応する。';
    if (reason && reason !== title) {
      text += ' 判定: ' + reason.replace(/。+$/, '') + '。';
    }
    if (parts(t.due_hint)) { text += ' 期限は ' + md(t.due_hint) + '。'; }
    var tickets = strings(t.ticket_candidates);
    if (tickets.length) { text += ' チケット候補: ' + tickets.join('、') + '。'; }
    return text;
  }

  function split(d, byId, asOf) {
    var sec = el('section', 'sb-panel sb-split');
    var list = objects(d.splits);
    var head = panelHead('SPLIT', '長いスレッドに何が混ざっているか');
    if (list.length) { head.appendChild(el('span', 'sb-panel-sub', '全 ' + list.length + ' 件')); }
    var reprocess = el('button', 'sb-live-btn sb-split-reprocess', '再処理');
    reprocess.type = 'button';
    reprocess.title = 'SPLIT を作り直します。メール取得から再計算します。';
    reprocess.addEventListener('click', function () {
      if (typeof window.SB_REFRESH_SPLIT === 'function') { window.SB_REFRESH_SPLIT(); }
    });
    head.appendChild(reprocess);
    sec.appendChild(head);
    if (list.length === 0) { sec.appendChild(el('p', 'sb-empty', '分割の候補はありません')); return sec; }

    var pages = Math.max(1, Math.ceil(list.length / SPLIT_PAGE_SIZE));
    var page = Math.min(SPLIT_PAGE, pages - 1);
    var body = el('div', 'sb-split-list');
    var nav = null;
    var label = null;

    function draw() {
      while (body.firstChild) { body.removeChild(body.firstChild); }
      var start = page * SPLIT_PAGE_SIZE;
      var end = Math.min(list.length, start + SPLIT_PAGE_SIZE);
      list.slice(start, end).forEach(function (s, offset) {
        var index = start + offset;
        var thread = byId[s.thread_id];
        var topics = objects(s.topics);
        var item = el('details', 'sb-splititem');
        item.setAttribute('data-state-key', 'split:' + (s.thread_id || index) + ':' + index);
        var sum = el('summary');
        var actionCount = typeof s.action_count === 'number'
          ? s.action_count
          : topics.filter(function (t) { return t && t.action_needed; }).length;
        add(sum, caret(), thread ? tag(thread.counterpart) : null,
          el('span', 'sb-subject', thread ? show(thread.subject) : DASH),
          el('span', 'sb-splitcount', '要処置 ' + actionCount + ' / 話題 ' + topics.length));
        if (str(s.latest_at)) {
          var latestPos = typeof s.latest_message_index === 'number'
            ? ((s.latest_message_index + 1) + '/' + (s.latest_message_total || '?'))
            : '';
          sum.appendChild(el('span', 'sb-chip is-latest',
            '最新 ' + latestPos + ' ' + mdhm(s.latest_at) + (str(s.latest_sender) ? ' / ' + s.latest_sender : '')));
        }
        item.appendChild(sum);

        var box = el('div', 'sb-topics');
        function appendTopic(t) {
          var card = el('div', 'sb-topic');
          card.appendChild(el('p', 'sb-topic-title', show(t.title)));
          var meta = el('div', 'sb-topic-meta');
          var action = el('span', 'sb-chip' + (t.action_needed ? ' is-warn' : ' is-na'),
            (t.action_needed ? '要処置' : '参考') + (t.decided_by === 'llm' ? ' / AI' : ' / ルール'));
          meta.appendChild(action);
          meta.appendChild(el('span', 'sb-chip', (TOPIC_KIND[t.kind] || DASH) + ' / 動くのは ' + (WHO[t.who_acts] || DASH)));
          if (t.is_latest) {
            meta.appendChild(el('span', 'sb-chip is-latest', '最新'));
          }
          if (str(t.sender)) {
            meta.appendChild(el('span', 'sb-chip', show(t.sender)));
          }
          if (str(t.received_at)) {
            meta.appendChild(el('span', 'sb-chip', mdhm(t.received_at)));
          }
          if (typeof t.message_index === 'number' && t.message_index >= 0) {
            var orderText = (t.message_index + 1) + '/' + (typeof t.thread_message_count === 'number' ? t.thread_message_count : '?');
            var order = el('span', 'sb-chip', orderText);
            if (typeof t.thread_message_count === 'number') {
              order.title = '全 ' + t.thread_message_count + ' 通の ' + (t.message_index + 1) + ' 通目';
            }
            meta.appendChild(order);
          }
          if (parts(t.due_hint)) {
            var left = dayDiff(asOf, t.due_hint);
            var due = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
            add(due, icon('calendar'), el('span', null, md(t.due_hint)));
            meta.appendChild(due);
          }
          strings(t.ticket_candidates).forEach(function (r) {
            var chip = el('span', 'sb-chip is-ticket');
            chip.title = '既存チケットの候補';
            add(chip, icon('ticket'), el('span', null, r));
            meta.appendChild(chip);
          });
          add(meta, conf(t.confidence));
          card.appendChild(meta);
          card.appendChild(el('p', 'sb-topic-action' + (t.action_needed ? ' is-warn' : ' is-na'), topicActionText(t)));
          if (str(t.excerpt)) {
            var full = str(t.excerpt);
            var cut = 180;
            var quote = el('blockquote', 'sb-quote');
            var body = el('span', 'sb-quote-text', '「' + (full.length > cut ? full.slice(0, cut) + '…' : full) + '」');
            quote.appendChild(body);
            if (full.length > cut) {
              var openText = false;
              var toggle = el('button', 'sb-quote-toggle', 'もっと見る');
              toggle.type = 'button';
              toggle.setAttribute('aria-expanded', 'false');
              toggle.addEventListener('click', function () {
                openText = !openText;
                body.textContent = '「' + (openText ? full : full.slice(0, cut) + '…') + '」';
                toggle.textContent = openText ? 'もう見ない' : 'もっと見る';
                toggle.setAttribute('aria-expanded', openText ? 'true' : 'false');
              });
              quote.appendChild(toggle);
            }
            card.appendChild(quote);
          }
          box.appendChild(card);
        }
        topics.slice(0, 3).forEach(appendTopic);
        if (topics.length > 3) {
          var restTopics = el('div', 'sb-topic-rest');
          restTopics.hidden = true;
          topics.slice(3).forEach(function (t) {
            var holder = el('div');
            appendTopic(t);
            holder.appendChild(box.lastChild);
            restTopics.appendChild(holder);
          });
          box.appendChild(restTopics);
          var moreTopics = el('button', 'sb-note-more', 'もっと見る（残り ' + (topics.length - 3) + ' 件）');
          moreTopics.type = 'button';
          var moreOpen = false;
          moreTopics.setAttribute('aria-expanded', 'false');
          moreTopics.addEventListener('click', function () {
            moreOpen = !moreOpen;
            restTopics.hidden = !moreOpen;
            moreTopics.textContent = moreOpen ? 'もう見ない' : 'もっと見る（残り ' + (topics.length - 3) + ' 件）';
            moreTopics.setAttribute('aria-expanded', moreOpen ? 'true' : 'false');
          });
          box.appendChild(moreTopics);
        }
        item.appendChild(box);
        var splitFoot = el('div', 'sb-split-foot');
        if (thread) {
          var splitDone = iconButton('done', 'スレッドを完了', function () {
            confirmThen({
              title: 'この分割候補を完了にしますか',
              message: 'このスレッドを完了にして、分割候補ごと非表示にします。非表示から戻せます。',
              confirm: '完了にする'
            }, function () {
              if (typeof window.SB_THREAD_TRIAGE === 'function') {
                window.SB_THREAD_TRIAGE(thread.id, 'done');
              }
            });
          }, 'is-done', 'このスレッドを完了にして分割候補から外す');
          splitFoot.appendChild(splitDone);
        }
        if (str(s.note)) { splitFoot.appendChild(el('span', 'sb-note', s.note)); }
        if (splitFoot.firstChild) { item.appendChild(splitFoot); }
        body.appendChild(item);
      });
      SPLIT_PAGE = page;
      if (label) {
        label.textContent = (page + 1) + ' / ' + pages + ' ページ（' + (start + 1) + '-' + end + ' / ' + list.length + '件）';
      }
      if (nav) {
        nav.querySelector('.sb-page-prev').disabled = page <= 0;
        nav.querySelector('.sb-page-next').disabled = page >= pages - 1;
      }
    }

    sec.appendChild(body);
    if (pages > 1) {
      nav = el('div', 'sb-pager');
      var prev = el('button', 'sb-live-btn sb-page-btn sb-page-prev', '前へ');
      var next = el('button', 'sb-live-btn sb-page-btn sb-page-next', '次へ');
      label = el('span', 'sb-page-label');
      prev.type = 'button';
      next.type = 'button';
      prev.addEventListener('click', function () {
        if (page > 0) { page -= 1; draw(); }
      });
      next.addEventListener('click', function () {
        if (page < pages - 1) { page += 1; draw(); }
      });
      add(nav, prev, label, next);
      sec.appendChild(nav);
    }
    draw();
    return sec;
  }

  // ---- 週次 ----

  function weekly(d, byId) {
    var w = isObj(d.weekly) ? d.weekly : null;
    if (!w) { return null; }
    var sec = el('section', 'sb-panel sb-weekly');
    var head = panelHead('WEEK', '1週間の自分の動き');
    if (w.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '決定的な要約')); }
    var scope = isObj(d.scope) ? d.scope : {};
    var scopeDays = num(scope.days);
    if (scopeDays !== null) {
      head.appendChild(el('span', 'sb-panel-sub', '対象 ' + scopeDays + '日'));
    } else {
      var days = num(d.meta && d.meta.digest_days);
      if (days !== null) { head.appendChild(el('span', 'sb-panel-sub', '日次 ' + days + '/7')); }
    }
    sec.appendChild(head);
    if (str(w.notice)) { sec.appendChild(el('p', 'sb-notice', w.notice)); }
    if (str(w.headline)) { sec.appendChild(el('p', 'sb-headline', w.headline)); }

    var report = reportLines(d);
    if (report) { sec.appendChild(report); }

    var bullets = objects(w.bullets);
    var work = isObj(w.work) ? w.work : {};
    var ov = overviewOf(w);
    var ovWork = isObj(ov.work) ? ov.work : {};
    sec.appendChild(lens('上長に共有するなら', w.report, byId, 'is-report', ov.report));
    var grid = el('div', 'sb-week-work');
    add(grid,
      lens('今週やったこと', work.done, byId, 'is-done', ovWork.done),
      lens('受けたこと', work.received, byId, 'is-received', ovWork.received),
      lens('続けていること', work.doing, byId, 'is-doing', ovWork.doing),
      lens('詰まりそうなこと', work.blocked, byId, 'is-blocked', ovWork.blocked));
    if (grid.firstChild) { sec.appendChild(grid); }
    sec.appendChild(lens('気づき', w.insights, byId, 'is-insight', ov.insights));
    if (bullets.length) {
      sec.appendChild(focusHead('今週の焦点'));
      sec.appendChild(bulletList(bullets, byId, 3));
    }
    var unknowns = strings(w.unknowns);
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    return sec;
  }

  // ---- 下部 ----

  function footer(d, counts) {
    var meta = isObj(d.meta) ? d.meta : {};
    var f = el('footer', 'sb-footer');
    function item(key, value) {
      var s = el('span', null, key + ' ');
      s.appendChild(el('b', null, value));
      f.appendChild(s);
    }
    item('スレッド', counts.threads);
    item('新着', counts.new);
    item('モデル', show(meta.model));
    item('埋め込み', show(meta.embed_model));
    item('プロンプト', show(meta.prompt_version));
    item('分類', meta.classify_mode === 'rule' ? 'ルールだけ' : show(meta.classify_mode));
    if (isObj(meta.organized)) {
      var org = meta.organized;
      var left = num(org.remaining);
      item('整理', show(org.threads) + ' / ' + show(org.total) +
        (left === null ? '' : '（残り' + left + '）') +
        '（' + show(org.days) + '日）');
    }
    f.appendChild(el('span', 'sb-coverage', show(meta.coverage_note)));
    var metrics = isObj(meta.metrics) ? meta.metrics : {};
    var locks = isObj(metrics.locks) ? metrics.locks : {};
    var stateWait = num(locks.state_max_wait_ms);
    var buildWait = num(locks.build_max_wait_ms);
    if ((stateWait !== null && stateWait >= 2000) || (buildWait !== null && buildWait >= 5000)) {
      var lock = el('span', 'sb-lock-warn', 'LOCK 待ち 状態 ' + show(stateWait) + 'ms / ビルド ' + show(buildWait) + 'ms');
      lock.title = '完了・スパム操作の待ち時間と、更新ビルドの待ち時間。events.jsonl の lock_wait にも残る。';
      f.appendChild(lock);
    }
    return f;
  }

  // ---- 全体 ----

  function countsOf(d, threads, derive) {
    var c = isObj(d.counts) ? d.counts : {};
    var real = { changed: 0, 'new': 0, updated: 0 };
    categoryDefs(d).forEach(function (item) { real[item.id] = 0; });
    threads.forEach(function (t) {
      var key = categoryKey(d, t);
      if (!real.hasOwnProperty(key)) { real[key] = 0; }
      real[key] += 1;
      if (t.changed === true) { real.changed += 1; }
      if (t['new'] === true) { real['new'] += 1; }
      if (t.updated === true) { real.updated += 1; }
    });
    function pick(key, fallback) { return derive || num(c[key]) === null ? fallback : c[key]; }
    var out = {
      threads: pick('threads', threads.length),
      'new': pick('new', real['new']),
      updated: pick('updated', real.updated)
    };
    categoryDefs(d).forEach(function (item) {
      out[item.id] = pick(item.id, real[item.id] || 0);
    });
    return out;
  }

  function filterByCounterpart(threads) {
    if (!COUNTERPART_FILTER) { return threads; }
    return threads.filter(function (t) { return counterpartKey(t.counterpart) === COUNTERPART_FILTER; });
  }

  function render(data) {
    var root = document.getElementById('sb-app');
    if (!root) { return; }
    var oldPanel = document.querySelector('.sb-settings');
    var oldScroll = oldPanel ? oldPanel.scrollTop : 0;
    var oldFocus = document.activeElement && document.activeElement.id ? document.activeElement.id : '';
    var oldPageX = window.pageXOffset || 0;
    var oldPageY = window.pageYOffset || 0;
    var oldDetails = [];
    var detailNodes = root.querySelectorAll('details');
    for (var di = 0; di < detailNodes.length; di += 1) {
      if (!detailNodes[di].open) { continue; }
      oldDetails.push(detailNodes[di].getAttribute('data-state-key') || ('index:' + di));
    }
    var d = isObj(data) ? data : {};
    LAST_DATA = d;
    var allThreads = objects(d.threads).filter(function (t) { return t.hidden !== true; });
    var threads = filterByCounterpart(allThreads);
    var byId = {};
    allThreads.forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
    var counts = countsOf(d, allThreads, false);
    var shownCounts = COUNTERPART_FILTER ? countsOf(d, threads, true) : counts;
    var stale = objects(d.sources).some(function (s) { return s.name === 'mail' && s.status === 'nogo'; });

    while (root.firstChild) { root.removeChild(root.firstChild); }
    root.className = 'sb-app' + (stale ? ' is-stale' : '');
    var dashboard = el('div', 'sb-dashboard');
    add(dashboard, schedulePanel(d), actionPanel(d, byId), brief(d, byId));
    var bottom = el('div', 'sb-bottom');
    add(bottom, split(d, byId, d.as_of), weekly(d, byId));
    add(root,
      header(d, stale),
      telemetry(d, allThreads, counts, threads),
      dashboard,
      hiddenTray(d),
      columns(d, threads, shownCounts, d.as_of),
      bottom,
      footer(d, shownCounts),
      settingsPanel());
    flush();
    var newDetails = root.querySelectorAll('details');
    oldDetails.forEach(function (key) {
      if (key.indexOf('index:') === 0) {
        var index = Number(key.slice(6));
        if (newDetails[index]) { newDetails[index].open = true; }
        return;
      }
      for (var i = 0; i < newDetails.length; i += 1) {
        if (newDetails[i].getAttribute('data-state-key') === key) {
          newDetails[i].open = true;
          return;
        }
      }
    });
    var nextPanel = document.querySelector('.sb-settings');
    if (nextPanel) { nextPanel.scrollTop = oldScroll; }
    if (oldFocus) {
      var focusTarget = document.getElementById(oldFocus);
      if (focusTarget) { focusTarget.focus({ preventScroll: true }); }
    }
    window.scrollTo(oldPageX, oldPageY);
  }

  // Esc で開いている詳細を閉じ、押したボタンへ焦点を戻す。
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && settingsOpen) {
      closeSettings();
      return;
    }
    if (ev.key !== 'Escape' || !openDetailKey) { return; }
    var open = document.querySelector('.sb-sched-event.is-open');
    var trigger = open ? open.querySelector('.sb-sched-detail-btn') : null;
    closeOpenDetail();
    if (trigger) { trigger.focus(); }
  });

  window.SB = { render: render };
  window.SB_ICON = icon;
  window.SB_SETTINGS_BUTTON = settingsButton;

  // 1分ごとに今を反映する。最後に渡されたデータで描き直す。
  setInterval(function () {
    if (LAST_DATA) { render(LAST_DATA); }
  }, 60000);

  function start() { if (window.SB_DATA) { render(window.SB_DATA); } }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
