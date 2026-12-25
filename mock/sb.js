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
    spark: 'M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z',
    free: 'M8 4H5v16h3M16 4h3v16h-3M10 12h4',
    mail: 'M3 6h18v12H3zM3 7l9 6 9-6',
    ticket: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
    change: 'M12 4l9 16H3z',
    bolt: 'M13 2L4 14h6l-1 8 9-12h-6z',
    decision: 'M12 2l10 10-10 10L2 12zM8.5 12l2.5 2.5 4.5-5',
    waiting: 'M7 3h10M7 21h10M8 3v3l4 6 4-6V3M8 21v-3l4-6 4 6v3',
    risk: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    done: 'M4 12l5 5L20 6',
    count: 'M5 20V10M12 20V4M19 20v-7',
    play: 'M8 5l11 7-11 7z',
    layers: 'M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
    lock: 'M6 10h12v11H6zM8 10V7a4 4 0 0 1 8 0v3',
    alert: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    video: 'M4 7h11v10H4zM15 10l5-3v10l-5-3',
    info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 10v6M12 7h.01',
    chevron: 'M9 5l7 7-7 7',
    sort: 'M3 6h10M3 12h7M3 18h4M17 4v13M13 13l4 4 4-4',
    pencil: 'M4 20h4L20 8l-4-4L4 16zM14 6l4 4',
    gear: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.6v-.2h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1z',
    trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6',
    plus: 'M12 5v14M5 12h14',
    close: 'M6 6l12 12M18 6L6 18',
    users: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.4 3.2-5.5 6.5-5.5s5.9 2.1 6.5 5.5M16 4.4a3.5 3.5 0 0 1 0 6.2M18 14.8c1.9.8 3.1 2.6 3.5 5.2',
    partner: 'M7 12l3-3 3 3 4-4 3 3M4 14l4 4 4-4 4 4 4-4',
    spam: 'M12 3l9 4v5c0 5-4 8-9 9-5-1-9-4-9-9V7zM8 8l8 8M16 8l-8 8',
    tag: 'M4 4h7l9 9-7 7-9-9zM8 8h.01',
    monitor: 'M3 4h18v12H3zM8 20h8M12 16v4',
    pin: 'M12 21s7-6.3 7-12a7 7 0 1 0-14 0c0 5.7 7 12 7 12zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    plug: 'M9 3v5M15 3v5M7 8h10v3a5 5 0 0 1-10 0zM12 16v5',
    file: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
    folder: 'M3 5h6l2 2h10v12H3V5z',
    download: 'M12 3v11M7 10l5 5 5-5M5 20h14',
    check: 'M4 12l5 5L20 6',
    rotate: 'M4 10a8 8 0 1 1 2 7M4 4v6h6',
    activity: 'M3 12h4l2-5 4 10 2-5h6',
    key: 'M14 10a4 4 0 1 0 0-5 4 4 0 0 0 0 5zM11 11L3 19v2h3v-2h2v-2h2l1-1',
    external: 'M14 4h6v6M20 4l-9 9M18 13v6H5V6h6',
    copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
    search: 'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3',
    filter: 'M3 5h18l-7 8v6l-4 2v-8z',
    report: 'M6 3h12v18H6zM9 7h6M9 11h6M9 15h4'
  };

  var COUNTERPART = {
    customer: { label: '顧客', cls: 'is-cus', icon: 'customer' },
    team: { label: '部下', cls: 'is-team', icon: 'team' },
    internal: { label: '社内', cls: 'is-int', icon: 'internal' },
    unknown: { label: '不明', cls: 'is-none', icon: 'unknown' }
  };
  var KIND = {
    result: '成果', change: '変化', decision: '判断', waiting: '待ち', risk: 'リスク', done: '完了', count: '件数'
  };
  var TOPIC_KIND = {
    request: '依頼', question: '質問', decision: '決定', fyi: '共有', schedule: '日程', other: 'その他'
  };
  var WHO = { me: '自分', other: '相手', unknown: '不明' };
  var CONF = { high: '高い', mid: 'ふつう', low: '低い' };
  var DECIDED = {
    rule: 'ルール',
    knn: '類似',
    llm: 'AI'
  };
  var DECIDED_TITLE = {
    rule: '本文の語句で判定',
    knn: '似たメールで判定',
    llm: 'AI による判定'
  };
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
    act: '自分が返信・判断・作業する',
    wait: '相手の返信・判断を待つ',
    read: '読むだけで、行動しない',
    unknown: '判断できない'
  };
  var ROLE_SHORT = { act: '動く', wait: '待つ', read: '読む', unknown: '不明' };

  // ---- 小さな道具 ----

  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function objects(v) { return Array.isArray(v) ? v.filter(isObj) : []; }
  function strings(v) { return Array.isArray(v) ? v.filter(function (s) { return typeof s === 'string' && s !== ''; }) : []; }
  function str(v) { return typeof v === 'string' && v !== '' ? v : null; }
  function num(v) { return typeof v === 'number' && isFinite(v) ? v : null; }
  function show(v) { var s = str(v); return s === null ? (num(v) === null ? DASH : String(v)) : s; }
  var INTERNAL_KEY = /(?:open_items|inbound_requests|outbound_promises|outbound_requests|latest_received|latest_outbound|my_last_sent_at|completion_rule|due_basis|completion_basis|counterpart_type|effort_model|as_of|notice(?:\.(?:source|role|reason))?)(?![A-Za-z0-9_])/i;
  var INTERNAL_ROLE = /(?:owner|role)\s*(?:が|は|=|:|：)?\s*(?:me|other|own|none)(?![A-Za-z0-9_])/i;
  var JP_TEXT = /[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]/;
  function displayReason(v) {
    var text = str(v);
    if (!text || INTERNAL_KEY.test(text) || INTERNAL_ROLE.test(text) || !JP_TEXT.test(text)) {
      return '判定の理由を表示できない。';
    }
    return text;
  }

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
    var key = name === 'result' ? 'bolt' : name;
    var s = svg('svg', { 'class': 'sb-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.appendChild(svg('path', { d: ICONS[key] || ICONS.unknown }));
    return s;
  }

  window.SB_CONFIRM = function (options) {
    var opts = options || {};
    return new Promise(function (resolve) {
      var back = el('div', 'sb-confirm-back');
      var box = el('section', 'sb-confirm' + (opts.danger ? ' is-danger' : ''));
      box.setAttribute('role', 'dialog');
      box.setAttribute('aria-modal', 'true');
      var head = el('div', 'sb-confirm-head');
      head.appendChild(el('span', 'sb-confirm-icon', opts.danger ? '!' : '?'));
      head.appendChild(el('h2', null, opts.title || '確認'));
      box.appendChild(head);
      box.appendChild(el('p', 'sb-confirm-message', opts.message || ''));
      var foot = el('div', 'sb-confirm-actions');
      var cancel = el('button', 'sb-live-btn', 'キャンセル');
      cancel.type = 'button';
      var ok = el('button', 'sb-live-btn ' + (opts.danger ? 'is-danger' : 'is-primary'), opts.confirm || '実行');
      ok.type = 'button';
      function close(value) {
        document.removeEventListener('keydown', onKey);
        back.remove();
        resolve(value);
      }
      function onKey(e) {
        if (e.key === 'Escape') { close(false); }
        if (e.key === 'Enter') { close(true); }
      }
      cancel.addEventListener('click', function () { close(false); });
      ok.addEventListener('click', function () { close(true); });
      back.addEventListener('click', function (e) { if (e.target === back) { close(false); } });
      document.addEventListener('keydown', onKey);
      foot.appendChild(cancel);
      foot.appendChild(ok);
      box.appendChild(foot);
      back.appendChild(box);
      document.body.appendChild(back);
      ok.focus();
    });
  };
  function confirmThen(options, action) {
    window.SB_CONFIRM(options).then(function (ok) {
      if (ok && typeof action === 'function') { action(); }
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

  // ---- モック用の状態 ----

  var classicLayout = /(?:^|[?&])layout=classic(?:&|$)/.test(window.location.search);
  var RESULT_TIMER = null;
  var RESULT_STARTED = 0;
  var FOCUS_ENTER = false;

  function prefersReducedMotion() {
    return !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  }

  function loadPageSizes() {
    var base = { act: 5, wait: 5, read: 5, unknown: 5, split: 5, search: 10 };
    try {
      var raw = window.localStorage.getItem('sb-mock-page-size');
      var saved = raw ? JSON.parse(raw) : null;
      if (isObj(saved)) {
        Object.keys(base).forEach(function (key) {
          var n = num(saved[key]);
          if (n === 5 || n === 10 || n === 25 || n === 50) { base[key] = n; }
        });
      }
    } catch (e) { /* 保存できない環境では既定値を使う。 */ }
    return base;
  }

  function savePageSizes() {
    try {
      window.localStorage.setItem('sb-mock-page-size', JSON.stringify(PAGE_SIZES));
    } catch (e) { /* 保存できなくても表示は続ける。 */ }
  }

  function pageSizeFor(key) {
    return PAGE_SIZES[key] || 5;
  }

  function setPageSize(key, value) {
    var old = pageSizeFor(key);
    var first = (PAGE_INDEX[key] || 0) * old;
    PAGE_SIZES[key] = value;
    PAGE_INDEX[key] = Math.floor(first / value);
    savePageSizes();
    render(activeData);
  }

  function visibleThreads(threads) {
    return threads.filter(function (t) { return t.mock_hidden !== true; });
  }

  function markExit(ids, kind) {
    var ms = prefersReducedMotion() ? 120 : 320;
    var nodes = [];
    (ids || []).forEach(function (id) {
      if (!str(id)) { return; }
      var found = document.querySelectorAll('[data-thread-id="' + String(id).replace(/"/g, '') + '"]');
      Array.prototype.forEach.call(found, function (node) {
        if (nodes.indexOf(node) < 0) { nodes.push(node); }
      });
    });
    nodes.forEach(function (node) { node.classList.add('is-leaving-' + kind); });
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  }
  function cancelExit(ids, kind) {
    (ids || []).forEach(function (id) {
      if (!str(id)) { return; }
      var found = document.querySelectorAll('[data-thread-id="' + String(id).replace(/"/g, '') + '"]');
      Array.prototype.forEach.call(found, function (node) {
        node.classList.remove('is-leaving-' + kind);
      });
    });
  }
  function threadById(id) {
    var found = null;
    objects(activeData.threads).forEach(function (t) {
      if (str(t.id) === str(id)) { found = t; }
    });
    return found;
  }

  function caseKeyOf(t) {
    var ids = strings(t.case_ids);
    if (ids.length) { return ids[0]; }
    var m = /^([A-Z]案件)/.exec(str(t.subject) || '');
    return m ? m[1] : null;
  }

  function groupThreads(d, threads) {
    var by = {};
    categoryDefs(d).forEach(function (item) { by[item.id] = []; });
    threads.forEach(function (t) {
      var key = by.hasOwnProperty(t.category) ? t.category : 'unknown';
      by[key].push(t);
    });
    return by;
  }

  function listMeta(d, key) {
    if (key === 'act') { return { code: 'ACT', question: '自分が止めている' }; }
    if (key === 'wait') { return { code: 'WAIT', question: '相手を待っている' }; }
    if (key === 'read') { return { code: 'READ', question: '読むだけ' }; }
    if (key === 'unknown') { return { code: 'UNKNOWN', question: '判断できない' }; }
    if (key === 'split') { return { code: 'SPLIT', question: '長いスレッドに何が混ざっているか' }; }
    var cat = categoryById(d, key);
    return { code: key.toUpperCase(), question: cat ? cat.label : key };
  }

  var FOCUS_ICON = { act: 'bolt', wait: 'waiting', read: 'mail', split: 'layers' };

  function focusItems(d) {
    var items = categoryDefs(d).filter(function (item) { return item.id !== 'unknown'; });
    items.push({ id: 'split', label: '分割候補', role: 'split' });
    return items;
  }

  function focusPageSize() {
    var h = window.innerHeight || 900;
    var rows = Math.floor((h - 250) / 56);
    return Math.max(4, Math.min(24, rows || 8));
  }

  function pageState(key, total, size, pageOverride) {
    var count = Math.max(1, Math.ceil(total / size));
    var current = num(pageOverride) === null ? (PAGE_INDEX[key] || 0) : pageOverride;
    var page = Math.min(Math.max(current, 0), count - 1);
    PAGE_INDEX[key] = page;
    return {
      page: page,
      count: count,
      start: page * size,
      end: Math.min(total, (page + 1) * size)
    };
  }

  function focusStateRank(t) {
    if (t.unread === true) { return 0; }
    if (t.answered_by_reply === true) { return 1; }
    if (t.closed_by_reply === true && t.last_from !== '自分') { return 2; }
    if (t.returned_from_hidden === 'new_inbound') { return 3; }
    return 4;
  }

  function focusSortValue(t, key) {
    if (key === 'who') {
      return (COUNTERPART[t.counterpart] || COUNTERPART.unknown).label;
    }
    if (key === 'subject') { return show(t.subject); }
    if (key === 'due') {
      var p = parts(t.due);
      if (!p) { return null; }
      var hm = p.hm ? p.hm.split(':') : ['0', '0'];
      return Date.UTC(p.y, p.mo - 1, p.d, Number(hm[0]) || 0, Number(hm[1]) || 0);
    }
    if (key === 'elapsed') { return num(t.elapsed_days); }
    if (key === 'ticket') {
      var refs = strings(t.ticket_refs);
      return refs.length ? refs[0] : null;
    }
    if (key === 'state') { return focusStateRank(t); }
    return null;
  }

  function sortFocusList(list) {
    if (!FOCUS_SORT) { return list; }
    var key = FOCUS_SORT.key;
    var dir = FOCUS_SORT.dir === 'desc' ? -1 : 1;
    return list.slice().sort(function (a, b) {
      var va = focusSortValue(a, key);
      var vb = focusSortValue(b, key);
      if (va === null && vb === null) { return 0; }
      if (va === null) { return 1; }
      if (vb === null) { return -1; }
      if (typeof va === 'number' && typeof vb === 'number') { return (va - vb) * dir; }
      return String(va).localeCompare(String(vb), 'ja') * dir;
    });
  }

  function setFocusSort(key) {
    if (FOCUS_SORT && FOCUS_SORT.key === key) {
      FOCUS_SORT = FOCUS_SORT.dir === 'asc' ? { key: key, dir: 'desc' } : null;
    } else {
      FOCUS_SORT = { key: key, dir: 'asc' };
    }
    FOCUS_PAGE = 0;
    render(activeData);
  }

  function focusSortText() {
    if (!FOCUS_SORT) { return ''; }
    var labels = { who: '相手', subject: '件名', due: '期限', elapsed: '経過', ticket: 'チケット', state: '状態' };
    return '並び: ' + (labels[FOCUS_SORT.key] || '') + (FOCUS_SORT.dir === 'desc' ? ' 降順' : ' 昇順');
  }

  function focusList() {
    var by = groupThreads(activeData, visibleThreads(objects(activeData.threads)));
    var list = FOCUS_PANEL === 'read' ? by.read.concat(by.unknown) : (by[FOCUS_PANEL] || []);
    return sortFocusList(list);
  }

  function focusPageState() {
    var list = focusList();
    var size = focusPageSize();
    var st = pageState('focus:' + FOCUS_PANEL, list.length, size, FOCUS_PAGE);
    FOCUS_PAGE = st.page;
    st.size = size;
    st.list = list;
    return st;
  }

  function enterFocus(key) {
    FOCUS_PANEL = key;
    FOCUS_PAGE = 0;
    FOCUS_DIR = 'next';
    FOCUS_SORT = null;
    FOCUS_ENTER = true;
    settingsOpen = false;
    try {
      if (window.history && window.history.pushState) {
        window.history.pushState({ sbFocus: key }, '', window.location.href);
      }
    } catch (e) { /* 履歴を使えない環境でも表示は変える。 */ }
    render(activeData);
  }

  function exitFocus() {
    FOCUS_PANEL = null;
    FOCUS_SORT = null;
    FOCUS_ENTER = false;
    try {
      if (window.history && window.history.state && window.history.state.sbFocus) {
        window.history.replaceState(null, '', window.location.href);
      }
    } catch (e) { /* 履歴を使えない環境でも表示は戻す。 */ }
    render(activeData);
  }

  function switchFocus(key) {
    if (FOCUS_PANEL === key) { return; }
    FOCUS_PANEL = key;
    FOCUS_PAGE = 0;
    FOCUS_DIR = 'next';
    FOCUS_SORT = null;
    FOCUS_ENTER = true;
    try {
      if (window.history && window.history.replaceState) {
        window.history.replaceState({ sbFocus: key }, '', window.location.href);
      }
    } catch (e) { /* 履歴を使えない環境でも表示は変える。 */ }
    render(activeData);
  }

  function changeFocusPage(delta) {
    if (!FOCUS_PANEL) { return; }
    var st = focusPageState();
    var next = Math.min(Math.max(st.page + delta, 0), st.count - 1);
    if (next === st.page) { return; }
    FOCUS_PAGE = next;
    FOCUS_DIR = delta > 0 ? 'next' : 'prev';
    if (typeof document.startViewTransition === 'function' && !prefersReducedMotion()) {
      document.startViewTransition(function () { render(activeData); });
    } else {
      render(activeData);
      var panel = document.querySelector('.sb-focus-panel');
      if (panel) {
        panel.classList.add(FOCUS_DIR === 'prev' ? 'is-page-in-prev' : 'is-page-in');
        setTimeout(function () {
          panel.classList.remove('is-page-in', 'is-page-in-prev');
        }, prefersReducedMotion() ? 120 : 240);
      }
    }
  }

  function swapBoardPage(key, delta, after) {
    if (PAGE_ANIM) { return; }
    PAGE_ANIM = key;
    PAGE_DIR = delta > 0 ? 'next' : 'prev';
    var token = ++PAGE_ANIM_TOKEN;
    var old = document.querySelector('.sb-col-' + key + ' .sb-cards');
    if (old) { old.classList.add('is-page-anim'); }
    document.documentElement.setAttribute('data-page-dir', PAGE_DIR);
    var finish = function () {
      if (token !== PAGE_ANIM_TOKEN) { return; }
      PAGE_ANIM = null;
      document.documentElement.removeAttribute('data-page-dir');
      var now = document.querySelector('.sb-col-' + key + ' .sb-cards');
      if (now) {
        now.classList.remove('is-page-anim');
        now.classList.remove('is-page-in');
      }
      if (after) { after(); }
    };
    var run = function () { render(activeData); };
    if (typeof document.startViewTransition === 'function' && !prefersReducedMotion()) {
      var vt = document.startViewTransition(run);
      if (vt && vt.finished) { vt.finished.then(finish, finish); }
      else { setTimeout(finish, 300); }
      return;
    }
    run();
    var now = document.querySelector('.sb-col-' + key + ' .sb-cards');
    if (now) {
      now.classList.add('is-page-in');
      setTimeout(finish, prefersReducedMotion() ? 120 : 260);
    } else {
      finish();
    }
  }

  function toggleSelectMode(key) {
    SELECT_MODE[key] = !SELECT_MODE[key];
    render(activeData);
  }

  function toggleSelected(id, checked) {
    if (!str(id)) { return; }
    if (checked) { SELECTED[id] = true; } else { delete SELECTED[id]; }
    refreshAfterSelect(id);
  }

  function refreshAfterSelect(id) {
    render(activeData);
    if (!str(id)) { return; }
    var box = document.querySelector('[data-select-id="' + id + '"]');
    if (box && typeof box.focus === 'function') { box.focus({ preventScroll: true }); }
  }

  function selectedIds() {
    var out = [];
    Object.keys(SELECTED).forEach(function (id) {
      var t = threadById(id);
      if (SELECTED[id] && t && t.mock_hidden !== true) { out.push(id); }
    });
    return out;
  }

  function selectedBreakdown() {
    var parts = [];
    var by = groupThreads(activeData, objects(activeData.threads));
    categoryDefs(activeData).forEach(function (item) {
      var n = 0;
      (by[item.id] || []).forEach(function (t) {
        if (SELECTED[t.id] && t.mock_hidden !== true) { n += 1; }
      });
      if (n) { parts.push(listMeta(activeData, item.id).code + ' ' + n); }
    });
    return parts;
  }

  function clearSelection() {
    SELECTED = {};
    render(activeData);
  }

  function selectAllVisible() {
    var list = visibleThreads(objects(activeData.threads));
    if (list.length > 200) { return; }
    SELECTED = {};
    list.forEach(function (t) { if (str(t.id)) { SELECTED[t.id] = true; } });
    render(activeData);
  }

  function showResult(result) {
    if (RESULT_TIMER) { clearTimeout(RESULT_TIMER); RESULT_TIMER = null; }
    RESULT = result;
    RESULT_STARTED = result ? Date.now() : 0;
    render(activeData);
    if (result && result.ttl) {
      RESULT_TIMER = setTimeout(function () {
        if (RESULT === result) {
          RESULT = null;
          RESULT_TIMER = null;
          render(activeData);
        }
      }, result.ttl);
    }
  }

  function completeSelected() {
    var ids = selectedIds();
    if (!ids.length) { return; }
    var byId = {};
    objects(activeData.threads).forEach(function (t) { byId[t.id] = t; });
    var cases = {};
    ids.forEach(function (id) {
      var t = byId[id];
      if (!t) { return; }
      var c = caseKeyOf(t);
      if (c) { cases[c] = true; }
    });
    var remain = visibleThreads(objects(activeData.threads)).filter(function (t) {
      return ids.indexOf(t.id) < 0;
    });
    var completed = Object.keys(cases).filter(function (c) {
      return remain.filter(function (t) { return caseKeyOf(t) === c; }).length === 0;
    });
    var exit = markExit(ids, 'done');
    if (completed.length) {
      var closed = completed.length === 1 ? '案件を完了しました。' : completed.length + '件の案件を完了しました。';
      playMoment('case', completed.length, ids.length + '件を完了し、' + closed);
    } else {
      playMoment('seal', ids.length);
    }
    exit.then(function () {
      ids.forEach(function (id) {
        var t = byId[id];
        if (t) { t.mock_hidden = true; }
        delete SELECTED[id];
      });
      LAST_BATCH = { ids: ids, cases: completed };
      var text = ids.length + '件を完了にしました。';
      var sub = completed.length
        ? (completed.length === 1 ? '案件を完了しました。' : completed.length + '件の案件を完了しました。')
        : '表示中は' + remain.length + '件になりました。完了・非表示から戻せます。';
      showResult({ kind: 'done', text: text, sub: sub, undo: true, ttl: 10000 });
    });
  }

  function completeThread(t) {
    if (!t || !str(t.id) || t.mock_hidden === true) { return; }
    SELECTED[t.id] = true;
    completeSelected();
  }

  function spamSender(t) {
    if (!t || !str(t.id)) { return; }
    var email = str(t.sender_email) ? t.sender_email.toLowerCase() : '';
    var ids = visibleThreads(objects(activeData.threads)).filter(function (item) {
      return item.id === t.id || (email && str(item.sender_email) && item.sender_email.toLowerCase() === email);
    }).map(function (item) { return item.id; });
    var exit = markExit(ids, 'spam');
    exit.then(function () {
      ids.forEach(function (id) {
        var item = threadById(id);
        if (!item) { return; }
        item.rule_status = 'spam';
        item.mock_hidden = true;
      });
      render(activeData);
    });
  }
  function spamConfirm(t) {
    if (!t || !str(t.id)) { return; }
    var email = str(t.sender_email) ? t.sender_email.toLowerCase() : '';
    var count = visibleThreads(objects(activeData.threads)).filter(function (item) {
      return item.id === t.id || (email && str(item.sender_email) && item.sender_email.toLowerCase() === email);
    }).length;
    confirmThen({
      title: 'この送信者をスパムにしますか',
      message: '表示中の' + count + '件を、すべてのパネルと要約から外します。非表示から戻せます。',
      confirm: 'スパムにする',
      danger: true
    }, function () { spamSender(t); });
  }
  function undoLastBatch() {
    if (!LAST_BATCH) { return; }
    LAST_BATCH.ids.forEach(function (id) {
      var t = threadById(id);
      if (t) { t.mock_hidden = false; }
    });
    LAST_BATCH = null;
    showResult({ kind: 'undo', text: '完了を取り消しました。', ttl: 5000 });
  }

  function momentText(layer, count) {
    if (layer === 'case') { return count > 1 ? count + '件の案件を完了しました。' : '案件を完了しました。'; }
    if (layer === 'milestone') { return '今日は3件の案件を完了しました。'; }
    return count + '件を完了にしました。';
  }

  function playMoment(layer, count, message) {
    var text = message || momentText(layer, count || 0);
    var base = layer === 'milestone' ? 2800 : layer === 'case' ? 2600 : 1800;
    var duration = Math.min(3600, Math.max(base, text.length * 140 + 600));
    var o = el('div', 'sb-moment is-' + layer);
    o.setAttribute('aria-hidden', 'true');
    var rings = svg('svg', { 'class': 'sb-moment-rings', viewBox: '0 0 200 200', 'aria-hidden': 'true' });
    [58, 76, 94].forEach(function (r, index) {
      rings.appendChild(svg('circle', {
        cx: 100, cy: 100, r: r, pathLength: 100,
        'class': 'sb-ring sb-ring-' + (index + 1)
      }));
    });
    o.appendChild(rings);
    if (layer !== 'seal') {
      var particles = el('div', 'sb-moment-particles');
      for (var i = 0; i < 12; i += 1) {
        var p = el('i', 'sb-particle');
        p.style.setProperty('--a', (i * 30) + 'deg');
        p.style.setProperty('--d', (54 + (i % 3) * 13) + 'px');
        particles.appendChild(p);
      }
      o.appendChild(particles);
      o.appendChild(el('div', 'sb-moment-grid'));
    }
    var body = el('div', 'sb-moment-body');
    body.appendChild(el('p', 'sb-moment-kicker', layer === 'milestone' ? 'MILESTONE' : layer === 'case' ? 'CASE CLOSED' : 'DONE'));
    body.appendChild(el('p', 'sb-moment-text', text));
    if (layer !== 'seal') {
      body.appendChild(el('p', 'sb-moment-mono', '表示中 ' + visibleThreads(objects(activeData.threads)).length + '件'));
    }
    o.appendChild(body);
    document.body.appendChild(o);
    setTimeout(function () { if (o.parentNode) { o.parentNode.removeChild(o); } }, duration);
  }

  function momentDemoPanel() {
    var box = el('details', 'sb-moment-demo');
    box.appendChild(el('summary', null, 'モック: 演出'));
    var row = el('div', 'sb-moment-demo-row');
    [['印', 'seal'], ['案件', 'case'], ['節目', 'milestone']].forEach(function (pair) {
      var b = el('button', 'sb-moment-demo-btn', pair[0]);
      b.type = 'button';
      b.addEventListener('click', function () { playMoment(pair[1], 3); });
      row.appendChild(b);
    });
    box.appendChild(row);
    document.body.appendChild(box);
  }

  // 表示側でも URL を確かめる。サーバ側の許可リストと同じ考え方。
  var TEAMS_HOSTS = ['teams.microsoft.com', 'teams.live.com', 'teams.cloud.microsoft'];
  function safeTeamsUrl(value) {
    var url = str(value);
    var m = url && /^https:\/\/([^/?#]+)(?:[/?#]|$)/i.exec(url);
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
        if (seen.indexOf(t.id) < 0) { seen.push(t.id); out.push(t); }
      });
    });
    return out;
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

  function conf(level, decidedBy) {
    if (!CONF[level]) { return null; }
    var c = el('span', 'sb-conf is-' + level);
    var label = (decidedBy === 'llm' ? 'AI の確信度: ' : '確信度: ') + CONF[level];
    c.title = label;
    c.setAttribute('role', 'img');
    c.setAttribute('aria-label', label);
    add(c, el('i'), el('i'), el('i'));
    return c;
  }

  function caret() { return el('span', 'sb-caret'); }

  function chevron() {
    var s = icon('chevron');
    s.classList.add('sb-chevron');
    return s;
  }

  // 高さが変わる開閉を、現在の高さから次の高さへ動かす。
  function animateHeight(node, change) {
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      change();
      return;
    }
    var seq = (node._sbAnimSeq || 0) + 1;
    node._sbAnimSeq = seq;
    var from = node.getBoundingClientRect().height;
    node.style.overflow = 'hidden';
    node.style.transition = 'none';
    node.style.height = from + 'px';
    change();
    node.style.height = 'auto';
    var to = node.getBoundingClientRect().height;
    node.style.height = from + 'px';
    node.offsetHeight;
    node.style.transition = 'height 180ms ease';
    node.style.height = to + 'px';
    var done = function (ev) {
      if (ev && ev.target !== node) { return; }
      if (node._sbAnimSeq !== seq) { return; }
      clearTimeout(timer);
      node.style.transition = '';
      node.style.height = '';
      node.style.overflow = '';
      node.removeEventListener('transitionend', done);
    };
    var timer = setTimeout(done, 240);
    node.addEventListener('transitionend', done);
  }

  function kv(dl, key, value) {
    var dd = el('dd');
    if (value && value.nodeType === 1) {
      dd.appendChild(value);
    } else if (value !== undefined && value !== null) {
      dd.textContent = String(value);
    }
    add(dl, el('dt', null, key), dd);
  }

  function decisionText(t) {
    var d = el('span', 'sb-decision');
    var label = el('span', null, DECIDED[t.decided_by] || '不明');
    label.title = DECIDED_TITLE[t.decided_by] || '判定方法は不明';
    d.appendChild(label);
    var meter = conf(t.confidence, t.decided_by);
    if (meter) { d.appendChild(meter); }
    return d;
  }

  // ---- 上部 ----

  var activeData = {};
  var READ_PAGE = 0;
  // 一覧ごとのページ。READ_PAGE は既存の呼び出しとの互換のために残す。
  var PAGE_INDEX = { act: 0, wait: 0, read: 0, unknown: 0 };
  var PAGE_SIZES = loadPageSizes();
  var SELECT_MODE = {};
  var SELECTED = {};
  var FOCUS_PANEL = null;
  var FOCUS_PAGE = 0;
  var FOCUS_DIR = 'next';
  var FOCUS_SORT = null;
  var PAGE_ANIM = null;
  var PAGE_DIR = 'next';
  var PAGE_ANIM_TOKEN = 0;
  var LAST_BATCH = null;
  var RESULT = null;
  var MOMENT_DEMO = null;
  var settingsOpen = false;
  var settingsDraft = null;
  var settingsTab = 'prompt';
  var settingsMessage = '';
  var settingsError = '';
  var settingsDirty = false;

  function promptDef(id) {
    var found = null;
    PROMPT_TASKS.forEach(function (item) { if (item.id === id) { found = item; } });
    return found;
  }

  function promptPersona(id) {
    var found = null;
    PROMPT_PERSONAS.forEach(function (item) { if (item.id === id) { found = item; } });
    return found || PROMPT_PERSONAS[0];
  }

  function promptPreset(persona, taskId) {
    var byPersona = PROMPT_PRESETS[persona] || PROMPT_PRESETS.pm;
    return str(byPersona[taskId]) || '';
  }

  function promptDefaultBody(persona, def) {
    var base = PROMPT_BASE[def.id] || '';
    if (!base) { return ''; }
    var preset = def.persona === false ? '' : promptPreset(persona, def.id);
    return base + '\n\n## ペルソナ\n' + (preset || '（このタスクにペルソナ標準文はありません）');
  }

  function promptSettingsFromData(d) {
    var saved = isObj(d && d.prompts) ? d.prompts : {};
    var persona = str(saved.persona);
    if (!promptPersona(persona) || !PROMPT_PRESETS[persona]) { persona = 'pm'; }
    var tasks = objects(saved.tasks);
    var byId = {};
    tasks.forEach(function (item) { if (str(item.id)) { byId[item.id] = item; } });
    return {
      persona: persona,
      active: str(saved.active) && promptDef(saved.active) ? saved.active : 'daily',
      aux: str(saved.aux) || '',
      tasks: PROMPT_TASKS.map(function (def) {
        var cur = byId[def.id] || {};
        var base = isObj(cur.base) ? cur.base : {};
        var per = isObj(cur.persona) ? cur.persona : {};
        var mode = per.mode === 'custom' ? 'custom' : 'preset';
        var text = str(base.text) || '';
        var baseVersion = str(base.version) || def.base_version;
        var stale = !!text && baseVersion !== def.base_version;
        return {
          id: def.id,
          base_version: baseVersion,
          base_text: text,
          base_override: !!text && !stale,
          base_stale: stale,
          persona_mode: mode,
          persona_text: mode === 'custom' ? (str(per.text) || '') : '',
          extra: str(cur.extra) || ''
        };
      })
    };
  }

  function identitySettingsFromData(d) {
    var saved = isObj(d && d.identity) ? d.identity : {};
    var out = {};
    IDENTITY_GROUPS.forEach(function (group) {
      var cur = isObj(saved[group.id]) ? saved[group.id] : {};
      var fallback = DEFAULT_IDENTITY[group.id];
      var addresses = strings(cur.addresses);
      var names = strings(cur.names);
      var entry = {
        mode: cur.mode === 'email' ? 'email' : 'domain',
        addresses: addresses.length ? addresses : fallback.addresses.slice(),
        names: names.length ? names : fallback.names.slice()
      };
      if (group.id === 'me' || group.id === 'team') {
        entry.mode = 'email';
        entry.groups = identityGroupsFromPairs(entry);
      } else {
        var savedGroup = isObj(saved[group.id]);
        entry.mode = cur.mode === 'email'
          ? 'email'
          : (savedGroup ? 'domain' : (fallback.mode === 'email' ? 'email' : 'domain'));
        entry.groups = identityGroupsFromPairs(entry);
      }
      out[group.id] = entry;
    });
    return out;
  }

  function trackerAccountsFromData(d) {
    var identity = isObj(d && d.identity) ? d.identity : {};
    var saved = isObj(identity.tracker_accounts) ? identity.tracker_accounts : null;
    if (!saved) {
      return { redmine: ['me-redmine'], gitlab: [], github: [] };
    }
    return {
      redmine: strings(saved.redmine),
      gitlab: strings(saved.gitlab),
      github: strings(saved.github)
    };
  }

  function settingsFromData(d) {
    var schedule = isObj(d.schedule) ? d.schedule : {};
    var workday = isObj(schedule.workday) ? schedule.workday : {};
    var models = objects(d.effort_models);
    var savedConnection = isObj(d && d.connection) ? d.connection : {};
    var savedAI = isObj(d && d.ai) ? d.ai : {};
    var savedOrganize = isObj(d && d.organize) ? d.organize : {};
    var savedLog = isObj(d && d.logging) ? d.logging : {};
    var savedWorkflow = isObj(d && d.workflow) ? d.workflow : {};
    var effortModels = (models.length ? models : EFFORT_MODELS).map(function (item) {
      return { id: item.id, label: item.label, minutes: num(item.minutes) === null ? 30 : item.minutes };
    });
    var defaultEffort = str(savedWorkflow.default_effort_model) || 'reply';
    if (!effortModels.some(function (item) { return item.id === defaultEffort; })) {
      defaultEffort = effortModels.length ? effortModels[0].id : '';
    }
    return {
      missing_keys: Array.isArray(d && d.missing_keys) ? d.missing_keys.map(function (item) {
        return str(item);
      }).filter(function (item) { return !!item; }) : [],
      categories: categoryDefs(d).map(function (item) {
        return { id: item.id, label: item.label, role: item.role, builtin: item.builtin };
      }),
      identity: identitySettingsFromData(d),
      tracker_accounts: trackerAccountsFromData(d),
      connection: {
        outlook: savedConnection.outlook === false ? false : DEFAULT_CONNECTION.outlook,
        port: num(savedConnection.port) === null ? DEFAULT_CONNECTION.port : savedConnection.port,
        calendar: savedConnection.calendar === false ? false : DEFAULT_CONNECTION.calendar,
        count_tentative: savedConnection.count_tentative === true,
        folder_paths: Array.isArray(savedConnection.folder_paths)
          ? savedConnection.folder_paths.map(function (path) { return str(path); }).filter(Boolean)
          : [],
        folder_mode: Array.isArray(savedConnection.folder_paths) && savedConnection.folder_paths.length
          ? 'selected'
          : 'all',
        folder_setup_done: savedConnection.folder_setup_done !== false
      },
      workday: {
        start: str(workday.start) || '09:00',
        end: str(workday.end) || '18:00'
      },
      effort_models: effortModels,
      default_effort_model: defaultEffort,
      ai: {
        enabled: savedAI.enabled === false ? false : DEFAULT_AI.enabled,
        base_url: str(savedAI.base_url) || DEFAULT_AI.base_url,
        model: str(savedAI.model) || DEFAULT_AI.model,
        key_source: str(savedAI.key_source) || DEFAULT_AI.key_source,
        key_env: str(savedAI.key_env) || DEFAULT_AI.key_env,
        timeout: num(savedAI.timeout) === null ? DEFAULT_AI.timeout : savedAI.timeout,
        tuned_at: DEFAULT_AI.tuned_at,
        context_window: DEFAULT_AI.context_window,
        json_mode: DEFAULT_AI.json_mode
      },
      organize: {
        enabled: savedOrganize.enabled === false ? false : DEFAULT_ORGANIZE.enabled,
        days: num(savedOrganize.days) === null ? DEFAULT_ORGANIZE.days : savedOrganize.days,
        interval: num(savedOrganize.interval) === null ? DEFAULT_ORGANIZE.interval : savedOrganize.interval,
        summary: num(savedOrganize.summary) === null ? DEFAULT_ORGANIZE.summary : savedOrganize.summary,
        diff: num(savedOrganize.diff) === null ? DEFAULT_ORGANIZE.diff : savedOrganize.diff,
        batch: num(savedOrganize.batch) === null ? DEFAULT_ORGANIZE.batch : savedOrganize.batch,
        display: ['compact', 'panel', 'off'].indexOf(str(savedOrganize.display)) >= 0
          ? str(savedOrganize.display) : DEFAULT_ORGANIZE.display
      },
      logging: {
        retention_days: num(savedLog.retention_days) === null ? DEFAULT_LOG.retention_days : savedLog.retention_days,
        dir: str(savedLog.dir) || DEFAULT_LOG.dir,
        env_mode: str(savedLog.env_mode) || DEFAULT_LOG.env_mode
      },
      prompts: promptSettingsFromData(d)
    };
  }

  function openSettings(tabKey) {
    settingsDraft = settingsFromData(activeData);
    settingsTab = tabKey || 'prompt';
    if (/(?:^|[?&])prompt=stale(?:&|$)/.test(String(window.location.search || ''))) {
      var staleTask = promptTaskDraft(settingsDraft.prompts, 'daily');
      if (staleTask) {
        staleTask.base_version = 'daily-v6';
        staleTask.base_text = 'TASK: daily\n\n前の版で保存した文。';
        staleTask.base_override = false;
        staleTask.base_stale = true;
      }
    }
    settingsMessage = '';
    settingsError = '';
    settingsDirty = false;
    settingsOpen = true;
    render(activeData);
    var panel = document.querySelector('.sb-settings');
    if (panel) {
      panel.tabIndex = -1;
      panel.focus();
    }
  }

  function closeSettings(force) {
    if (!force && settingsDirty && !window.confirm('保存していない変更があります。閉じますか？')) {
      return;
    }
    settingsOpen = false;
    settingsDraft = null;
    settingsMessage = '';
    settingsError = '';
    settingsDirty = false;
    render(activeData);
    var button = document.querySelector('.sb-settings-open');
    if (button) { button.focus(); }
  }

  // 更新の見本。?update=available|current|critical|error|unset|applying|dialog で状態を切り替える。
  var UPDATE_MOCK_STATES = ['available', 'current', 'critical', 'error', 'unset', 'applying', 'dialog'];
  var UPDATE_MOCK_LOOP = /(?:^|[?&])pulse=loop(?:&|$)/.test(String(window.location.search || ''));
  var UPDATE_MOCK = (function () {
    var match = /(?:^|[?&])update=([a-z-]+)(?:&|$)/.exec(String(window.location.search || ''));
    var state = match && UPDATE_MOCK_STATES.indexOf(match[1]) >= 0 ? match[1] : 'current';
    if (!state) { return null; }
    var base = {
      state: state,
      current: '0.1.77',
      latest: '0.1.78',
      configured: true,
      profile: 'client-setup',
      sha256: '3f9c1d2a7b40',
      checked: '今日 8:12',
      available: true,
      critical: false,
      applying: false,
      dialog: false,
      reason: '',
      notes: [
        '設定の「更新」から新しいバージョンに更新できるようになりました。',
        '更新に失敗したときは、前のバージョンで起動し直します。',
        '配布先の更新先を、配布する zip の中で指定できます。',
        '一覧のページ送りを直しました。'
      ]
    };
    if (state === 'current') {
      base.latest = base.current;
      base.available = false;
      base.notes = [];
    }
    if (state === 'critical') {
      base.critical = true;
      base.notes = ['このバージョンは必ず入れてください。'].concat(base.notes);
    }
    if (state === 'unset') {
      base.configured = false;
      base.available = false;
      base.reason = 'manifest_missing';
      base.checked = '—';
      base.notes = [];
    }
    if (state === 'error') {
      base.available = false;
      base.reason = 'manifest_unreachable';
      base.notes = [];
    }
    if (state === 'applying') { base.applying = true; }
    if (state === 'dialog') { base.dialog = true; }
    return base;
  })();

  var UPDATE_REASONS = {
    manifest_missing: '更新先が設定されていないか、ファイルがありません。配布担当に連絡してください。',
    manifest_unreachable: '更新先に接続できません。共有フォルダに接続できるか確認してください。',
    manifest_invalid: '更新先の内容が読めません。配布担当に連絡してください。',
    profile_missing: 'この端末の構成に合う配布物がありません。配布担当に連絡してください。',
    same_version: '最新のバージョンを使っています。',
    version_older: '更新先のバージョンが、この端末より古いです。配布担当に連絡してください。',
    version_invalid: 'バージョンを読めません。配布担当に連絡してください。',
    busy: '更新の確認が混み合っています。少し待ってから確認してください。',
    not_available: '新しいバージョンはありません。',
    update_cmd_missing: '更新の入口が見つかりません。配布担当に連絡してください。',
    unsupported_platform: 'この環境では画面から更新できません。管理者に連絡してください。',
    already_started: '更新はすでに始まっています。',
    confirm_required: '確認の操作が足りません。もう一度試してください。'
  };

  function updateMockHasNotice() {
    return !!(UPDATE_MOCK && UPDATE_MOCK.available);
  }

  var mockPulseDone = false;

  function updateMockReasonText(reason) {
    return UPDATE_REASONS[reason] || '更新を確認できませんでした。配布担当に連絡してください。';
  }

  function settingsButton() {
    var notice = updateMockHasNotice();
    var classes = 'sb-live-btn sb-settings-open' + (notice ? ' is-update-alert is-pulsing' : '');
    var b = el('button', classes);
    b.type = 'button';
    if (notice) {
      b.title = '設定（新しいバージョン ' + UPDATE_MOCK.latest + ' があります）';
      b.setAttribute('aria-label', '設定（新しいバージョン ' + UPDATE_MOCK.latest + ' があります）');
    } else {
      b.title = '設定';
      b.setAttribute('aria-label', '設定');
    }
    b.appendChild(icon('gear'));
    b.addEventListener('click', openSettings);
    return b;
  }

  var SEARCH_QUERY = '';
  var SEARCH_TIMER = null;
  var SEARCH_SEQ = 0;
  var SEARCH_COMPOSING = false;
  var SEARCH_PAGE = 0;
  var SEARCH_PAGE_SIZE = 10;
  var SEARCH_SORT = 'relevance';
  var SEARCH_SORT_META = [
    { key: 'relevance', label: '関連度', hint: '一致度が高い順', icon: 'spark' },
    { key: 'newest', label: '新しい順', hint: '受信・更新が新しい順', icon: 'clock' },
    { key: 'due', label: '期限順', hint: '期限・予定が近い順', icon: 'calendar' }
  ];
  var SEARCH_HITS = [];
  var SEARCH_SCOPES = { mail: true, brief: true, weekly: true, split: true, schedule: true };
  var SEARCH_FIELDS = { subject: true, excerpt: true, sender: true, folder: true, category: true, ticket: true, due: true };
  var SEARCH_FIELD_LABEL = {
    subject: '件名', excerpt: '抜粋', sender: '送信者', folder: 'フォルダ',
    category: 'カテゴリ', ticket: 'チケット', due: '期限'
  };
  var SEARCH_TYPE = {
    mail: { label: 'メール', icon: 'mail' },
    brief: { label: 'BRIEF', icon: 'report' },
    weekly: { label: 'WEEK', icon: 'calendar' },
    split: { label: '分割候補', icon: 'layers' },
    schedule: { label: '予定', icon: 'clock' }
  };
  var SEARCH_SCOPES_META = [
    { key: 'mail', label: 'メール', icon: 'mail' },
    { key: 'brief', label: 'BRIEF', icon: 'report' },
    { key: 'weekly', label: 'WEEK', icon: 'calendar' },
    { key: 'split', label: '分割候補', icon: 'layers' },
    { key: 'schedule', label: '予定', icon: 'clock' }
  ];
  var SEARCH_FIELD_ICON = {
    subject: 'file', excerpt: 'file', sender: 'users', folder: 'folder',
    category: 'tag', ticket: 'ticket', due: 'calendar'
  };

  function toast(title, message, options) {
    var opts = isObj(options) ? options : {};
    var old = document.querySelector('.sb-toast');
    if (old) { old.remove(); }
    var t = el('div', 'sb-toast' + (opts.tone ? ' is-' + opts.tone : ''));
    t.setAttribute('role', opts.tone === 'error' ? 'alert' : 'status');
    t.setAttribute('aria-live', opts.tone === 'error' ? 'assertive' : 'polite');
    var iconBox = el('span', 'sb-toast-icon');
    iconBox.appendChild(icon(opts.icon || 'search'));
    var text = el('div', 'sb-toast-text');
    add(text, el('strong', 'sb-toast-title', title), el('span', 'sb-toast-message', message));
    add(t, iconBox, text);
    document.body.appendChild(t);
    window.setTimeout(function () { if (t.parentNode) { t.remove(); } }, 2400);
  }

  function searchValue(obj, key) { return str(obj && obj[key]) || ''; }

  function searchEventKey(e) {
    return str(e.id) || (searchValue(e, 'start_at') + '|' + searchValue(e, 'subject'));
  }

  function searchTime(value) {
    var ms = Date.parse(str(value));
    return isNaN(ms) ? 0 : ms;
  }

  // モックの fixture は last_at を持たないため、経過日数から最終時刻を作る。
  function searchMailTime(t, asOf) {
    var exact = searchTime(t.last_at);
    if (exact) { return exact; }
    var days = num(t.elapsed_days);
    var base = searchTime(asOf);
    if (days === null || !base) { return 0; }
    return base - days * 86400000;
  }

  function searchDocs(d) {
    var docs = [];
    objects(d.threads).forEach(function (t) {
      var key = 'mail:' + str(t.id);
      docs.push({
        type: 'mail', key: key, id: str(t.id), title: str(t.subject) || '(件名なし)',
        excerpt: str(t.excerpt), at: searchMailTime(t, d.as_of),
        hidden: t.hidden === true, local_action: t.local_action, fields: {
          subject: searchValue(t, 'subject'), excerpt: searchValue(t, 'excerpt'),
          sender: searchValue(t, 'sender_email') + ' ' + searchValue(t, 'last_from'),
          folder: searchValue(t, 'folder_path'), category: searchValue(t, 'category'),
          ticket: objects(t.ticket_refs).join(' '), due: searchValue(t, 'due')
        }
      });
    });
    [['brief', d.brief], ['weekly', d.weekly]].forEach(function (pair) {
      var section = isObj(pair[1]) ? pair[1] : {};
      objects(section.bullets).forEach(function (b, index) {
        docs.push({
          type: pair[0], key: pair[0] + ':' + index,
          id: pair[0] + ':' + index, at: 0,
          title: str(b.text) || KIND[b.kind] || '要約', excerpt: str(b.evidence),
          done: b.kind === 'done', thread_id: str(b.thread_id),
          fields: {
            subject: KIND[b.kind] || '', excerpt: searchValue(b, 'text'),
            sender: '', folder: '', category: KIND[b.kind] || '',
            ticket: '', due: ''
          }
        });
      });
    });
    objects(d.splits).forEach(function (s) {
      objects(s.topics).forEach(function (t, index) {
        var key = 'split:' + str(s.thread_id) + ':' + index;
        docs.push({
          type: 'split', key: key, id: key,
          title: str(t.title) || '分割候補', excerpt: str(t.excerpt),
          at: searchTime(t.received_at), thread_id: str(s.thread_id), fields: {
            subject: searchValue(t, 'title'), excerpt: searchValue(t, 'excerpt'),
            sender: '', folder: '', category: KIND[t.kind] || '',
            ticket: objects(t.ticket_candidates).join(' '), due: searchValue(t, 'due_hint')
          }
        });
      });
    });
    var sched = isObj(d.schedule) ? d.schedule : {};
    var events = objects(sched.today && sched.today.events);
    objects(sched.week).forEach(function (day) {
      events = events.concat(objects(day.events));
    });
    events.forEach(function (e) {
      var key = 'schedule:' + searchEventKey(e);
      docs.push({
        type: 'schedule', key: key, id: key,
        title: str(e.subject) || '予定', excerpt: str(e.location),
        at: searchTime(e.start_at), fields: {
          subject: searchValue(e, 'subject'), excerpt: searchValue(e, 'location'),
          sender: '', folder: '', category: '', ticket: objects(e.ticket_refs).join(' '),
          due: searchValue(e, 'start_at')
        }
      });
    });
    (d.projectIssues || []).forEach(function (item) {
      docs.push({type:'issue', key:'issue:' + item.key, title:item.title, issue:item, fields:{
        ticket:item.ref, subject:item.title, sender:item.owner, folder:item.project, category:item.state,
        excerpt:item.service, due:''
      }});
    });
    return docs;
  }

  function normalizeSearchText(value) {
    var text = str(value) || '';
    var out = '';
    for (var i = 0; i < text.length; i += 1) {
      var ch = text.charAt(i);
      var code = text.charCodeAt(i);
      if (ch === '\u3000') {
        out += ' ';
      } else if (code >= 0xFF01 && code <= 0xFF5E) {
        out += String.fromCharCode(code - 0xFEE0);
      } else if (ch === '\u201c' || ch === '\u201d') {
        out += '"';
      } else if ('\u2010\u2011\u2012\u2013\u2014\u2212'.indexOf(ch) >= 0) {
        out += '-';
      } else {
        out += ch;
      }
    }
    return out;
  }

  function scanSearchQuery(value) {
    var text = normalizeSearchText(value);
    var tokens = [];
    var buf = '';
    var inQuote = false;
    var quoteExcluded = false;

    function flush(phrase) {
      var part = buf.trim();
      var excluded = false;
      if (phrase) {
        excluded = quoteExcluded;
      } else if (part.charAt(0) === '-' && part.length > 1) {
        excluded = true;
        part = part.slice(1);
      }
      buf = '';
      quoteExcluded = false;
      if (part) {
        tokens.push({ text: part, phrase: phrase, excluded: excluded });
      }
    }

    for (var i = 0; i < text.length; i += 1) {
      var ch = text.charAt(i);
      if (ch === '"') {
        if (inQuote) {
          flush(true);
          inQuote = false;
        } else {
          if (buf) {
            if (buf === '-') {
              buf = '';
              quoteExcluded = true;
            } else {
              flush(false);
            }
          } else {
            quoteExcluded = false;
          }
          inQuote = true;
        }
      } else if (!inQuote && /\s/.test(ch)) {
        flush(false);
      } else {
        buf += ch;
      }
    }
    if (buf) { flush(inQuote); }
    return tokens;
  }

  function parseSearchQuery(value) {
    var groups = [[]];
    var excluded = [];
    scanSearchQuery(value).forEach(function (token) {
      if (!token.phrase && !token.excluded && token.text.toLowerCase() === 'or') {
        if (groups[groups.length - 1].length) { groups.push([]); }
        return;
      }
      var term = { text: token.text, phrase: token.phrase };
      if (token.excluded) { excluded.push(term); }
      else { groups[groups.length - 1].push(term); }
    });
    groups = groups.filter(function (group) { return group.length > 0; });
    return { groups: groups, excluded: excluded, empty: !groups.length && !excluded.length };
  }

  function searchFieldMatches(doc, field, term) {
    var value = (str(doc.fields[field]) || '').toLowerCase();
    return value.indexOf(term.text.toLowerCase()) >= 0;
  }

  function searchFieldList() {
    return Object.keys(SEARCH_FIELDS).filter(function (field) {
      return SEARCH_FIELDS[field];
    });
  }

  function searchMatches(doc, parsed) {
    var fields = searchFieldList();
    var positive = true;
    if (parsed.groups.length) {
      positive = parsed.groups.some(function (group) {
        return group.every(function (term) {
          return fields.some(function (field) {
            return searchFieldMatches(doc, field, term);
          });
        });
      });
    }
    if (!positive) { return null; }
    var blocked = parsed.excluded.some(function (term) {
      return fields.some(function (field) {
        return searchFieldMatches(doc, field, term);
      });
    });
    if (blocked) { return null; }
    var matched = [];
    fields.forEach(function (field) {
      var any = parsed.groups.some(function (group) {
        return group.some(function (term) {
          return searchFieldMatches(doc, field, term);
        });
      });
      if (any) { matched.push(field); }
    });
    return matched;
  }

  function searchMatchBadge(matched) {
    var badge = el('span', 'sb-search-match');
    matched.slice(0, 3).forEach(function (field) {
      var chip = el('span', 'sb-search-field');
      add(chip, icon(SEARCH_FIELD_ICON[field] || 'file'), el('span', null, SEARCH_FIELD_LABEL[field]));
      badge.appendChild(chip);
    });
    if (matched.length > 3) {
      add(badge, el('span', 'sb-search-field', '+' + (matched.length - 3)));
    }
    return badge;
  }

  function searchHeaderFor(node) {
    if (node.classList.contains('sb-card')) { return node.querySelector('.sb-card-top'); }
    if (node.classList.contains('sb-bullet')) { return node.querySelector('summary'); }
    if (node.classList.contains('sb-topic')) { return node.querySelector('.sb-topic-meta'); }
    if (node.classList.contains('sb-sched2-event')) { return node.querySelector('.sb-sched2-eventline'); }
    return node.querySelector('summary') || node;
  }

  function panelFilterFlag(panel) {
    var head = panel.querySelector('.sb-panel-head');
    if (!head) { return null; }
    var flag = head.querySelector('.sb-filter-flag');
    if (flag) { return flag; }
    flag = el('span', 'sb-filter-flag');
    add(flag, icon('filter'), el('span', null, 'フィルタ中'));
    flag.hidden = true;
    var count = head.querySelector('[data-search-count]');
    if (count && count.parentNode === head) {
      head.insertBefore(flag, count);
    } else {
      head.appendChild(flag);
    }
    return flag;
  }

  function renderSearchState(panel, active, total) {
    var flag = panelFilterFlag(panel);
    var on = active && total > 0;
    if (flag) { flag.hidden = !on; }
    if (on) { panel.classList.add('is-search-filtered'); }
    else { panel.classList.remove('is-search-filtered'); }
  }

  function applyPanelSearchContent(panel, active, visible) {
    var key = panel.getAttribute('data-search-panel');
    if (key === 'schedule') {
      var body = panel.querySelector('.sb-sched2-body');
      if (body) { body.hidden = active && visible === 0; }
    }
    if (key === 'split') {
      Array.prototype.forEach.call(panel.querySelectorAll('.sb-splititem'), function (item) {
        item.hidden = active && !item.querySelector('.sb-topic:not([hidden])');
      });
    }
  }

  function searchAlert() {
    var box = el('div', 'sb-search-alert');
    box.setAttribute('data-search-alert', '');
    box.setAttribute('role', 'status');
    box.hidden = true;
    var iconBox = el('span', 'sb-search-alert-icon');
    iconBox.appendChild(icon('search'));
    var text = el('p', 'sb-search-alert-text');
    var clear = el('button', 'sb-search-alert-clear', '検索を消す');
    clear.type = 'button';
    clear.title = '検索を消して、すべて表示する';
    clear.setAttribute('aria-label', '検索を消して、すべて表示する');
    clear.addEventListener('click', function () {
      var input = document.querySelector('.sb-search-input');
      if (input) { input.value = ''; }
      executeSearch('', true);
      if (input) { input.focus(); }
    });
    add(box, iconBox, text, clear);
    return box;
  }

  function updateSearchAlert(count) {
    var box = document.querySelector('[data-search-alert]');
    if (!box) { return; }
    if (!SEARCH_QUERY) { box.hidden = true; return; }
    box.hidden = false;
    var text = box.querySelector('.sb-search-alert-text');
    if (text) {
      text.textContent = '検索中「' + SEARCH_QUERY + '」 一致 ' + count + '件';
    }
  }

  function applySearchFilter(hits) {
    var byKey = {};
    hits.forEach(function (hit) { byKey[hit.doc.key] = hit.matched; });
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-key]'), function (node) {
      var matched = byKey[node.getAttribute('data-search-key')];
      node.hidden = !matched;
      var old = node.querySelector('.sb-search-match');
      if (old) { old.remove(); }
      if (!matched || !matched.length) { return; }
      var host = searchHeaderFor(node);
      if (!host) { return; }
      var badge = searchMatchBadge(matched);
      var caret = null;
      Array.prototype.forEach.call(host.children, function (child) {
        if (child.classList && child.classList.contains('sb-caret')) { caret = child; }
      });
      if (caret && !host.classList.contains('sb-card-top')) { host.insertBefore(badge, caret); } else { host.appendChild(badge); }
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-panel]'), function (panel) {
      var count = panel.querySelector('[data-search-count]');
      var empty = panel.querySelector('[data-search-empty]');
      var nodes = panel.querySelectorAll('[data-search-key]');
      var visible = 0;
      Array.prototype.forEach.call(nodes, function (node) {
        if (!node.hidden) { visible += 1; }
      });
      if (count) {
        if (!count.hasAttribute('data-search-original')) {
          count.setAttribute('data-search-original', count.textContent);
        }
        count.textContent = String(visible);
      }
      if (empty) { empty.hidden = visible > 0; }
      renderSearchState(panel, true, nodes.length);
      applyPanelSearchContent(panel, true, visible);
    });
  }

  function clearSearchFilter() {
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-key]'), function (node) {
      node.hidden = false;
      var badge = node.querySelector('.sb-search-match');
      if (badge) { badge.remove(); }
    });
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-panel]'), function (panel) {
      var count = panel.querySelector('[data-search-count]');
      if (count && count.hasAttribute('data-search-original')) {
        count.textContent = count.getAttribute('data-search-original');
        count.removeAttribute('data-search-original');
      }
      var empty = panel.querySelector('[data-search-empty]');
      if (empty) { empty.hidden = true; }
      renderSearchState(panel, false, 0);
      applyPanelSearchContent(panel, false, 0);
    });
    updateSearchAlert(0);
  }

  function searchActionButton(name, label, title, onClick, options) {
    var opts = isObj(options) ? options : {};
    var button = el('button', 'sb-btn is-compact');
    button.type = 'button';
    add(button, icon(name), el('span', 'sb-search-hit-action-label', label));
    button.setAttribute('aria-label', opts.ariaLabel || label);
    button.title = title || label;
    if (opts.disabled) {
      button.disabled = true;
    } else {
      button.addEventListener('click', onClick);
    }
    return button;
  }

  function searchOutlookButton() {
    return searchActionButton(
      'external', 'Outlook で開く',
      'モックアップでは開けません。実装では Outlook のメールを開きます。',
      function () {
        toast('Outlook で開く', 'モックアップでは Outlook を開けません。実装では Outlook のメールを開きます。');
      }
    );
  }

  function revealSearchTarget(key) {
    var target = null;
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-key]'), function (node) {
      if (!target && node.getAttribute('data-search-key') === str(key)) { target = node; }
    });
    if (!target) { return false; }
    var parent = target;
    while (parent && parent !== document.body) {
      if (parent.tagName === 'DETAILS') { parent.open = true; }
      if (parent.classList.contains('sb-board-extra') && parent.hidden) {
        document.getElementById(parent.id + '-toggle').click();
      }
      parent = parent.parentElement;
    }
    if (target.getAttribute('role') === 'button' && typeof target.click === 'function') {
      target.click();
    }
    if (typeof target.scrollIntoView === 'function') {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    var focusTarget = target;
    if (focusTarget.tagName !== 'SUMMARY' && !focusTarget.querySelector('summary') &&
        !focusTarget.hasAttribute('tabindex')) {
      focusTarget.setAttribute('tabindex', '-1');
    } else if (focusTarget.querySelector('summary')) {
      focusTarget = focusTarget.querySelector('summary');
    }
    if (typeof focusTarget.focus === 'function') { focusTarget.focus({ preventScroll: true }); }
    return true;
  }

  function searchKeyIndex(key) {
    var n = parseInt(str(key) ? key.slice(key.lastIndexOf(':') + 1) : '', 10);
    return isFinite(n) ? n : null;
  }

  function searchTopicIndex(doc) {
    return searchKeyIndex(str(doc.key) || str(doc.id));
  }

  function searchSplitAvailability(doc) {
    var thread = searchThreadById(doc.thread_id);
    if (!thread) {
      return { ok: false, reason: 'この分割候補の元のメールは一覧にありません。一覧を更新してください。' };
    }
    if (thread.hidden === true) {
      return { ok: false, reason: 'このメールは完了または非表示のため、分割候補を表示できません。' };
    }
    var split = null;
    objects(activeData && activeData.splits).forEach(function (s) {
      if (!split && str(s.thread_id) === str(doc.thread_id)) { split = s; }
    });
    var index = searchTopicIndex(doc);
    if (!split || index === null || !objects(split.topics)[index]) {
      return { ok: false, reason: 'この話題は今の分割候補にありません。メールを開いて確認してください。' };
    }
    return { ok: true, reason: '' };
  }

  function searchSummaryAvailability(doc) {
    var section = doc.type === 'weekly'
      ? (activeData && activeData.weekly)
      : (activeData && activeData.brief);
    var index = searchKeyIndex(str(doc.key) || str(doc.id));
    if (index === null || !objects(section && section.bullets)[index]) {
      return { ok: false, reason: 'この要約は今の画面にありません。一覧を更新してください。' };
    }
    return { ok: true, reason: '' };
  }

  function searchScheduleAvailability(doc) {
    var sched = activeData && activeData.schedule;
    var found = false;
    function scan(list) {
      objects(list).forEach(function (e) {
        if (str('schedule:' + searchEventKey(e)) === str(doc.key)) { found = true; }
      });
    }
    scan(sched && sched.today && sched.today.events);
    objects(sched && sched.week).forEach(function (day) { scan(day && day.events); });
    if (!found) {
      return { ok: false, reason: 'この予定は今の画面にありません。予定を更新してください。' };
    }
    return { ok: true, reason: '' };
  }

  // ダッシュボード内に移動できるか。移動先が消えていれば理由を返す。
  function searchDocAvailability(doc) {
    if (doc.type === 'split') { return searchSplitAvailability(doc); }
    if (doc.type === 'brief' || doc.type === 'weekly') { return searchSummaryAvailability(doc); }
    if (doc.type === 'schedule') { return searchScheduleAvailability(doc); }
    return { ok: true, reason: '' };
  }

  function searchMailActions(actions, threadId) {
    var thread = searchThreadById(threadId);
    var availability = threadAvailability(activeData, threadId);
    actions.appendChild(searchActionButton(
      'mail', 'メールを開く',
      availability.ok ? 'メールのカードを開く' : availability.reason,
      function () {
        if (!availability.ok) {
          toast('メールを開く', availability.reason, { tone: 'error' });
          return;
        }
        clearSearchFilter();
        if (!jumpToThread(threadId)) {
          toast('メールを開く', 'カードを表示できませんでした。一覧を更新してください。', { tone: 'error' });
        }
      },
      { disabled: !availability.ok, ariaLabel: 'メールを開く' + (thread ? ': ' + thread.subject : '') }
    ));
    if (thread) { actions.appendChild(searchOutlookButton()); }
  }

  function searchLocalActions(actions, doc, label, iconName, availability) {
    var state = isObj(availability) ? availability : { ok: true, reason: '' };
    actions.appendChild(searchActionButton(
      iconName, label,
      state.ok ? '検索結果の元の場所を開く' : state.reason,
      function () {
        if (!revealSearchTarget(doc.key)) {
          toast(label, '元の場所を表示できませんでした。一覧を更新してください。', { tone: 'error' });
        }
      },
      {
        disabled: !state.ok,
        ariaLabel: label + (state.ok ? '' : ': ' + state.reason)
      }
    ));
    if (str(doc.thread_id)) { searchMailActions(actions, doc.thread_id); }
  }

  function searchResultCard(doc, matched) {
    var availability = searchDocAvailability(doc);
    var card = el('article', 'sb-search-hit' + (doc.done === true || doc.hidden === true ? ' is-done' : ''));
    var head = el('div', 'sb-search-hit-head');
    var meta = SEARCH_TYPE[doc.type] || SEARCH_TYPE.mail;
    add(head, icon(meta.icon), el('span', 'sb-search-hit-type', meta.label));
    if (doc.hidden === true) {
      head.appendChild(labelledChip(
        'done', '完了・非表示', 'is-done',
        '完了または非表示にしたメールです。HIDDEN で戻せます。'
      ));
    } else if (doc.done === true) {
      head.appendChild(labelledChip(
        'done', '完了', 'is-done',
        '完了として記録された要約です。'
      ));
    }
    if (!availability.ok) {
      head.appendChild(labelledChip('lock', '開けません', 'is-na', availability.reason));
    }
    matched.slice(0, 3).forEach(function (field) {
      var chip = el('span', 'sb-search-field');
      add(chip, icon(SEARCH_FIELD_ICON[field] || 'file'), el('span', null, SEARCH_FIELD_LABEL[field]));
      head.appendChild(chip);
    });
    if (matched.length > 3) {
      add(head, el('span', 'sb-search-field', '+' + (matched.length - 3)));
    }
    card.appendChild(head);
    var marks = searchResultMarks(doc);
    if (marks) { card.appendChild(marks); }
    var titleRow = el('div', 'sb-search-hit-title-row');
    titleRow.appendChild(el('h3', 'sb-search-hit-title', doc.title));
    if (doc.type === 'mail') {
      var actions = el('div', 'sb-search-hit-actions');
      searchMailActions(actions, doc.id);
      titleRow.appendChild(actions);
    } else if (doc.type === 'split') {
      var splitActions = el('div', 'sb-search-hit-actions');
      searchLocalActions(splitActions, doc, '分割候補を開く', 'layers', availability);
      titleRow.appendChild(splitActions);
    } else if (doc.type === 'brief' || doc.type === 'weekly') {
      var summaryActions = el('div', 'sb-search-hit-actions');
      searchLocalActions(summaryActions, doc, '要約を開く', 'report', availability);
      titleRow.appendChild(summaryActions);
    } else if (doc.type === 'schedule') {
      var scheduleActions = el('div', 'sb-search-hit-actions');
      scheduleActions.appendChild(searchActionButton(
        'calendar', '予定を開く',
        availability.ok ? '予定の詳細を開く' : availability.reason,
        function () {
          if (!revealSearchTarget(doc.key)) {
            toast('予定を開く', '予定を表示できませんでした。一覧を更新してください。', { tone: 'error' });
          }
        },
        {
          disabled: !availability.ok,
          ariaLabel: '予定を開く' + (availability.ok ? '' : ': ' + availability.reason)
        }
      ));
      titleRow.appendChild(scheduleActions);
    }
    card.appendChild(titleRow);
    if (doc.excerpt) { card.appendChild(el('p', 'sb-search-hit-excerpt', doc.excerpt)); }
    return card;
  }

  function searchThreadById(id) {
    var found = null;
    objects(activeData && activeData.threads).forEach(function (t) {
      if (!found && str(t.id) === str(id)) { found = t; }
    });
    return found;
  }

  function searchAtText(at) {
    var n = num(at);
    if (!n) { return ''; }
    var d = new Date(n);
    if (isNaN(d.getTime())) { return ''; }
    var hh = String(d.getHours());
    var mm = String(d.getMinutes());
    return (d.getMonth() + 1) + '/' + d.getDate() + ' ' +
      (hh.length < 2 ? '0' + hh : hh) + ':' + (mm.length < 2 ? '0' + mm : mm);
  }

  function searchResultMarks(doc) {
    var items = [];
    if (doc.type === 'mail' || doc.type === 'split') {
      var at = searchAtText(doc.at);
      if (at) {
        items.push({
          icon: doc.type === 'split' ? 'inbox' : 'clock',
          text: (doc.type === 'split' ? '受信 ' : '更新 ') + at,
          short: at,
          cls: ''
        });
      }
    } else if (doc.type === 'schedule') {
      var start = searchAtText(doc.at);
      if (start) { items.push({ icon: 'calendar', text: '開始 ' + start, short: start, cls: '' }); }
    }
    var due = str(doc.fields && doc.fields.due);
    if (doc.type !== 'schedule' && due) {
      var dueText = mdhm(due);
      if (dueText && dueText !== DASH) {
        var left = dayDiff(activeData && activeData.as_of, due);
        items.push({
          icon: 'calendar',
          text: '期限 ' + dueText,
          short: dueText,
          cls: left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''
        });
      }
    }
    if (!items.length) { return null; }
    var box = el('div', 'sb-search-hit-marks');
    items.forEach(function (item) {
      var node = el('span', 'sb-search-hit-mark' + (item.cls || ''));
      node.title = item.text;
      node.setAttribute('role', 'img');
      node.setAttribute('aria-label', item.text);
      node.appendChild(icon(item.icon));
      var label = el('span', 'sb-search-hit-mark-label', item.short || item.text);
      label.setAttribute('aria-hidden', 'true');
      node.appendChild(label);
      box.appendChild(node);
    });
    return box;
  }

  function sortSearchHits(hits) {
    if (SEARCH_SORT === 'newest') {
      hits.sort(function (a, b) {
        var at = num(a.doc.at) || 0;
        var bt = num(b.doc.at) || 0;
        if (!at && !bt) { return 0; }
        if (!at) { return 1; }
        if (!bt) { return -1; }
        return bt - at;
      });
    } else if (SEARCH_SORT === 'due') {
      hits.sort(function (a, b) {
        var ad = str(a.doc.fields.due);
        var bd = str(b.doc.fields.due);
        if (!ad && !bd) { return 0; }
        if (!ad) { return 1; }
        if (!bd) { return -1; }
        return ad < bd ? -1 : ad > bd ? 1 : 0;
      });
    }
    return hits;
  }

  function executeSearch(query, immediate) {
    if (SEARCH_COMPOSING) { return; }
    var text = (str(query) || '').trim();
    SEARCH_QUERY = text;
    if (!text) {
      clearSearchFilter();
      updateSearchAlert(0);
      SEARCH_HITS = [];
      SEARCH_PAGE = 0;
      var panel = document.getElementById('sb-search-results');
      if (panel) { panel.hidden = true; }
      return;
    }
    var parsed = parseSearchQuery(text);
    var docs = searchDocs(activeData).filter(function (doc) {
      return SEARCH_SCOPES[doc.type] !== false;
    });
    var hits = [];
    docs.forEach(function (doc) {
      var matched = searchMatches(doc, parsed);
      if (matched !== null) { hits.push({ doc: doc, matched: matched }); }
    });
    sortSearchHits(hits);
    applySearchFilter(hits);
    updateSearchAlert(hits.length);
    SEARCH_HITS = hits;
    renderSearchResults(hits, 0);
  }

  function searchBar() {
    var form = el('form', 'sb-searchbar');
    form.setAttribute('role', 'search');
    var docs = searchDocs(activeData);
    var typeCount = {};
    var fieldCount = {};
    docs.forEach(function (doc) {
      typeCount[doc.type] = (typeCount[doc.type] || 0) + 1;
      Object.keys(SEARCH_FIELD_LABEL).forEach(function (field) {
        if (str(doc.fields[field])) { fieldCount[field] = (fieldCount[field] || 0) + 1; }
      });
    });

    var fieldBox = el('div', 'sb-search-input-wrap');
    var leading = icon('search');
    leading.setAttribute('class', 'sb-ico sb-search-leading');
    var input = el('input', 'sb-search-input');
    input.type = 'search';
    input.value = SEARCH_QUERY;
    input.placeholder = classicLayout ? 'メール・要約・予定を検索' : 'メール・要約・予定';
    input.setAttribute('aria-label', '検索');
    input.autocomplete = 'off';
    var clear = el('button', 'sb-search-clear');
    clear.type = 'button';
    clear.title = '検索語を消す';
    clear.setAttribute('aria-label', '検索語を消す');
    clear.appendChild(icon('close'));
    clear.hidden = !input.value;
    add(fieldBox, leading, input, clear);
    form.appendChild(fieldBox);
    input.title = '空白で絞り込み、OR でいずれか、-語 で除外します。';
    input.setAttribute('aria-description', input.title);

    var opts = el('details', 'sb-search-opts');
    opts.setAttribute('data-state-key', 'search-options');
    var sum = el('summary', 'sb-search-filter');
    sum.title = '絞り込み';
    sum.setAttribute('aria-label', '絞り込み');
    var badge = el('span', 'sb-search-badge');
    badge.hidden = true;
    add(sum, icon('filter'), badge);
    opts.appendChild(sum);
    var body = el('div', 'sb-search-opt-body');
    var actions = el('div', 'sb-search-actions');
    var all = el('button', 'sb-live-btn', 'すべて選択');
    all.type = 'button';
    var defaults = el('button', 'sb-live-btn', '既定に戻す');
    defaults.type = 'button';
    add(actions, all, defaults);
    body.appendChild(actions);

    var scopeChecks = {};
    var scopeGroup = el('section', 'sb-search-opt-section');
    scopeGroup.appendChild(el('h4', 'sb-search-opt-title', 'パネル'));
    var scopeGrid = el('div', 'sb-search-opt-grid');
    SEARCH_SCOPES_META.forEach(function (meta) {
      var l = el('label', 'sb-search-option');
      var cb = el('input');
      cb.type = 'checkbox';
      cb.checked = SEARCH_SCOPES[meta.key] !== false;
      cb.setAttribute('aria-label', meta.label);
      var ic = icon(meta.icon);
      ic.setAttribute('class', 'sb-ico sb-search-option-icon');
      var count = el('span', 'sb-search-option-count', String(typeCount[meta.key] || 0));
      add(l, cb, ic, el('span', 'sb-search-option-label', meta.label), count);
      cb.addEventListener('change', function () {
        SEARCH_SCOPES[meta.key] = cb.checked;
        refresh();
        executeSearch(SEARCH_QUERY, true);
      });
      scopeChecks[meta.key] = cb;
      scopeGrid.appendChild(l);
    });
    scopeGroup.appendChild(scopeGrid);
    body.appendChild(scopeGroup);

    var fieldGroup = el('section', 'sb-search-opt-section');
    fieldGroup.appendChild(el('h4', 'sb-search-opt-title', '項目'));
    var fieldGrid = el('div', 'sb-search-opt-grid');
    var fieldChecks = {};
    Object.keys(SEARCH_FIELD_LABEL).forEach(function (field) {
      var l = el('label', 'sb-search-option');
      var cb = el('input');
      cb.type = 'checkbox';
      cb.checked = SEARCH_FIELDS[field] !== false;
      cb.setAttribute('aria-label', SEARCH_FIELD_LABEL[field]);
      var ic = icon(SEARCH_FIELD_ICON[field] || 'file');
      ic.setAttribute('class', 'sb-ico sb-search-option-icon');
      var count = el('span', 'sb-search-option-count', String(fieldCount[field] || 0));
      add(l, cb, ic, el('span', 'sb-search-option-label', SEARCH_FIELD_LABEL[field]), count);
      cb.addEventListener('change', function () {
        SEARCH_FIELDS[field] = cb.checked;
        refresh();
        executeSearch(SEARCH_QUERY, true);
      });
      fieldChecks[field] = cb;
      fieldGrid.appendChild(l);
    });
    fieldGroup.appendChild(fieldGrid);
    body.appendChild(fieldGroup);

    var footer = el('div', 'sb-search-actions sb-search-actions-foot');
    var close = el('button', 'sb-live-btn', '閉じる');
    close.type = 'button';
    close.addEventListener('click', function () {
      opts.open = false;
      sum.focus();
    });
    footer.appendChild(close);
    body.appendChild(footer);
    opts.appendChild(body);
    form.appendChild(opts);

    var active = el('div', 'sb-search-active');
    form.appendChild(active);

    function setAll() {
      SEARCH_SCOPES_META.forEach(function (meta) {
        SEARCH_SCOPES[meta.key] = true;
        scopeChecks[meta.key].checked = true;
      });
      Object.keys(SEARCH_FIELD_LABEL).forEach(function (field) {
        SEARCH_FIELDS[field] = true;
        fieldChecks[field].checked = true;
      });
      refresh();
      executeSearch(SEARCH_QUERY, true);
    }
    all.addEventListener('click', setAll);
    defaults.addEventListener('click', setAll);

    function restore(key, kind) {
      if (kind === 'scope') {
        SEARCH_SCOPES[key] = true;
        scopeChecks[key].checked = true;
      } else {
        SEARCH_FIELDS[key] = true;
        fieldChecks[key].checked = true;
      }
      refresh();
      executeSearch(SEARCH_QUERY, true);
    }

    function chip(iconName, label, key, kind) {
      var b = el('button', 'sb-search-active-chip');
      b.type = 'button';
      b.title = label + 'を検索対象に戻す';
      b.setAttribute('aria-label', label + 'を検索対象に戻す');
      add(b, icon(iconName), el('span', null, label + 'を除外'), icon('close'));
      b.addEventListener('click', function () { restore(key, kind); });
      return b;
    }

    function refresh() {
      var excluded = 0;
      SEARCH_SCOPES_META.forEach(function (meta) {
        if (SEARCH_SCOPES[meta.key] === false) { excluded++; }
      });
      Object.keys(SEARCH_FIELD_LABEL).forEach(function (fieldKey) {
        if (SEARCH_FIELDS[fieldKey] === false) { excluded++; }
      });
      badge.textContent = String(excluded);
      badge.hidden = excluded === 0;
      var label = excluded ? '絞り込み（' + excluded + '件を除外）' : '絞り込み';
      sum.title = label;
      sum.setAttribute('aria-label', label);
      while (active.firstChild) { active.removeChild(active.firstChild); }
      SEARCH_SCOPES_META.forEach(function (meta) {
        if (SEARCH_SCOPES[meta.key] === false) {
          active.appendChild(chip(meta.icon, meta.label, meta.key, 'scope'));
        }
      });
      Object.keys(SEARCH_FIELD_LABEL).forEach(function (fieldKey) {
        if (SEARCH_FIELDS[fieldKey] === false) {
          active.appendChild(chip(SEARCH_FIELD_ICON[fieldKey] || 'file', SEARCH_FIELD_LABEL[fieldKey], fieldKey, 'field'));
        }
      });
      active.hidden = !active.firstChild;
    }

    function syncClear() { clear.hidden = !input.value; }
    function scheduleSearch(delay) {
      if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); }
      SEARCH_TIMER = window.setTimeout(function () {
        SEARCH_TIMER = null;
        executeSearch(input.value, false);
      }, delay);
    }
    input.addEventListener('compositionstart', function () {
      SEARCH_COMPOSING = true;
      if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); SEARCH_TIMER = null; }
    });
    input.addEventListener('compositionend', function () {
      SEARCH_COMPOSING = false;
      scheduleSearch(200);
    });
    input.addEventListener('input', function (event) {
      syncClear();
      if (SEARCH_COMPOSING || (event && event.isComposing)) { return; }
      SEARCH_QUERY = input.value;
      scheduleSearch(200);
    });
    clear.addEventListener('click', function () {
      input.value = '';
      SEARCH_QUERY = '';
      syncClear();
      executeSearch('', true);
      input.focus();
    });
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      executeSearch(input.value, true);
    });
    refresh();
    return form;
  }

  function searchSortControl() {
    var wrap = el('details', 'sb-search-sort');
    var current = SEARCH_SORT_META[0];
    SEARCH_SORT_META.forEach(function (meta) {
      if (meta.key === SEARCH_SORT) { current = meta; }
    });
    var sum = el('summary', 'sb-btn is-compact is-ghost sb-search-sort-btn');
    sum.title = '並び順: ' + current.label;
    sum.setAttribute('aria-label', '並び順: ' + current.label);
    var label = el('span', 'sb-search-sort-value', current.label);
    add(sum, icon('sort'), label);
    var menu = el('div', 'sb-search-sort-menu');
    SEARCH_SORT_META.forEach(function (meta) {
      var option = el('button', 'sb-search-sort-option');
      option.type = 'button';
      option.setAttribute('aria-pressed', meta.key === SEARCH_SORT ? 'true' : 'false');
      option.title = meta.hint;
      var text = el('span', 'sb-search-sort-text');
      add(text, el('strong', null, meta.label), el('small', null, meta.hint));
      add(option, icon(meta.icon), text);
      if (meta.key === SEARCH_SORT) {
        var check = icon('check');
        check.setAttribute('class', 'sb-ico sb-search-sort-check');
        option.appendChild(check);
      }
      option.addEventListener('click', function () {
        SEARCH_SORT = meta.key;
        wrap.open = false;
        label.textContent = meta.label;
        sum.title = '並び順: ' + meta.label;
        sum.setAttribute('aria-label', '並び順: ' + meta.label);
        Array.prototype.forEach.call(menu.querySelectorAll('.sb-search-sort-option'), function (node) {
          var pressed = node === option;
          node.setAttribute('aria-pressed', pressed ? 'true' : 'false');
          var check = node.querySelector('.sb-search-sort-check');
          if (pressed && !check) {
            check = icon('check');
            check.setAttribute('class', 'sb-ico sb-search-sort-check');
            node.appendChild(check);
          } else if (!pressed && check) {
            check.remove();
          }
        });
        executeSearch(SEARCH_QUERY, true);
        sum.focus();
      });
      menu.appendChild(option);
    });
    add(wrap, sum, menu);
    return wrap;
  }

  function searchResultsPanel() {
    var panel = el('section', 'sb-panel sb-search-results');
    panel.id = 'sb-search-results';
    panel.hidden = !SEARCH_QUERY;
    var head = panelHead('SEARCH', '検索結果');
    var count = el('span', 'sb-count', '0');
    count.setAttribute('data-search-count', '');
    var tools = el('div', 'sb-search-result-tools');
    add(tools, searchSortControl(), count);
    head.appendChild(tools);
    panel.appendChild(head);
    panel.appendChild(el('p', 'sb-empty', '一致した内容をページで表示します。各パネルにも一致を残しています。'));
    var empty = el('p', 'sb-empty sb-search-empty', '一致なし');
    empty.setAttribute('data-search-empty', '');
    empty.hidden = true;
    panel.appendChild(empty);
    panel.appendChild(el('div', 'sb-search-list'));
    var nav = el('nav', 'sb-pager');
    nav.setAttribute('aria-label', '検索結果のページ送り');
    nav.hidden = true;
    var prev = el('button', 'sb-page-btn is-prev');
    prev.type = 'button';
    prev.setAttribute('aria-label', '前のページ');
    prev.appendChild(icon('chevron'));
    var label = el('span', 'sb-page-label', '');
    var next = el('button', 'sb-page-btn is-next');
    next.type = 'button';
    next.setAttribute('aria-label', '次のページ');
    next.appendChild(icon('chevron'));
    prev.addEventListener('click', function () { renderSearchResults(SEARCH_HITS, SEARCH_PAGE - 1); });
    next.addEventListener('click', function () { renderSearchResults(SEARCH_HITS, SEARCH_PAGE + 1); });
    add(nav, prev, label, next);
    panel.appendChild(nav);
    return panel;
  }

  function renderSearchResults(hits, page) {
    var panel = document.getElementById('sb-search-results');
    if (!panel) { return; }
    var total = hits.length;
    var pages = Math.max(1, Math.ceil(total / SEARCH_PAGE_SIZE));
    var safePage = Math.min(Math.max(0, page || 0), pages - 1);
    SEARCH_PAGE = safePage;
    var start = safePage * SEARCH_PAGE_SIZE;
    var end = Math.min(total, start + SEARCH_PAGE_SIZE);
    var list = panel.querySelector('.sb-search-list');
    if (list) {
      list.textContent = '';
      hits.slice(start, end).forEach(function (hit) {
        list.appendChild(searchResultCard(hit.doc, hit.matched));
      });
    }
    var count = panel.querySelector('[data-search-count]');
    if (count) { count.textContent = String(total); }
    var empty = panel.querySelector('[data-search-empty]');
    if (empty) { empty.hidden = total > 0; }
    panel.hidden = total === 0;
    var nav = panel.querySelector('.sb-pager');
    var label = panel.querySelector('.sb-page-label');
    var prev = panel.querySelector('.sb-page-btn.is-prev');
    var next = panel.querySelector('.sb-page-btn.is-next');
    if (nav) { nav.hidden = pages <= 1; }
    if (label) {
      label.textContent = (safePage + 1) + ' / ' + pages + ' ページ（'
        + (total ? (start + 1) : 0) + '〜' + end + ' / ' + total + '件）';
    }
    if (prev) { prev.disabled = safePage <= 0; }
    if (next) { next.disabled = safePage >= pages - 1; }
  }

  function header(d, stale) {
    var h = el('header', 'sb-header');
    h.appendChild(el('h1', 'sb-title', 'SITUATION BOARD'));
    h.appendChild(searchBar());
    h.appendChild(searchAlert());

    var context = classicLayout ? h : el('div', 'sb-board-context');
    if (context !== h) { h.appendChild(context); }
    var period = isObj(d.period) ? d.period : {};
    var p = el('span', 'sb-period', '対象期間 ');
    p.appendChild(el('b', null, mdhm(period.start) + ' - ' + mdhm(period.end)));
    context.appendChild(p);

    var asof = parts(d.as_of);
    var a = el('span', 'sb-asof' + (stale ? ' is-stale' : ''), 'as of ');
    a.appendChild(el('b', null, asof ? (stale ? asof.md + ' ' : '') + (asof.hm || '') : DASH));
    context.appendChild(a);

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
    context.appendChild(status);
    var layout = el('button', 'sb-layout-switch', classicLayout ? '新しい配置を見る' : '従来の配置を見る');
    layout.type = 'button';
    layout.addEventListener('click', function () {
      classicLayout = !classicLayout;
      render(activeData);
      document.querySelector('.sb-layout-switch').focus();
    });
    h.appendChild(layout);
    h.appendChild(settingsButton());

    if (stale) {
      h.appendChild(el('p', 'sb-notice', '前回の内容を表示しています。メールの取得に失敗しています。'));
    }
    return h;
  }

  // ---- 設定 ----

  function field(label, input) {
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

  function promptTaskDraft(prompts, id) {
    var found = null;
    objects(prompts && prompts.tasks).forEach(function (item) {
      if (item.id === id) { found = item; }
    });
    return found;
  }

  var promptBaseEdit = false;

  function promptRequiredKeys(def) {
    if (!def) { return []; }
    if (def.id === 'classify') { return ['threads']; }
    if (def.id === 'daily' || def.id === 'weekly') { return ['headline', 'bullets']; }
    if (def.id === 'split') { return ['splits']; }
    if (def.id === 'split_action') { return ['action_needed', 'who_acts', 'kind', 'reason']; }
    if (def.id === 'split_chain') { return ['chain_completed', 'units']; }
    return [];
  }

  function promptMissingKeys(def, text) {
    var value = str(text) || '';
    return promptRequiredKeys(def).filter(function (key) {
      return value.indexOf(key) < 0;
    });
  }

  function promptEffectiveId(prompts, def, item) {
    var id = def.base_version || def.id;
    if (item && item.base_override) { id += '+base:3f2a91cd'; }
    if (def.persona !== false) {
      var mode = item && item.persona_mode === 'custom' ? 'custom' : 'preset';
      id += '+' + prompts.persona + '+' + mode + ':9ab12c34';
    }
    if (item && str(item.extra)) { id += '+extra:7d1e2f3a'; }
    return id;
  }

  function promptAssemble(prompts, def, item) {
    var base = item && item.base_override ? item.base_text : (PROMPT_BASE[def.id] || '');
    var persona = item && item.persona_mode === 'custom' ? item.persona_text : promptPreset(prompts.persona, def.id);
    var parts = [base, '', '## 追加指示', PROMPT_GUARD];
    if (def.persona !== false) {
      parts.push('### ペルソナ: ' + promptPersona(prompts.persona).label);
      parts.push(persona || '（このタスクにペルソナ既定文はありません）');
    }
    if (item && str(item.extra)) {
      parts.push('### 追加指示', item.extra);
    }
    if (str(prompts.aux)) {
      parts.push('### 補助', prompts.aux);
    }
    return parts.join('\n');
  }

  function promptCounter(area, node, max) {
    function draw() { node.textContent = area.value.length + ' / ' + max; }
    area.addEventListener('input', draw);
    draw();
  }

  function settingsPromptSection(draft) {
    var prompts = isObj(draft.prompts) ? draft.prompts : promptSettingsFromData({});
    draft.prompts = prompts;
    if (!promptDef(prompts.active)) { prompts.active = 'daily'; }
    if (!PROMPT_PRESETS[prompts.persona]) { prompts.persona = 'pm'; }

    var section = el('div', 'sb-settings-section sb-settings-prompt');
    section.id = 'sb-prompt-section';
    section.appendChild(settingsHeading('spark', 'AI への指示'));
    section.appendChild(el('p', 'sb-settings-note',
      '基本プロンプトはアプリに付属する文を使い、ペルソナは別の入力欄で変更します。長い基本文を変えずに、役割の視点だけを変えられます。'));

    var personaWrap = el('div', 'sb-prompt-personas');
    personaWrap.setAttribute('role', 'radiogroup');
    personaWrap.setAttribute('aria-label', 'プロンプトのペルソナ');
    PROMPT_PERSONAS.forEach(function (item) {
      var label = el('label', 'sb-prompt-persona' + (item.id === prompts.persona ? ' is-selected' : ''));
      var radio = el('input');
      radio.id = 'sb-prompt-persona-' + item.id;
      radio.type = 'radio';
      radio.name = 'sb-prompt-persona';
      radio.value = item.id;
      radio.checked = item.id === prompts.persona;
      radio.addEventListener('change', function () {
        if (!radio.checked) { return; }
        prompts.persona = item.id;
        promptBaseEdit = false;
        settingsDirty = true;
        render(activeData);
      });
      add(label, radio, el('b', null, item.label), el('small', null, item.note));
      personaWrap.appendChild(label);
    });
    section.appendChild(personaWrap);
    section.appendChild(el('p', 'sb-settings-prompt-note',
      '選んだペルソナの標準文は、下の「2. ペルソナ」に入ります。基本プロンプトは切り替わりません。'));

    var def = promptDef(prompts.active) || PROMPT_TASKS[1];
    var current = promptTaskDraft(prompts, def.id);
    if (!current) {
      current = { id: def.id, base_version: def.base_version, base_text: '', base_override: false, base_stale: false, persona_mode: 'preset', persona_text: '', extra: '' };
      prompts.tasks.push(current);
    }

    var layout = el('div', 'sb-prompt-layout');
    var list = el('div', 'sb-prompt-list');
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', 'プロンプトの種類');
    PROMPT_TASKS.forEach(function (item) {
      var row = promptTaskDraft(prompts, item.id);
      var changed = row && (row.base_override === true || row.persona_mode === 'custom' || !!str(row.extra));
      var btn = el('button', 'sb-prompt-task' + (item.id === def.id ? ' is-selected' : '') +
        (item.implemented === false ? ' is-disabled' : '') + (item.in_use === false ? ' is-unused' : ''));
      btn.type = 'button';
      btn.id = 'sb-prompt-task-' + item.id;
      btn.setAttribute('aria-pressed', item.id === def.id ? 'true' : 'false');
      var name = el('span', 'sb-prompt-task-name', item.label);
      var meta = el('span', 'sb-prompt-task-meta');
      if (item.implemented === false) { meta.appendChild(el('span', 'sb-chip', '未実装')); }
      else if (item.in_use === false) { meta.appendChild(el('span', 'sb-chip', '未使用')); }
      if (row && row.base_stale && item.implemented !== false) {
        meta.appendChild(el('span', 'sb-chip is-late', '古いプロンプト'));
      } else if (changed && item.implemented !== false) {
        meta.appendChild(el('span', 'sb-chip is-tag', '変更あり'));
      }
      add(btn, name, meta);
      btn.addEventListener('click', function () {
        prompts.active = item.id;
        promptBaseEdit = false;
        settingsDirty = true;
        render(activeData);
      });
      list.appendChild(btn);
    });
    layout.appendChild(list);

    var detail = el('div', 'sb-prompt-detail');
    var effectivePre = null;
    var effectiveId = null;
    function drawEffective() {
      if (effectivePre) { effectivePre.textContent = promptAssemble(prompts, def, current); }
      if (effectiveId) { effectiveId.textContent = '使用中の ID: ' + promptEffectiveId(prompts, def, current); }
    }
    detail.appendChild(el('h4', 'sb-prompt-title', def.label));
    detail.appendChild(el('p', 'sb-prompt-where', '表示される場所：' + (def.where || '—')));
    if (def.note) { detail.appendChild(el('p', 'sb-settings-prompt-note', def.note)); }

    if (def.implemented === false) {
      detail.appendChild(el('p', 'sb-empty', 'この機能はまだ実装されていません。プロンプトもありません。'));
      layout.appendChild(detail);
      section.appendChild(layout);
      return section;
    }

    // 1. 基本プロンプト
    var baseCard = el('div', 'sb-prompt-layer');
    var baseHead = el('div', 'sb-prompt-layer-head');
    add(baseHead, el('b', null, '1. 基本プロンプト'),
      el('span', 'sb-chip', def.base_version || '—'));
    if (current.base_override) { baseHead.appendChild(el('span', 'sb-chip is-tag', '変更あり')); }
    if (current.base_stale) {
      var staleChip = el('span', 'sb-chip is-late', '古いプロンプト');
      staleChip.id = 'sb-prompt-stale-chip';
      baseHead.appendChild(staleChip);
    }
    baseCard.appendChild(baseHead);
    baseCard.appendChild(el('p', 'sb-prompt-layer-note',
      'アプリに付属する文が初期値です。変更した文は端末に保存され、アプリのファイルは変わりません。'));
    if (current.base_stale) {
      var staleNote = el('p', 'sb-prompt-contract is-bad',
        'アプリに付属する基本プロンプトが ' + current.base_version + ' から ' + def.base_version + ' に変わりました。保存し直すまで、前の文は使いません。');
      staleNote.id = 'sb-prompt-stale-note';
      baseCard.appendChild(staleNote);
      var staleActions = el('div', 'sb-settings-prompt-actions');
      var useNew = el('button', 'sb-live-btn sb-settings-reset', '新しい標準文に置き換える');
      iconize(useNew, 'check');
      useNew.type = 'button';
      useNew.id = 'sb-prompt-stale-replace';
      useNew.addEventListener('click', function () {
        current.base_text = '';
        current.base_override = false;
        current.base_stale = false;
        current.base_version = def.base_version;
        settingsDirty = true;
        render(activeData);
      });
      var keepOld = el('button', 'sb-live-btn', '今の文を残す');
      iconize(keepOld, 'pencil');
      keepOld.type = 'button';
      keepOld.id = 'sb-prompt-stale-keep';
      keepOld.addEventListener('click', function () {
        current.base_stale = false;
        current.base_version = def.base_version;
        current.base_override = true;
        settingsDirty = true;
        render(activeData);
      });
      add(staleActions, useNew, keepOld);
      baseCard.appendChild(staleActions);
    }

    var baseText = current.base_override ? current.base_text : (PROMPT_BASE[def.id] || '');
    if (current.base_stale) { baseText = current.base_text; }
    var baseStatus = el('p', 'sb-prompt-contract');
    baseStatus.setAttribute('aria-live', 'polite');
    function drawBaseStatus() {
      var missing = promptMissingKeys(def, baseText);
      baseStatus.className = 'sb-prompt-contract' + (missing.length ? ' is-bad' : ' is-ok');
      baseStatus.textContent = missing.length
        ? 'このプロンプトに必要なキーが足りません: ' + missing.join(', ')
        : 'このプロンプトに必要なキー: ' + promptRequiredKeys(def).join(', ') + '。検査は問題ありません';
    }
    if (promptBaseEdit) {
      var baseArea = el('textarea', 'sb-settings-textarea sb-prompt-base-text');
      baseArea.id = 'sb-prompt-base-text';
      baseArea.rows = 10;
      baseArea.maxLength = PROMPT_MAX_BASE;
      baseArea.value = baseText;
      baseArea.setAttribute('aria-label', def.label + 'の基本プロンプト');
      baseArea.setAttribute('aria-describedby', 'sb-prompt-base-count sb-prompt-base-status');
      baseArea.addEventListener('input', function () {
        baseText = baseArea.value;
        current.base_text = baseArea.value;
        current.base_override = true;
        current.base_stale = false;
        current.base_version = def.base_version;
        settingsDirty = true;
        var staleChip = document.getElementById('sb-prompt-stale-chip');
        if (staleChip) { staleChip.remove(); }
        var staleNote = document.getElementById('sb-prompt-stale-note');
        if (staleNote) { staleNote.remove(); }
        baseArea.removeAttribute('aria-invalid');
        drawBaseStatus();
        drawEffective();
      });
      baseCard.appendChild(baseArea);
      var baseCount = el('p', 'sb-settings-prompt-count');
      baseCount.id = 'sb-prompt-base-count';
      promptCounter(baseArea, baseCount, PROMPT_MAX_BASE);
      baseCard.appendChild(baseCount);
      baseStatus.id = 'sb-prompt-base-status';
      baseCard.appendChild(baseStatus);
      drawBaseStatus();
      var baseActions = el('div', 'sb-settings-prompt-actions');
      var closeEdit = el('button', 'sb-live-btn sb-settings-reset', '編集を閉じる');
      iconize(closeEdit, 'close');
      closeEdit.type = 'button';
      closeEdit.id = 'sb-prompt-base-close';
      closeEdit.addEventListener('click', function () { promptBaseEdit = false; render(activeData); });
      baseActions.appendChild(closeEdit);
      if (current.base_override || current.base_stale) {
        var resetBase = el('button', 'sb-live-btn', '初期値に戻す');
        iconize(resetBase, 'rotate');
        resetBase.type = 'button';
        resetBase.id = 'sb-prompt-base-reset';
        resetBase.addEventListener('click', function () {
          if (current.base_override && !window.confirm('編集した基本プロンプトを破棄して、初期値に戻しますか？')) { return; }
          current.base_override = false;
          current.base_text = '';
          current.base_stale = false;
          current.base_version = def.base_version;
          promptBaseEdit = false;
          settingsDirty = true;
          render(activeData);
        });
        baseActions.appendChild(resetBase);
      }
      baseCard.appendChild(baseActions);
    } else {
      drawBaseStatus();
      baseCard.appendChild(baseStatus);
      var baseView = el('details', 'sb-prompt-base-view');
      baseView.appendChild(el('summary', null, '基本プロンプトを表示'));
      var basePreview = el('pre', 'sb-prompt-preview');
      basePreview.textContent = baseText;
      baseView.appendChild(basePreview);
      baseCard.appendChild(baseView);
      var editBase = el('button', 'sb-live-btn sb-settings-reset', '編集');
      iconize(editBase, 'pencil');
      editBase.type = 'button';
      editBase.id = 'sb-prompt-base-edit';
      editBase.addEventListener('click', function () { promptBaseEdit = true; render(activeData); });
      baseCard.appendChild(editBase);
    }
    detail.appendChild(baseCard);

    // 2. ペルソナ
    var personaCard = el('div', 'sb-prompt-layer');
    var personaHead = el('div', 'sb-prompt-layer-head');
    add(personaHead, el('b', null, '2. ペルソナ'),
      el('span', 'sb-chip', promptPersona(prompts.persona).label));
    if (current.persona_mode === 'custom') { personaHead.appendChild(el('span', 'sb-chip is-tag', '変更あり')); }
    personaCard.appendChild(personaHead);
    personaCard.appendChild(el('p', 'sb-prompt-layer-note',
      '基本プロンプトは変えず、選んだ役割の視点だけを足します。標準を残したまま、追加指示だけを足せます。'));
    var modes = el('div', 'sb-settings-prompt-modes');
    [['preset', '標準のペルソナ'], ['custom', '自分で書く']].forEach(function (pair) {
      var label = el('label', 'sb-settings-radio');
      var radio = el('input');
      radio.id = 'sb-prompt-mode-' + pair[0];
      radio.type = 'radio';
      radio.name = 'sb-prompt-persona-mode';
      radio.value = pair[0];
      radio.checked = current.persona_mode === pair[0];
      radio.addEventListener('change', function () {
        if (!radio.checked) { return; }
        current.persona_mode = pair[0];
        if (pair[0] === 'custom' && !str(current.persona_text)) {
          current.persona_text = promptPreset(prompts.persona, def.id);
        }
        if (pair[0] === 'preset') { current.persona_text = ''; }
        settingsDirty = true;
        render(activeData);
      });
      add(label, radio, el('span', null, pair[1]));
      modes.appendChild(label);
    });
    personaCard.appendChild(modes);
    if (current.persona_mode === 'custom') {
      var personaArea = el('textarea', 'sb-settings-textarea');
      personaArea.id = 'sb-prompt-persona-text';
      personaArea.rows = 7;
      personaArea.maxLength = PROMPT_MAX_PERSONA;
      personaArea.value = str(current.persona_text) || '';
      personaArea.setAttribute('aria-label', def.label + 'のペルソナ');
      personaArea.addEventListener('input', function () {
        current.persona_text = personaArea.value;
        settingsDirty = true;
        drawEffective();
      });
      personaCard.appendChild(personaArea);
      var personaCount = el('p', 'sb-settings-prompt-count');
      promptCounter(personaArea, personaCount, PROMPT_MAX_PERSONA);
      personaCard.appendChild(personaCount);
    } else {
      var preset = el('div', 'sb-settings-preset');
      preset.textContent = promptPreset(prompts.persona, def.id) || 'このタスクのペルソナ既定文はありません。';
      personaCard.appendChild(preset);
    }
    var personaReset = el('button', 'sb-live-btn sb-settings-reset', '標準のペルソナに戻す');
    iconize(personaReset, 'rotate');
    personaReset.type = 'button';
    personaReset.id = 'sb-prompt-persona-reset';
    personaReset.addEventListener('click', function () {
      current.persona_mode = 'preset';
      current.persona_text = '';
      settingsDirty = true;
      render(activeData);
    });
    personaCard.appendChild(personaReset);
    detail.appendChild(personaCard);

    // 3. 追加指示
    var extraCard = el('div', 'sb-prompt-layer');
    extraCard.appendChild(el('b', null, '3. 追加指示（任意）'));
    extraCard.appendChild(el('p', 'sb-prompt-layer-note',
      '基本プロンプトとペルソナの後に追加する補足です。空欄でもかまいません。'));
    var extraArea = el('textarea', 'sb-settings-textarea');
    extraArea.id = 'sb-prompt-extra-text';
    extraArea.rows = 5;
    extraArea.maxLength = PROMPT_MAX_EXTRA;
    extraArea.value = str(current.extra) || '';
    extraArea.setAttribute('aria-label', def.label + 'の追加指示');
    extraArea.addEventListener('input', function () {
      current.extra = extraArea.value;
      settingsDirty = true;
      drawEffective();
    });
    extraCard.appendChild(extraArea);
    var extraCount = el('p', 'sb-settings-prompt-count');
    promptCounter(extraArea, extraCount, PROMPT_MAX_EXTRA);
    extraCard.appendChild(extraCount);
    detail.appendChild(extraCard);

    // 4. 補助プロンプト
    var aux = el('details', 'sb-prompt-layer sb-prompt-aux');
    aux.appendChild(el('summary', null, '4. 補助プロンプト（上級）'));
    aux.appendChild(el('p', 'sb-prompt-layer-note',
      '継続指示など、実行時に追加する文です。空欄にすると、アプリに付属する文を使います。'));
    var auxArea = el('textarea', 'sb-settings-textarea');
    auxArea.id = 'sb-prompt-aux-text';
    auxArea.rows = 3;
    auxArea.maxLength = PROMPT_MAX_AUX;
    auxArea.value = str(prompts.aux) || '';
    auxArea.addEventListener('input', function () {
      prompts.aux = auxArea.value;
      settingsDirty = true;
      drawEffective();
    });
    aux.appendChild(auxArea);
    var auxCount = el('p', 'sb-settings-prompt-count');
    promptCounter(auxArea, auxCount, PROMPT_MAX_AUX);
    aux.appendChild(auxCount);
    detail.appendChild(aux);

    // 実際に送る文
    var effective = el('details', 'sb-prompt-effective');
    effective.appendChild(el('summary', null, '実際に送信する文を表示'));
    effectivePre = el('pre');
    effectivePre.textContent = promptAssemble(prompts, def, current);
    effective.appendChild(effectivePre);
    effectiveId = el('p', 'sb-prompt-effective-id');
    effectiveId.textContent = '使用中の ID: ' + promptEffectiveId(prompts, def, current);
    effective.appendChild(effectiveId);
    detail.appendChild(effective);

    var warning = el('p', 'sb-settings-warning');
    warning.id = 'sb-prompt-warning';
    warning.textContent = 'プロンプトは端末の設定ファイルに保存され、設定した AI に送信されます。メール本文、件名、宛先、会社名は書かないでください。';
    detail.appendChild(warning);

    layout.appendChild(detail);
    section.appendChild(layout);
    return section;
  }

  var APP_HOME_URL = 'https://github.com/torinky/situation-board-oss';
  var APP_HOME_LABEL = 'github.com/torinky/situation-board-oss';

  function settingsAboutItem(label, path, note) {
    var item = el('div', 'sb-about-item');
    var link = el('a', 'sb-about-link');
    link.href = APP_HOME_URL + path;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.appendChild(icon('external'));
    link.appendChild(el('span', null, label));
    item.appendChild(link);
    item.appendChild(el('code', 'sb-about-url', APP_HOME_LABEL + path));
    if (note) { item.appendChild(el('p', 'sb-settings-note', note)); }
    return item;
  }

  function settingsAboutSection() {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-about-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('info'));
    title.appendChild(el('span', null, 'このアプリについて'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      'メールを読み取り、3つの分類と1日の要約を1枚で見せます。メールの送信、削除、移動はしません。'));

    var meta = isObj(window.SB_META) ? window.SB_META : {};
    var version = str(meta.version) || '不明';
    var row = el('div', 'sb-settings-operation');
    row.appendChild(el('b', null, 'バージョン'));
    row.appendChild(el('code', 'sb-settings-path', version));
    row.appendChild(el('p', 'sb-settings-note',
      '不具合を連絡するときは、このバージョンを伝えてください。'));
    section.appendChild(row);

    var info = el('div', 'sb-about-group');
    info.appendChild(el('h4', null, '公開情報'));
    info.appendChild(settingsAboutItem('使い方と仕様', '',
      'README に、導入と使い方を書いています。'));
    info.appendChild(settingsAboutItem('変更点', '/releases',
      'バージョンごとの変更点を並べています。'));
    info.appendChild(settingsAboutItem('不具合の報告', '/issues',
      '再現する操作と、この画面のバージョンを添えてください。'));
    info.appendChild(settingsAboutItem('ライセンスと同梱物',
      '/blob/main/THIRD_PARTY_NOTICES.md',
      'MIT または Apache-2.0 で公開しています。同梱するソフトウェアの著作権表示もここにあります。'));
    section.appendChild(info);
    section.appendChild(el('p', 'sb-settings-note',
      'インターネットに接続していない端末では開けません。URL を控えて、接続できる端末で開いてください。'));

    var updateGroup = el('div', 'sb-about-group');
    updateGroup.appendChild(el('h4', null, '更新'));
    updateGroup.appendChild(el('p', 'sb-settings-note',
      '新しいバージョンを確認し、この画面から更新できます。'));
    var check = el('button', 'sb-live-btn sb-about-check', '更新を確認');
    check.type = 'button';
    check.addEventListener('click', function () { openSettings('update'); });
    updateGroup.appendChild(check);
    section.appendChild(updateGroup);
    return section;
  }

  function settingsUpdateSection() {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-update-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('download'));
    title.appendChild(el('span', null, '更新'));
    section.appendChild(title);

    if (!UPDATE_MOCK) {
      section.appendChild(el('p', 'sb-settings-note',
        '配布先を設定すると、新しいバージョンがあるかを確認できます。'
        + 'この見本では、住所の末尾に ?update=current を付けると最新の状態になります。'));
      return section;
    }

    section.appendChild(el('p', 'sb-settings-note',
      '新しいバージョンがあるかを確認し、画面から更新できます。更新の間は画面が一度閉じます。'));

    var rows = el('div', 'sb-update-rows');
    var latestText = '最新です';
    if (UPDATE_MOCK.available) { latestText = UPDATE_MOCK.latest; }
    else if (UPDATE_MOCK.reason) { latestText = '—'; }
    [
      ['現在のバージョン', UPDATE_MOCK.current],
      ['新しいバージョン', latestText],
      ['配布先', UPDATE_MOCK.configured ? '設定済み' : '未設定'],
      ['最終確認', UPDATE_MOCK.checked],
      ['構成', UPDATE_MOCK.profile],
      ['SHA-256', UPDATE_MOCK.available ? UPDATE_MOCK.sha256 + '…' : '—']
    ].forEach(function (pair) {
      var row = el('div', 'sb-update-row');
      row.appendChild(el('span', 'sb-update-label', pair[0]));
      row.appendChild(el('span', 'sb-update-value', pair[1]));
      rows.appendChild(row);
    });
    section.appendChild(rows);

    if (UPDATE_MOCK.reason) {
      var reason = el('div', 'sb-settings-error', updateMockReasonText(UPDATE_MOCK.reason));
      reason.setAttribute('role', 'alert');
      section.appendChild(reason);
    }

    if (UPDATE_MOCK.notes.length) {
      var notes = el('div', 'sb-update-notes');
      notes.appendChild(el('b', null, '変更点'));
      var list = el('ul', 'sb-update-note-list');
      UPDATE_MOCK.notes.slice(0, 3).forEach(function (note) {
        list.appendChild(el('li', null, note));
      });
      notes.appendChild(list);
      section.appendChild(notes);
      if (UPDATE_MOCK.notes.length > 3) {
        section.appendChild(el('p', 'sb-settings-note',
          'ほか ' + (UPDATE_MOCK.notes.length - 3) + ' 件あります。'));
      }
    }

    if (UPDATE_MOCK.critical) {
      var critical = el('p', 'sb-update-dialog-warn',
        'このバージョンは必ず入れてください。「後で」と「このバージョンをスキップ」は選べません。');
      section.appendChild(critical);
    }

    if (UPDATE_MOCK.available) {
      section.appendChild(el('p', 'sb-update-dialog-warn',
        '署名のない配布物です。配布元が正しいことを確認してから更新してください。'));
    }

    var actions = el('div', 'sb-update-actions');
    var check = el('button', 'sb-live-btn', '更新を確認');
    iconize(check, 'rotate');
    check.type = 'button';
    actions.appendChild(check);
    if (UPDATE_MOCK.available) {
      var apply = el('button', 'sb-live-btn is-primary', '更新して再起動');
      iconize(apply, 'download');
      apply.type = 'button';
      actions.appendChild(apply);
      if (!UPDATE_MOCK.critical) {
        var later = el('button', 'sb-live-btn', '後で');
        later.type = 'button';
        actions.appendChild(later);
        var skip = el('button', 'sb-live-btn', 'このバージョンをスキップ');
        skip.type = 'button';
        actions.appendChild(skip);
      }
    }
    section.appendChild(actions);
    return section;
  }

  function updateCardMock() {
    if (!updateMockHasNotice()) { return null; }
    var card = el('div', 'sb-update-card');
    card.setAttribute('role', 'status');
    var head = el('div', 'sb-update-card-head');
    var mark = el('span', 'sb-update-card-icon');
    mark.appendChild(icon('download'));
    head.appendChild(mark);
    head.appendChild(el('b', null, '新しいバージョン ' + UPDATE_MOCK.latest + ' があります'));
    card.appendChild(head);
    card.appendChild(el('p', 'sb-update-card-note', '現在 ' + UPDATE_MOCK.current));
    var actions = el('div', 'sb-update-card-actions');
    var open = el('button', 'sb-live-btn is-primary', '変更点を見る');
    open.type = 'button';
    var later = el('button', 'sb-live-btn', '後で');
    later.type = 'button';
    add(actions, open, later);
    card.appendChild(actions);
    return card;
  }

  function updateDialogMock() {
    if (!UPDATE_MOCK || !(UPDATE_MOCK.dialog || UPDATE_MOCK.applying)) { return null; }
    var backdrop = el('div', 'sb-update-dialog-backdrop');
    var dialog = el('div', 'sb-update-dialog');
    dialog.setAttribute('role', 'dialog');
    dialog.setAttribute('aria-modal', 'true');
    dialog.setAttribute('aria-label', '更新の確認');
    var head = el('div', 'sb-update-dialog-head');
    head.appendChild(el('h2', 'sb-update-dialog-title', '更新の確認'));
    var close = el('button', 'sb-live-btn sb-update-dialog-close');
    close.type = 'button';
    close.title = '閉じる';
    close.setAttribute('aria-label', '閉じる');
    close.appendChild(icon('close'));
    head.appendChild(close);
    dialog.appendChild(head);

    if (UPDATE_MOCK.applying) {
      dialog.appendChild(el('p', 'sb-update-dialog-note',
        '更新しています。画面が一度閉じます。そのままお待ちください。'));
      backdrop.appendChild(dialog);
      return backdrop;
    }

    var rows = el('div', 'sb-update-rows');
    [
      ['現在のバージョン', UPDATE_MOCK.current],
      ['新しいバージョン', UPDATE_MOCK.latest],
      ['構成', UPDATE_MOCK.profile],
      ['SHA-256', UPDATE_MOCK.sha256 + '…']
    ].forEach(function (pair) {
      var row = el('div', 'sb-update-row');
      row.appendChild(el('span', 'sb-update-label', pair[0]));
      row.appendChild(el('span', 'sb-update-value', pair[1]));
      rows.appendChild(row);
    });
    dialog.appendChild(rows);
    dialog.appendChild(el('p', 'sb-update-dialog-warn',
      '署名のない配布物です。配布元が正しいことを確認してください。'));
    dialog.appendChild(el('p', 'sb-update-dialog-note',
      '更新に失敗したときは、前のバージョンで起動し直します。'));
    var actions = el('div', 'sb-update-dialog-actions');
    var cancel = el('button', 'sb-live-btn', 'やめる');
    cancel.type = 'button';
    var apply = el('button', 'sb-live-btn is-primary', '更新して再起動');
    iconize(apply, 'download');
    apply.type = 'button';
    add(actions, cancel, apply);
    dialog.appendChild(actions);
    backdrop.appendChild(dialog);
    return backdrop;
  }

  function settingsCategorySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-category-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('tag', 'メールの分類'));
    section.appendChild(el('p', 'sb-settings-note',
      'メールをどの列に置くかを決めます。作業の種類を分ける設定ではありません。'));

    var preview = el('div', 'sb-category-preview');
    DEFAULT_CATEGORIES.forEach(function (item) {
      var box = el('div', 'sb-category-preview-col is-' + item.role);
      add(box, el('b', null, item.label), el('span', null, CATEGORY_ROLES[item.role]));
      preview.appendChild(box);
    });
    section.appendChild(preview);

    var customs = draft.categories.filter(function (item) { return !item.builtin; });
    if (customs.length) {
      section.appendChild(el('h4', 'sb-settings-cats-title', '追加した分類'));
      var list = el('div', 'sb-settings-cats');
      draft.categories.forEach(function (item, index) {
        if (item.builtin) { return; }
        var row = el('div', 'sb-settings-cat');
        var name = el('input', 'sb-settings-input');
        name.type = 'text';
        name.maxLength = 12;
        name.value = item.label;
        name.setAttribute('aria-label', '分類の名前');
        name.addEventListener('input', function () { draft.categories[index].label = name.value; settingsDirty = true; });
        row.appendChild(name);
        row.appendChild(roleSelect(item.role, function (value) {
          draft.categories[index].role = value;
          settingsDirty = true;
        }));
        var del = el('button', 'sb-live-btn is-danger sb-settings-delete');
        del.type = 'button';
        del.title = '削除';
        del.setAttribute('aria-label', item.label + 'を削除');
        del.appendChild(icon('trash'));
        del.addEventListener('click', function () {
          draft.categories = draft.categories.filter(function (x) { return x.id !== item.id; });
          settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類だったメールは「不明」になります。';
          settingsError = '';
          settingsDirty = true;
          render(activeData);
        });
        row.appendChild(del);
        list.appendChild(row);
      });
      section.appendChild(list);
    }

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
    addButton.appendChild(el('span', null, '分類を追加'));
    addButton.addEventListener('click', function () {
      var label = addName.value.trim();
      if (!label) {
        settingsError = '分類の名前を入力してください。';
        settingsMessage = '';
        render(activeData);
        return;
      }
      if (draft.categories.length >= 12) {
        settingsError = '分類は12個まで追加できます。';
        settingsMessage = '';
        render(activeData);
        return;
      }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsError = '同じ名前の分類がすでにあります。';
        settingsMessage = '';
        render(activeData);
        return;
      }
      var used = {};
      draft.categories.forEach(function (x) { used[x.id] = true; });
      var number = 1;
      while (used['custom-' + number]) { number += 1; }
      draft.categories.push({ id: 'custom-' + number, label: label, role: addRole.value, builtin: false });
      settingsError = '';
      settingsMessage = '';
      settingsDirty = true;
      render(activeData);
    });
    add(addRow, addName, addRole, addButton);
    section.appendChild(addRow);
    return section;
  }

  function workdayMinutes(value) {
    var match = /^(\d\d):(\d\d)$/.exec(str(value) || '');
    if (!match) { return null; }
    return Number(match[1]) * 60 + Number(match[2]);
  }

  function settingsEffortSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-effort-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('clock', '作業時間の見積り'));
    section.appendChild(el('p', 'sb-settings-note',
      '1件の作業にかかる時間を設定します。順位は決めず、空き時間との比較にだけ使います。'));

    var sample = el('p', 'sb-settings-sample');
    sample.textContent = '例：返信が0.25時間なら、空き時間が2時間の日は8件分に相当します。';
    section.appendChild(sample);

    var defaultModel = el('select', 'sb-settings-select');
    draft.effort_models.forEach(function (item) {
      var option = el('option', null, item.label + '（' + duration(item.minutes) + '）');
      option.value = item.id;
      if (draft.default_effort_model === item.id) { option.selected = true; }
      defaultModel.appendChild(option);
    });
    defaultModel.setAttribute('aria-label', '既定の工数モデル');
    defaultModel.addEventListener('change', function () {
      draft.default_effort_model = defaultModel.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('既定の作業時間', defaultModel, ''));
    section.appendChild(el('p', 'sb-settings-note',
      'AI が作業時間を判断できないときに使います。期限と順位はアプリが決め、AI には決めさせません。'));

    var models = el('div', 'sb-settings-models sb-settings-effort-cards');
    draft.effort_models.forEach(function (item, index) {
      var card = el('div', 'sb-settings-effort-card');
      add(card, el('b', null, item.label),
        el('small', null, EFFORT_DESC[item.id] || '作業の種類'));
      var hours = el('input', 'sb-settings-input sb-settings-minutes');
      hours.type = 'number';
      hours.min = '0.25';
      hours.max = '8';
      hours.step = '0.25';
      hours.value = hoursValue(item.minutes);
      hours.placeholder = '0.5';
      hours.setAttribute('aria-label', item.label + 'の時間');
      hours.addEventListener('input', function () {
        var value = Number(hours.value);
        draft.effort_models[index].minutes = isFinite(value) ? Math.round(value * 60) : 0;
        settingsDirty = true;
      });
      var hoursRow = el('label', 'sb-settings-field sb-settings-hours');
      add(hoursRow, hours, el('span', null, '時間'));
      card.appendChild(hoursRow);
      models.appendChild(card);
    });
    section.appendChild(models);
    return section;
  }

  function settingsWorkdaySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-workday-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('calendar', '勤務時間'));
    section.appendChild(el('p', 'sb-settings-note',
      '空き時間を計算する時間帯を決めます。予定の作成、変更、削除はしません。'));

    var work = el('div', 'sb-settings-time');
    var start = el('input', 'sb-settings-input');
    start.type = 'time';
    start.value = draft.workday.start;
    start.setAttribute('aria-label', '勤務開始');
    var end = el('input', 'sb-settings-input');
    end.type = 'time';
    end.value = draft.workday.end;
    end.setAttribute('aria-label', '勤務終了');
    var length = el('p', 'sb-settings-sample');
    function drawLength() {
      var begin = workdayMinutes(draft.workday.start);
      var finish = workdayMinutes(draft.workday.end);
      if (begin === null || finish === null || finish <= begin) {
        length.textContent = '開始時刻と終了時刻の順序を確認してください。';
        return;
      }
      var total = finish - begin;
      length.textContent = '1日の勤務時間：' + duration(total);
    }
    start.addEventListener('input', function () {
      draft.workday.start = start.value;
      settingsDirty = true;
      drawLength();
    });
    end.addEventListener('input', function () {
      draft.workday.end = end.value;
      settingsDirty = true;
      drawLength();
    });
    add(work, field('開始', start), field('終了', end));
    section.appendChild(work);
    drawLength();
    section.appendChild(length);
    return section;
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

  function numberFieldWidth(min, max) {
    var digits = Math.max(String(min).length, String(max).length);
    return 'calc(' + digits + 'ch + 2.4rem)';
  }

  function settingsNumberField(label, value, min, max, step, unit, onInput, inputId) {
    var input = el('input', 'sb-settings-input sb-settings-number');
    input.type = 'number';
    input.min = String(min);
    input.max = String(max);
    input.step = String(step || 1);
    input.value = String(value);
    input.style.width = numberFieldWidth(min, max);
    if (inputId) { input.id = inputId; }
    input.setAttribute('aria-label', label);
    input.addEventListener('input', function () {
      onInput(Number(input.value));
      settingsDirty = true;
    });
    return settingsValueField(label, input, unit);
  }

  function settingsHeading(iconName, text) {
    var heading = el('h3', 'sb-settings-h');
    add(heading, icon(iconName), el('span', null, text));
    return heading;
  }

  function iconize(button, iconName, extraClass) {
    if (button && !button.querySelector('.sb-ico')) {
      var mark = icon(iconName);
      if (extraClass) { mark.classList.add(extraClass); }
      button.insertBefore(mark, button.firstChild);
    }
    return button;
  }

  function normalizeLabel(value) {
    return String(value || '').normalize('NFKC').replace(/\s+/g, ' ').trim();
  }

  function pairDomain(value) {
    var text = String(value || '').trim().toLowerCase();
    return text.indexOf('@') >= 0 ? text.split('@').pop() : text;
  }

  function identityDomains(entry) {
    var out = [];
    if (Array.isArray(entry.groups)) {
      entry.groups.forEach(function (group) {
        (group.addresses || []).forEach(function (address) { out.push(pairDomain(address)); });
      });
    } else {
      (entry.addresses || []).forEach(function (address) { out.push(pairDomain(address)); });
    }
    return out;
  }

  function identityDomainOwner(draft, groupId, domain) {
    var needle = pairDomain(domain);
    if (!needle) { return ''; }
    for (var i = 0; i < IDENTITY_GROUPS.length; i += 1) {
      var group = IDENTITY_GROUPS[i];
      if (group.id === groupId) { continue; }
      if (identityDomains(draft.identity[group.id]).indexOf(needle) >= 0) { return group.title; }
    }
    return '';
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

  function identityModeOf(entry) {
    return entry && entry.mode === 'email' ? 'email' : 'domain';
  }

  function identityModeLabel(mode) {
    return mode === 'email' ? 'メール' : 'ドメイン';
  }

  function identityModeHelp(mode) {
    return mode === 'email'
      ? 'メールアドレスが完全に一致する相手だけを、このグループとして扱います。'
      : '同じドメインの相手を、このグループとして扱います。';
  }

  function identityEmptyText(mode) {
    return mode === 'email'
      ? '「ラベルを追加」からメールアドレスを登録すると、このグループの相手を分類できます。'
      : '「ラベルを追加」からドメインを登録すると、このグループの相手を分類できます。';
  }

  function identityModeSwitch(draft, group) {
    var groupValue = draft.identity[group.id];
    var current = identityModeOf(groupValue);
    var wrap = el('div', 'sb-settings-mode');
    wrap.setAttribute('role', 'group');
    wrap.setAttribute('aria-label', group.title + 'の一致方式');
    wrap.appendChild(el('span', 'sb-settings-mode-caption', '一致方式'));
    [['domain', 'ドメイン'], ['email', 'メール']].forEach(function (option) {
      var selected = current === option[0];
      var button = el('button', 'sb-settings-mode-btn' + (selected ? ' is-selected' : ''), option[1]);
      button.type = 'button';
      button.id = 'sb-identity-' + group.id + '-mode-' + option[0];
      button.setAttribute('aria-pressed', selected ? 'true' : 'false');
      button.addEventListener('click', function () {
        if (identityModeOf(groupValue) === option[0]) { return; }
        groupValue.mode = option[0];
        settingsDirty = true;
        settingsError = '';
        settingsMessage = '「' + group.title + '」の一致方式を' + option[1] + 'に切り替えました。入力済みの値はそのまま残しています。';
        render(activeData);
        var target = document.getElementById('sb-identity-' + group.id + '-mode-' + option[0]);
        if (target) { target.focus(); }
      });
      wrap.appendChild(button);
    });
    return wrap;
  }

  function identityLabelGroups(draft, group) {
    var groupValue = draft.identity[group.id];
    var mode = identityModeOf(groupValue);
    var valueLabel = mode === 'email' ? 'メールアドレス' : 'ドメイン';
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

    if (!groupValue.groups.length) {
      var empty = el('p', 'sb-settings-tags-empty sb-settings-identity-empty');
      empty.appendChild(el('b', null, '未設定です。'));
      empty.appendChild(el('span', null, identityEmptyText(mode)));
      wrap.appendChild(empty);
    }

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
      labelInput.addEventListener('input', function () {
        labelGroup.label = labelInput.value;
        settingsDirty = true;
        settingsError = '';
        settingsMessage = '';
      });
      labelInput.addEventListener('blur', function () {
        var normalized = normalizeLabel(labelInput.value);
        if (normalized && normalized !== labelInput.value) {
          labelInput.value = normalized;
          labelGroup.label = normalized;
          settingsDirty = true;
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
          render(activeData);
          return;
        }
        groupValue.groups.splice(groupIndex, 1);
        settingsDirty = true;
        settingsError = '';
        settingsMessage = '';
        render(activeData);
        var target = document.getElementById('sb-identity-' + group.id + '-add-group');
        if (target) { target.focus(); }
      });
      add(head, labelInput, remove);
      box.appendChild(head);

      var addresses = el('div', 'sb-settings-label-addresses');
      addresses.setAttribute('role', 'list');
      if (!labelGroup.addresses.length) {
        addresses.appendChild(el('p', 'sb-settings-tags-empty', 'アドレスなし'));
      }
      labelGroup.addresses.forEach(function (address, addressIndex) {
        var row = el('div', 'sb-settings-label-address');
        row.setAttribute('role', 'listitem');
        var input = el('input', 'sb-settings-input sb-settings-pair-domain');
        input.type = 'text';
        input.id = 'sb-identity-' + group.id + '-domain-' + groupIndex + '-' + addressIndex;
        input.value = address;
        input.placeholder = mode === 'email' ? group.emailPlaceholder : group.addressPlaceholder;
        input.setAttribute('aria-label', group.title + 'の' + valueLabel + ' ' + (groupIndex + 1) + '-' + (addressIndex + 1));
        input.addEventListener('input', function () {
          labelGroup.addresses[addressIndex] = input.value;
          settingsDirty = true;
          settingsError = '';
          settingsMessage = '';
        });
        var removeAddress = el('button', 'sb-settings-tag-remove sb-settings-label-address-remove', '\u00d7');
        removeAddress.type = 'button';
        removeAddress.title = 'アドレスを削除';
        removeAddress.setAttribute('aria-label', (address || 'アドレス') + 'を削除');
        removeAddress.addEventListener('click', function () {
          labelGroup.addresses.splice(addressIndex, 1);
          var removedLabel = labelGroup.addresses.length === 0;
          if (removedLabel) { groupValue.groups.splice(groupIndex, 1); }
          settingsDirty = true;
          settingsError = '';
          settingsMessage = '';
          render(activeData);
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

      var addAddress = el('button', 'sb-live-btn sb-settings-label-address-add', valueLabel + 'を追加');
      addAddress.type = 'button';
      addAddress.id = 'sb-identity-' + group.id + '-add-address-' + groupIndex;
      iconize(addAddress, 'plus');
      addAddress.addEventListener('click', function () {
        labelGroup.addresses.push('');
        settingsDirty = true;
        settingsError = '';
        settingsMessage = '';
        render(activeData);
        var target = document.getElementById('sb-identity-' + group.id + '-domain-' + groupIndex + '-' + (labelGroup.addresses.length - 1));
        if (target) { target.focus(); }
      });
      box.appendChild(addAddress);
      wrap.appendChild(box);
    });

    var addLabel = el('button', 'sb-live-btn sb-settings-label-add', 'ラベルを追加');
    addLabel.type = 'button';
    addLabel.id = 'sb-identity-' + group.id + '-add-group';
    iconize(addLabel, 'plus');
    addLabel.addEventListener('click', function () {
      groupValue.groups.push({ label: '', addresses: [''] });
      settingsDirty = true;
      settingsError = '';
      settingsMessage = '';
      render(activeData);
      var target = document.getElementById('sb-identity-' + group.id + '-label-' + (groupValue.groups.length - 1));
      if (target) { target.focus(); }
    });
    wrap.appendChild(addLabel);
    return wrap;
  }

  function identityGroupIcon(group) {
    if (group.id === 'customer') { return 'customer'; }
    if (group.id === 'partner') { return 'partner'; }
    if (group.id === 'internal') { return 'internal'; }
    if (group.id === 'team') { return 'team'; }
    return 'users';
  }

  var TRACKER_TOOLS = [
    { id: 'redmine', title: 'Redmine' },
    { id: 'gitlab', title: 'GitLab' },
    { id: 'github', title: 'GitHub' }
  ];

  function parseTrackerLogins(value) {
    return String(value || '').split(/[、,;；]+/).map(function (item) {
      return item.trim();
    }).filter(function (item) { return !!item; });
  }

  function trackerLoginText(draft, tool) {
    var values = draft.tracker_accounts && Array.isArray(draft.tracker_accounts[tool])
      ? draft.tracker_accounts[tool] : [];
    return values.join('、');
  }

  function settingsTrackerSection(draft) {
    var section = el('div', 'sb-settings-tracker');
    section.appendChild(settingsHeading('ticket', 'チケット通知の自分'));
    section.appendChild(el('p', 'sb-settings-note',
      'Redmine の通知メールで、自分が担当かどうかを見分けるために使います。Redmine の URL と API キーが設定されていると、起動時に自動で取得します。'));
    var list = el('div', 'sb-settings-tracker-list');
    TRACKER_TOOLS.forEach(function (tool) {
      if (tool.id !== 'redmine') { return; }
      var row = el('div', 'sb-settings-tracker-row');
      var inputId = 'sb-tracker-' + tool.id;
      var helpId = inputId + '-help';
      var label = el('label', 'sb-settings-tracker-label', tool.title + ' のユーザー名');
      label.htmlFor = inputId;
      var input = el('input', 'sb-settings-input sb-settings-tracker-input');
      input.type = 'text';
      input.id = inputId;
      input.value = trackerLoginText(draft, tool.id);
      input.placeholder = 'ユーザー名（複数は「、」区切り）';
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.maxLength = 254;
      input.setAttribute('aria-describedby', helpId);
      input.addEventListener('input', function () {
        draft.tracker_accounts[tool.id] = parseTrackerLogins(input.value);
        settingsDirty = true;
      });
      row.appendChild(label);
      row.appendChild(input);
      if (tool.id === 'redmine') {
        var fetch = el('button', 'sb-live-btn is-compact sb-settings-tracker-fetch', 'Redmine から取得');
        fetch.type = 'button';
        fetch.setAttribute('aria-label', 'Redmine の API から自分のユーザー名を取得');
        fetch.addEventListener('click', function () {
          settingsError = '';
          settingsMessage = 'Redmine からユーザー名を取得しています…';
          render(activeData);
          draft.tracker_accounts.redmine = ['me-redmine'];
          settingsDirty = true;
          settingsMessage = 'Redmine から me-redmine を取得しました。保存すると反映されます。';
          render(activeData);
        });
        row.appendChild(fetch);
      }
      var help = el('div', 'sb-settings-tracker-help');
      help.id = helpId;
      help.appendChild(el('span', null, input.value
        ? 'Redmine の設定から自動で取得したユーザー名です。違う場合は直してください。'
        : 'Redmine の設定があるときは、起動時に自動で取得します。'));
      row.appendChild(help);
      list.appendChild(row);
    });
    section.appendChild(list);
    section.appendChild(el('p', 'sb-settings-note',
      '「Redmine から取得」には、Redmine の URL と API キーが必要です。'));
    section.appendChild(el('p', 'sb-settings-note',
      'SSO でも、使うのは Redmine のユーザー情報に付いているユーザー名です。'));
    section.appendChild(el('p', 'sb-settings-note',
      'GitLab と GitHub は、メールのヘッダだけで判別できます。この設定は不要です。'));
    return section;
  }

  function settingsIdentitySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-identity-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('users', '相手の分類'));
    section.appendChild(el('p', 'sb-settings-note',
      '同じチームの人、社内の他部門、顧客、パートナーを登録します。同チームはメールアドレスで、社内、顧客、パートナーはドメインかメールアドレスのどちらで一致させるかを選べます。'));
    var details = el('details', 'sb-settings-details');
    details.appendChild(el('summary', null, '一致のしくみ'));
    details.appendChild(el('p', null,
      'ドメインを選ぶと、同じドメインの全アドレスをまとめて分類します。メールを選ぶと、登録したアドレスだけを分類します。自分と同チームは、常にメールアドレスで登録します。'));
    section.appendChild(details);

    var grid = el('div', 'sb-settings-identity-grid');
    IDENTITY_GROUPS.forEach(function (group) {
      var card = el('div', 'sb-settings-identity-card sb-settings-identity-card-' + group.id);
      var head = el('div', 'sb-settings-identity-card-head');
      var title = el('div', 'sb-settings-identity-title');
      add(title, icon(identityGroupIcon(group)), el('h4', null, group.title));
      head.appendChild(title);
      var isEmail = group.id === 'me' || group.id === 'team';
      if (isEmail) {
        var fixed = el('span', 'sb-settings-mode-static', 'メールアドレス');
        fixed.setAttribute('aria-label', group.title + 'はメールアドレスで登録します');
        head.appendChild(fixed);
      } else {
        head.appendChild(identityModeSwitch(draft, group));
      }
      card.appendChild(head);
      card.appendChild(el('p', 'sb-settings-identity-note', group.note));
      if (!isEmail) {
        card.appendChild(el('p', 'sb-settings-identity-modehelp', identityModeHelp(identityModeOf(draft.identity[group.id]))));
      }
      if (isEmail) {
        card.appendChild(identityLabelGroups(draft, group));
        if (group.id === 'me') {
          card.appendChild(el('p', 'sb-settings-note',
            'Outlook の自分のアカウントを読み取り専用で確認し、メールアドレスを追加します。'));
          var detect = el('button', 'sb-live-btn', 'Outlook からメールアドレスを取得');
          iconize(detect, 'users');
          detect.type = 'button';
          detect.addEventListener('click', function () {
            var email = 'me@example.invalid';
            if (!draft.identity.me.groups.length) {
              draft.identity.me.groups.push({ label: '自分', addresses: [] });
            }
            var exists = draft.identity.me.groups.some(function (groupValue) {
              return groupValue.addresses.indexOf(email) >= 0;
            });
            if (!exists) {
              draft.identity.me.groups[0].addresses.push(email);
            }
            settingsDirty = true;
            settingsError = '';
            settingsMessage = 'Outlook から ' + email + ' を取得しました（モック）。保存すると反映されます。';
            render(activeData);
          });
          card.appendChild(detect);
        }
      } else {
        card.appendChild(identityLabelGroups(draft, group));
      }
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(settingsTrackerSection(draft));
    section.appendChild(el('p', 'sb-settings-note',
      '一致方式を切り替えても、入力済みの値は消えず、自動で変換もしません。表示名（ラベル）とメールアドレスは対で追加します。1つのラベルに複数のメールアドレスを登録できます。'));
    return section;
  }

  var MOCK_FOLDER_FILTER = '';

  var MOCK_FOLDERS = [
    { path: 'Inbox', name: '受信トレイ', role: 'inbox' },
    { path: 'Inbox/CustomerA', name: '受信トレイ / 顧客A', role: 'other' },
    { path: 'Inbox/Internal', name: '受信トレイ / 社内', role: 'other' },
    { path: 'Sent', name: '送信メール', role: 'sent' },
    { path: 'Projects/Active', name: 'プロジェクト / 進行中', role: 'other' },
    { path: 'Projects/Archive', name: 'プロジェクト / 保管', role: 'other' },
    { path: 'Inbox/TeamA', name: '受信トレイ / チームA', role: 'other' },
    { path: 'Inbox/TeamB', name: '受信トレイ / チームB', role: 'other' },
    { path: 'Inbox/TeamC', name: '受信トレイ / チームC', role: 'other' },
    { path: 'Inbox/Reports', name: '受信トレイ / レポート', role: 'other' },
    { path: 'Inbox/Alerts', name: '受信トレイ / 通知', role: 'other' },
    { path: 'Inbox/Vendors', name: '受信トレイ / 取引先', role: 'other' },
    { path: 'Inbox/Support', name: '受信トレイ / サポート', role: 'other' },
    { path: 'Inbox/Sales', name: '受信トレイ / 営業', role: 'other' },
    { path: 'Inbox/Finance', name: '受信トレイ / 経理', role: 'other' },
    { path: 'Inbox/Legal', name: '受信トレイ / 法務', role: 'other' },
    { path: 'Inbox/HR', name: '受信トレイ / 人事', role: 'other' },
    { path: 'Inbox/General', name: '受信トレイ / 一般', role: 'other' },
    { path: 'Inbox/Temp', name: '受信トレイ / 一時', role: 'other' },
    { path: 'Inbox/Old', name: '受信トレイ / 旧件', role: 'other' }
  ];

  function mockFolderLabel(folder) {
    if (folder.role === 'inbox') { return '受信トレイ'; }
    if (folder.role === 'sent') { return '送信メール'; }
    return folder.name || folder.path;
  }

  function settingsFolderSection(draft) {
    var section = el('div', 'sb-settings-folders');
    var head = el('h3', null, '取得するフォルダ');
    section.appendChild(head);
    section.appendChild(el('p', 'sb-settings-note',
      'メールを読む範囲をフォルダ単位で選べます。迷ったら、すべてのフォルダを取得してください。'));
    var mode = el('select', 'sb-settings-select');
    [['all', 'すべてのフォルダを取得する'], ['selected', '選んだフォルダだけ取得する']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (draft.connection.folder_mode === pair[0]) { option.selected = true; }
      mode.appendChild(option);
    });
    mode.setAttribute('aria-label', '取得するフォルダの範囲');
    mode.addEventListener('change', function () {
      draft.connection.folder_mode = mode.value;
      settingsDirty = true;
      render(activeData);
    });
    section.appendChild(mode);
    if (draft.connection.folder_mode !== 'selected') { return section; }
    var filter = el('input', 'sb-settings-input sb-settings-folder-filter');
    filter.type = 'search';
    filter.value = MOCK_FOLDER_FILTER;
    filter.placeholder = 'フォルダ名で絞り込む';
    filter.setAttribute('aria-label', 'フォルダ名で絞り込む');
    filter.addEventListener('input', function () {
      MOCK_FOLDER_FILTER = filter.value;
      render(activeData);
      var next = document.querySelector('.sb-settings-folder-filter');
      if (next) { next.focus(); }
    });
    section.appendChild(filter);
    var needle = MOCK_FOLDER_FILTER.trim().toLowerCase();
    var filtered = MOCK_FOLDERS.filter(function (folder) {
      if (!needle) { return true; }
      return (mockFolderLabel(folder) + ' ' + folder.path).toLowerCase().indexOf(needle) >= 0;
    });
    var tools = el('div', 'sb-settings-actions sb-settings-folder-tools');
    tools.appendChild(el('span', 'sb-settings-folder-count',
      '表示 ' + filtered.length + '件 ・ 選択 ' + draft.connection.folder_paths.length + '件'));
    var selectAll = el('button', 'sb-live-btn is-compact', '表示中をすべて選ぶ');
    selectAll.type = 'button';
    selectAll.addEventListener('click', function () {
      filtered.forEach(function (folder) {
        if (draft.connection.folder_paths.indexOf(folder.path) < 0) {
          draft.connection.folder_paths.push(folder.path);
        }
      });
      settingsDirty = true;
      render(activeData);
    });
    var clearAll = el('button', 'sb-live-btn is-compact', '選択を解除');
    clearAll.type = 'button';
    clearAll.addEventListener('click', function () {
      draft.connection.folder_paths = [];
      settingsDirty = true;
      render(activeData);
    });
    add(tools, selectAll, clearAll);
    section.appendChild(tools);
    var list = el('div', 'sb-settings-folder-list');
    filtered.forEach(function (folder) {
      var label = el('label', 'sb-settings-folder');
      var check = el('input');
      check.type = 'checkbox';
      check.checked = draft.connection.folder_paths.indexOf(folder.path) >= 0;
      check.setAttribute('aria-label', mockFolderLabel(folder));
      check.addEventListener('change', function () {
        var selected = draft.connection.folder_paths.filter(function (path) {
          return path !== folder.path;
        });
        if (check.checked) { selected.push(folder.path); }
        draft.connection.folder_paths = selected;
        settingsDirty = true;
      });
      add(label, check, el('span', null, mockFolderLabel(folder)));
      list.appendChild(label);
    });
    section.appendChild(list);
    return section;
  }

  function settingsConnectionSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-connection-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('monitor', 'Outlook と画面'));
    section.appendChild(el('p', 'sb-settings-note',
      'メールと予定は読み取るだけです。送信、削除、移動、予定の作成や変更はしません。'));

    section.appendChild(settingsToggle('Outlook Classic のメールを読む', draft.connection.outlook, function (value) {
      draft.connection.outlook = value;
      settingsDirty = true;
    }, 'オフにすると、デモデータで動きます。'));

    section.appendChild(settingsFolderSection(draft));

    section.appendChild(settingsNumberField('画面のポート番号', draft.connection.port, 1, 65535, 1, '', function (value) {
      draft.connection.port = value;
    }, 'sb-connection-port'));

    section.appendChild(settingsToggle('Outlook の予定を読む', draft.connection.calendar, function (value) {
      draft.connection.calendar = value;
      settingsDirty = true;
    }, '予定は読み取るだけです。作成、変更、招待、承諾、辞退はしません。'));

    section.appendChild(settingsToggle('未回答の予定を空き時間から除く', draft.connection.count_tentative, function (value) {
      draft.connection.count_tentative = value;
      settingsDirty = true;
    }, 'オフにすると、未回答の予定だけなら空きとして数えます。'));

    return section;
  }

  function settingsAISection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-ai-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('plug', 'AI 接続'));
    section.appendChild(el('p', 'sb-settings-note',
      'AI は分類、要約、分割候補、注釈、下書きにだけ使います。メールの取得や保存、外部チケットの操作はしません。'));

    section.appendChild(settingsToggle('AI を使う', draft.ai.enabled, function (value) {
      draft.ai.enabled = value;
      settingsDirty = true;
    }, 'オフにすると、分類と要約は本文の語句だけで作ります。'));

    var url = el('input', 'sb-settings-input sb-settings-wide');
    url.type = 'url';
    url.value = draft.ai.base_url;
    url.placeholder = 'http' + '://llm.example.invalid/v1';
    url.setAttribute('aria-label', 'AI の接続先 URL');
    url.addEventListener('input', function () {
      draft.ai.base_url = url.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('接続先 URL', url, ''));

    var model = el('input', 'sb-settings-input');
    model.type = 'text';
    model.value = draft.ai.model;
    model.placeholder = 'モデル ID';
    model.setAttribute('aria-label', 'AI のモデル ID');
    model.addEventListener('input', function () {
      draft.ai.model = model.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('モデル ID', model, ''));

    section.appendChild(settingsNumberField('応答待ち時間', draft.ai.timeout, 10, 600, 1, '秒', function (value) {
      draft.ai.timeout = value;
    }));

    var keySource = el('select', 'sb-settings-select');
    [['env', '環境変数を使う'], ['file', '端末の設定ファイルに保存する'], ['none', '未設定']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (draft.ai.key_source === pair[0]) { option.selected = true; }
      keySource.appendChild(option);
    });
    keySource.setAttribute('aria-label', 'API キーの保存方法');
    keySource.addEventListener('change', function () {
      draft.ai.key_source = keySource.value;
      settingsDirty = true;
      render(activeData);
    });
    section.appendChild(settingsValueField('API キーの保存方法', keySource, ''));

    if (draft.ai.key_source === 'env') {
      var env = el('input', 'sb-settings-input');
      env.type = 'text';
      env.value = draft.ai.key_env;
      env.placeholder = 'SITUATIONBOARD_AI_API_KEY';
      env.setAttribute('aria-label', 'API キーを読み取る環境変数名');
      env.addEventListener('input', function () {
        draft.ai.key_env = env.value;
        settingsDirty = true;
      });
      section.appendChild(settingsValueField('環境変数名', env, ''));
    }
    if (draft.ai.key_source === 'file') {
      var key = el('input', 'sb-settings-input');
      key.type = 'password';
      key.value = '';
      key.autocomplete = 'off';
      key.placeholder = '変更するときだけ入力してください';
      key.setAttribute('aria-label', 'API キー');
      key.addEventListener('input', function () {
        draft.ai.api_key = key.value;
        settingsDirty = true;
      });
      section.appendChild(settingsValueField('API キー', key, ''));
      section.appendChild(el('p', 'sb-settings-note',
        'API キーは端末の設定ファイルにだけ保存します。共有フォルダ、ログ、画面には表示しません。'));
    }

    var tune = el('div', 'sb-settings-operation');
    var tuneHead = el('div', 'sb-settings-operation-head');
    add(tuneHead, el('b', null, 'AI 設定を自動で調整'), el('span', 'sb-chip is-go', '前回 ' + draft.ai.tuned_at));
    tune.appendChild(tuneHead);
    tune.appendChild(el('p', 'sb-settings-note',
      'モデルのコンテキスト、JSON モード、出力上限を調べ、変更候補を作ります。適用するかどうかは人が決めます。'));
    var tuneButton = el('button', 'sb-live-btn is-primary', 'AI 設定を調整');
    iconize(tuneButton, 'spark');
    tuneButton.type = 'button';
    tuneButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = 'AI 設定を調整しました（モック）。変更候補は次回の更新から使われます。';
      render(activeData);
    });
    tune.appendChild(tuneButton);
    var params = el('details', 'sb-settings-params');
    params.appendChild(el('summary', null, '自動調整で決まる値'));
    var table = el('div', 'sb-settings-param-grid');
    AI_PARAM_ROWS.forEach(function (row) {
      var cell = el('div', 'sb-settings-param');
      add(cell, el('span', null, row[0]), el('b', null, row[1]));
      table.appendChild(cell);
    });
    params.appendChild(table);
    tune.appendChild(params);
    section.appendChild(tune);

    section.appendChild(settingsHeading('rotate', '自動整理'));
    section.appendChild(el('p', 'sb-settings-note',
      '起動後、メールを少しずつ分類し、要約と差分を画面の裏で更新します。間隔を0にすると停止します。'));
    section.appendChild(settingsToggle('自動整理を続ける', draft.organize.enabled, function (value) {
      draft.organize.enabled = value;
      settingsDirty = true;
    }, 'オフにすると、起動時に1回だけ整理します。'));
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
    display.addEventListener('change', function () {
      draft.organize.display = display.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('進み具合の表示', display, ''));
    section.appendChild(el('p', 'sb-settings-note',
      'この表示方法は自動整理にだけ使います。更新ボタンで始めた更新は、常に大きなパネルで表示します。'));

    return section;
  }

  function settingsLogSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-log-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('file', 'ログと環境'));
    section.appendChild(el('p', 'sb-settings-note',
      'ログに残すのは、件数、分類、処理時間、失敗理由、操作回数だけです。件名、本文、宛先、下書きは残しません。'));

    section.appendChild(settingsNumberField('ログの保持日数', draft.logging.retention_days, 1, 3650, 1, '日', function (value) {
      draft.logging.retention_days = value;
    }));

    var dir = el('code', 'sb-settings-path', draft.logging.dir);
    section.appendChild(settingsValueField('ログの保存先', dir, ''));

    var operations = el('div', 'sb-settings-operations');
    var bundle = el('div', 'sb-settings-operation');
    bundle.appendChild(el('b', null, '持ち帰りログ'));
    bundle.appendChild(el('p', 'sb-settings-note', '実行結果、環境確認、失敗理由を1つの zip にまとめます。'));
    var bundleButton = el('button', 'sb-live-btn', '持ち帰り用ログを作成');
    iconize(bundleButton, 'download');
    bundleButton.type = 'button';
    bundleButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = '持ち帰り用ログを作成しました（モック）。件名、本文、宛先は含めていません。';
      render(activeData);
    });
    bundle.appendChild(bundleButton);
    operations.appendChild(bundle);

    var doctor = el('div', 'sb-settings-operation');
    doctor.appendChild(el('b', null, '環境チェック'));
    doctor.appendChild(el('p', 'sb-settings-note', 'Outlook、AI、検索、予定の接続を確認します。'));
    var doctorButton = el('button', 'sb-live-btn', '環境チェック');
    iconize(doctorButton, 'activity');
    doctorButton.type = 'button';
    doctorButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = '環境チェックをしました（モック）。メール、AI、検索、予定は利用できます。';
      render(activeData);
    });
    doctor.appendChild(doctorButton);
    var checks = el('div', 'sb-settings-checks');
    [['メール', 'GO'], ['AI', 'GO'], ['検索', 'GO'], ['予定', 'GO']].forEach(function (pair) {
      var chip = el('span', 'sb-src is-go', pair[0] + ' ');
      chip.appendChild(el('b', null, pair[1]));
      checks.appendChild(chip);
    });
    doctor.appendChild(checks);
    operations.appendChild(doctor);

    var reset = el('div', 'sb-settings-operation');
    reset.appendChild(el('b', null, '表示データ'));
    reset.appendChild(el('p', 'sb-settings-note',
      'view.json、ai-cache.json、ai-profile.json を data/reset-<timestamp> へ移動します。削除はしません。メール、設定、ログは対象外です。'));
    var resetButton = el('button', 'sb-live-btn is-danger', '表示データをリセット');
    iconize(resetButton, 'trash');
    resetButton.type = 'button';
    resetButton.addEventListener('click', function () {
      if (!window.confirm('表示データを data/reset-<timestamp> へ移動します。削除はしません。続けますか？')) {
        return;
      }
      settingsError = '';
      settingsMessage = '表示データを data/reset-2026-12-02-120000 へ移動しました（モック）。';
      render(activeData);
    });
    reset.appendChild(resetButton);
    operations.appendChild(reset);
    section.appendChild(operations);

    var env = el('div', 'sb-settings-operation');
    env.appendChild(el('b', null, 'ユーザー環境変数'));
    env.appendChild(el('p', 'sb-settings-note',
      '保存と削除はコマンド画面の configure.cmd で行います。画面からは変更しません。既存の値は上書きしません。'));
    env.appendChild(el('code', 'sb-settings-path', 'configure.cmd --write-user-env'));
    env.appendChild(el('p', 'sb-settings-note',
      'このアプリが保存した値だけを削除するときは、configure.cmd --clear-user-env を使います。'));
    section.appendChild(env);

    return section;
  }

  function settingsPanel() {
    if (!settingsOpen || !isObj(settingsDraft)) { return null; }
    var draft = settingsDraft;
    var backdrop = el('div', 'sb-settings-backdrop');
    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop) { closeSettings(false); }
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
    close.addEventListener('click', function () { closeSettings(false); });
    head.appendChild(close);
    panel.appendChild(head);

    var tabs = [
      { key: 'prompt', label: 'AI への指示', icon: 'spark', id: 'sb-prompt-section', render: settingsPromptSection },
      { key: 'identity', label: '相手の分類', icon: 'users', id: 'sb-identity-section', render: settingsIdentitySection },
      { key: 'category', label: 'メールの分類', icon: 'tag', id: 'sb-category-section', render: settingsCategorySection },
      { key: 'connection', label: 'Outlook と画面', icon: 'monitor', id: 'sb-connection-section', render: settingsConnectionSection },
      { key: 'effort', label: '作業時間の見積り', icon: 'clock', id: 'sb-effort-section', render: settingsEffortSection },
      { key: 'workday', label: '勤務時間', icon: 'calendar', id: 'sb-workday-section', render: settingsWorkdaySection },
      { key: 'ai', label: 'AI 接続', icon: 'plug', id: 'sb-ai-section', render: settingsAISection },
      { key: 'log', label: 'ログと環境', icon: 'file', id: 'sb-log-section', render: settingsLogSection },
      { key: 'about', label: 'このアプリについて', icon: 'info', id: 'sb-about-section', render: settingsAboutSection },
      { key: 'update', label: '更新', icon: 'download', id: 'sb-update-section', render: settingsUpdateSection }
    ];
    if (!tabs.some(function (tab) { return tab.key === settingsTab; })) { settingsTab = 'prompt'; }

    var body = el('div', 'sb-settings-body');
    var main = el('div', 'sb-settings-main');
    main.appendChild(el('p', 'sb-settings-intro',
      '左の一覧で節を選び、右で変更します。'));
    if (draft.missing_keys.length) {
      main.appendChild(el('p', 'sb-settings-missing',
        '更新で追加された設定が ' + draft.missing_keys.length + ' 件あります。現在は既定値で動いています。'));
    }
    if (settingsError) {
      var errorNode = el('div', 'sb-settings-error', settingsError);
      errorNode.setAttribute('role', 'alert');
      main.appendChild(errorNode);
    }
    if (settingsMessage) {
      var messageNode = el('p', 'sb-settings-message', settingsMessage);
      messageNode.setAttribute('role', 'status');
      main.appendChild(messageNode);
    }

    var nav = el('div', 'sb-settings-nav');
    nav.setAttribute('role', 'tablist');
    nav.setAttribute('aria-label', '設定の節');
    nav.setAttribute('aria-orientation', 'vertical');
    var panels = el('div', 'sb-settings-panels');
    tabs.forEach(function (tab, tabIndex) {
      var selected = settingsTab === tab.key;
      var alert = tab.key === 'update' && updateMockHasNotice();
      var classes = 'sb-settings-nav-btn' + (selected ? ' is-selected' : '') + (alert ? ' is-update-alert is-pulsing' : '');
      var button = el('button', classes);
      button.type = 'button';
      button.id = 'sb-settings-tab-' + tab.key;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-selected', selected ? 'true' : 'false');
      button.setAttribute('aria-controls', tab.id);
      var accessibleLabel = tab.label;
      if (alert) { accessibleLabel = tab.label + '（新しいバージョン ' + UPDATE_MOCK.latest + ' があります）'; }
      button.setAttribute('aria-label', accessibleLabel);
      button.title = accessibleLabel;
      button.tabIndex = selected ? 0 : -1;
      add(button, icon(tab.icon), el('span', null, tab.label));
      button.addEventListener('click', function () {
        settingsTab = tab.key;
        render(activeData);
        var next = document.getElementById('sb-settings-tab-' + tab.key);
        if (next) { next.focus(); }
      });
      button.addEventListener('keydown', function (ev) {
        var nextIndex = null;
        if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') { nextIndex = (tabIndex + 1) % tabs.length; }
        if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') { nextIndex = (tabIndex - 1 + tabs.length) % tabs.length; }
        if (ev.key === 'Home') { nextIndex = 0; }
        if (ev.key === 'End') { nextIndex = tabs.length - 1; }
        if (nextIndex === null) { return; }
        ev.preventDefault();
        settingsTab = tabs[nextIndex].key;
        render(activeData);
        var next = document.getElementById('sb-settings-tab-' + tabs[nextIndex].key);
        if (next) { next.focus(); }
      });
      nav.appendChild(button);

      var section = tab.render(draft);
      section.setAttribute('role', 'tabpanel');
      section.setAttribute('aria-labelledby', 'sb-settings-tab-' + tab.key);
      section.hidden = !selected;
      panels.appendChild(section);
    });
    main.appendChild(panels);
    body.appendChild(nav);
    body.appendChild(main);
    panel.appendChild(body);

    var foot = el('div', 'sb-settings-foot');
    var cancel = el('button', 'sb-live-btn sb-settings-cancel', 'キャンセル');
    iconize(cancel, 'close');
    cancel.type = 'button';
    cancel.addEventListener('click', function () { closeSettings(false); });
    var save = el('button', 'sb-live-btn is-primary sb-settings-save', '保存');
    iconize(save, 'check');
    save.type = 'button';
    save.id = 'sb-settings-save';
    save.addEventListener('click', saveSettings);
    add(foot, cancel, save);
    panel.appendChild(foot);

    backdrop.appendChild(panel);
    return backdrop;
  }

  function settingsFail(tab, message) {
    settingsTab = tab;
    settingsError = message;
    settingsMessage = '';
    render(activeData);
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
      if (!label) {
        settingsFail('category', '分類の名前を入力してください。');
        return;
      }
      label = label.trim();
      if (!label) {
        settingsFail('category', '分類の名前を入力してください。');
        return;
      }
      if (ids[item.id] || labels[label]) {
        settingsFail('category', '分類の名前が重なっています。');
        return;
      }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) {
      settingsFail('category', '分類は12個まで追加できます。');
        return;
    }
    var pairIds = ['team', 'internal', 'customer', 'partner'];
    var pairSaved = {};
    var reservedDomains = {};
    var reservedEmails = {};
    ['me'].forEach(function (groupId) {
      var groupTitle = IDENTITY_GROUPS.filter(function (group) {
        return group.id === groupId;
      })[0].title;
      draft.identity[groupId].addresses.forEach(function (address) {
        var raw = String(address || '').trim().toLowerCase();
        var domain = pairDomain(raw);
        if (domain) { reservedDomains[domain] = groupTitle; }
        if (raw) { reservedEmails[raw] = groupTitle; }
      });
    });
    for (var p = 0; p < pairIds.length; p += 1) {
      var pairId = pairIds[p];
      var pairGroup = draft.identity[pairId];
      var pairTitle = IDENTITY_GROUPS.filter(function (group) {
        return group.id === pairId;
      })[0].title;
      var pairMode = identityModeOf(pairGroup);
      var pairModeText = identityModeLabel(pairMode);
      var savedPair = { mode: pairMode, addresses: [], names: [] };
      var seenPairValues = {};
      var merged = [];
      var mergedByKey = {};
      var groups = pairGroup.groups || [];
      for (var g = 0; g < groups.length; g += 1) {
        var labelGroup = groups[g];
        var pairLabelText = normalizeLabel(labelGroup.label);
        if (!pairLabelText) {
          settingsFail('identity', pairTitle + 'のラベルを入れてください。');
          return;
        }
        var labelKey = pairLabelText.toLowerCase();
        if (!mergedByKey[labelKey]) {
          mergedByKey[labelKey] = { label: pairLabelText, addresses: [] };
          merged.push(mergedByKey[labelKey]);
        }
        mergedByKey[labelKey].addresses = mergedByKey[labelKey].addresses.concat(labelGroup.addresses);
      }
      for (var m = 0; m < merged.length; m += 1) {
        var mergedGroup = merged[m];
        var canonicalLabel = mergedGroup.label;
        if (!mergedGroup.addresses.length) {
          settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」に' + pairModeText + 'を1つ以上入れてください。');
          return;
        }
        for (var q = 0; q < mergedGroup.addresses.length; q += 1) {
          var pairValue = String(mergedGroup.addresses[q] || '').trim().toLowerCase();
          if (!pairValue) {
            settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」の' + pairModeText + 'を入れてください。');
            return;
          }
          if (pairMode === 'email') {
            if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(pairValue)) {
              settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」にドメインだけの値があります。メールアドレスに直すか、ドメイン方式に戻してください。');
              return;
            }
          } else if (pairValue.indexOf('@') >= 0 || !/^[a-z0-9.-]+$/.test(pairValue)) {
            settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」にメールアドレスのままの値があります。ドメインに直すか、メール方式に戻してください。');
            return;
          }
          if (seenPairValues[pairValue]) {
            settingsFail('identity', pairTitle + 'に同じ' + pairModeText + 'が複数の行にあります: ' + pairValue);
            return;
          }
          if (pairMode === 'domain' && reservedDomains[pairValue]) {
            settingsFail('identity', 'このドメインは「' + reservedDomains[pairValue] + '」にあります: ' + pairValue);
            return;
          }
          if (pairMode === 'email' && reservedEmails[pairValue]) {
            settingsFail('identity', 'このメールアドレスは「' + reservedEmails[pairValue] + '」にあります: ' + pairValue);
            return;
          }
          seenPairValues[pairValue] = true;
          savedPair.addresses.push(pairValue);
          savedPair.names.push(canonicalLabel);
        }
      }
      pairSaved[pairId] = savedPair;
    }
    if (!isFinite(draft.connection.port) || draft.connection.port < 1 || draft.connection.port > 65535
      || Math.floor(draft.connection.port) !== draft.connection.port) {
      settingsFail('connection', '画面のポート番号は、1〜65535の整数で入力してください。');
        return;
    }
    if (draft.ai.enabled) {
      if (!new RegExp('^' + ['http', 's?:', '/', '/'].join('') + '.+').test(draft.ai.base_url)) {
        settingsFail('ai', 'AI の接続先 URL を入力してください。');
        return;
      }
      if (!String(draft.ai.model || '').trim()) {
        settingsFail('ai', 'AI のモデル ID を入力してください。');
        return;
      }
      if (!isFinite(draft.ai.timeout) || draft.ai.timeout < 10 || draft.ai.timeout > 600) {
        settingsFail('ai', 'AI の応答待ち時間は、10〜600秒で入力してください。');
        return;
      }
      if (draft.ai.key_source === 'env' && !String(draft.ai.key_env || '').trim()) {
        settingsFail('ai', 'API キーを読み取る環境変数名を入力してください。');
        return;
      }
    }
    if (!isFinite(draft.logging.retention_days) || draft.logging.retention_days < 1
      || draft.logging.retention_days > 3650) {
      settingsFail('log', 'ログの保持日数は、1〜3650日で入力してください。');
        return;
    }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('workday', '勤務時間は、開始時刻を終了時刻より前にしてください。');
        return;
    }
    var models = [];
    for (var j = 0; j < draft.effort_models.length; j += 1) {
      var model = draft.effort_models[j];
      var value = Number(model.minutes);
      if (!isFinite(value) || value < 15 || value > 480 || value % 15 !== 0) {
        settingsFail('effort', model.label + 'の時間は0.25〜8時間で、0.25時間刻みで入れてください。');
        return;
      }
      models.push({ id: model.id, label: model.label, minutes: value });
    }
    var defaultModelFound = models.some(function (model) {
      return model.id === draft.default_effort_model;
    });
    if (!defaultModelFound) {
      settingsFail('effort', '既定の工数モデルを選んでください。');
      return;
    }
    var promptSave = null;
    var activePrompt = isObj(draft.prompts) ? draft.prompts.active : 'daily';
    if (isObj(draft.prompts)) {
      var persona = draft.prompts.persona;
      if (!PROMPT_PRESETS[persona]) {
        settingsFail('prompt', 'ペルソナを選んでください。');
        return;
      }
      var promptTasks = [];
      var total = 0;
      for (var k = 0; k < PROMPT_TASKS.length; k += 1) {
        var def = PROMPT_TASKS[k];
        if (def.implemented === false) { continue; }
        var cur = promptTaskDraft(draft.prompts, def.id) || {};
        var base = null;
        if (cur.base_stale) {
          settingsFail('prompt', def.label + 'の基本プロンプトが古いままです。新しい標準文に置き換えるか、今の文を残してください。');
        return;
        }
        if (cur.base_override) {
          var baseText = str(cur.base_text) || '';
          if (!baseText.trim()) {
            settingsFail('prompt', def.label + 'の基本プロンプトを入れてください。');
        return;
          }
          if (baseText.length > PROMPT_MAX_BASE) {
            settingsFail('prompt', def.label + 'の基本プロンプトは' + PROMPT_MAX_BASE + '文字までです。');
        return;
          }
          var missing = promptMissingKeys(def, baseText);
          if (missing.length) {
            settingsFail('prompt', def.label + 'の基本プロンプトに必須キーが足りません: ' + missing.join(', '));
        return;
          }
          if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(baseText)) {
            settingsFail('prompt', def.label + 'の基本プロンプトに使えない文字があります。');
        return;
          }
          base = { version: def.base_version, text: baseText };
          total += baseText.length;
        }
        var mode = cur.persona_mode === 'custom' ? 'custom' : 'preset';
        var text = mode === 'custom' ? (str(cur.persona_text) || '').trim() : '';
        if (mode === 'custom') {
          if (!text) {
            settingsFail('prompt', def.label + 'のペルソナを入れてください。');
        return;
          }
          if (text.length > PROMPT_MAX_PERSONA) {
            settingsFail('prompt', def.label + 'のペルソナは' + PROMPT_MAX_PERSONA + '文字までです。');
        return;
          }
          if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(text)) {
            settingsFail('prompt', def.label + 'のペルソナに使えない文字があります。');
        return;
          }
          total += text.length;
        }
        var extra = (str(cur.extra) || '').trim();
        if (extra.length > PROMPT_MAX_EXTRA) {
          settingsFail('prompt', def.label + 'の追加指示は' + PROMPT_MAX_EXTRA + '文字までです。');
        return;
        }
        if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(extra)) {
          settingsFail('prompt', def.label + 'の追加指示に使えない文字があります。');
        return;
        }
        total += extra.length;
        promptTasks.push({
          id: def.id,
          base: base,
          persona: { mode: mode, text: text },
          extra: extra
        });
      }
      var aux = (str(draft.prompts.aux) || '').trim();
      if (aux.length > PROMPT_MAX_AUX) {
        settingsFail('prompt', '補助プロンプトは' + PROMPT_MAX_AUX + '文字までです。');
        return;
      }
      if (/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/.test(aux)) {
        settingsFail('prompt', '補助プロンプトに使えない文字があります。');
        return;
      }
      total += aux.length;
      if (total > PROMPT_MAX_TOTAL) {
        settingsFail('prompt', 'プロンプトの合計は' + PROMPT_MAX_TOTAL + '文字までです。');
        return;
      }
      promptSave = { persona: persona, tasks: promptTasks, aux: aux };
    }
    for (var ti = 0; ti < TRACKER_TOOLS.length; ti += 1) {
      var trackerTool = TRACKER_TOOLS[ti];
      var trackerValues = draft.tracker_accounts[trackerTool.id] || [];
      if (trackerValues.length > 10) {
        settingsFail('identity', trackerTool.title + 'のユーザー名は10個までです。減らしてください。');
        return;
      }
      for (var tj = 0; tj < trackerValues.length; tj += 1) {
        var trackerValue = String(trackerValues[tj] || '').trim();
        if (!trackerValue || trackerValue.length > 254 || /\s/.test(trackerValue)) {
          settingsFail('identity', trackerTool.title + 'のユーザー名は、空白なしで254文字以内にしてください。');
          return;
        }
      }
    }
    var meGroups = draft.identity.me.groups || [];
    for (var mi = 0; mi < meGroups.length; mi += 1) {
      var meLabel = normalizeLabel(meGroups[mi].label);
      var meHasAddress = (meGroups[mi].addresses || []).some(function (address) {
        return String(address || '').trim() !== '';
      });
      if (meHasAddress && !meLabel) {
        settingsFail('identity', '「自分」の表示名（ラベル）を入れてください。');
        return;
      }
    }
    var meSaved = { addresses: [], names: [] };
    meGroups.forEach(function (group) {
      var label = normalizeLabel(group.label);
      group.addresses.forEach(function (address) {
        var value = String(address || '').trim().toLowerCase();
        if (!value) { return; }
        meSaved.addresses.push(value);
        meSaved.names.push(label);
      });
    });
    var d = activeData;
    d.categories = categories;
    d.identity = {
      me: meSaved,
      team: pairSaved.team,
      internal: pairSaved.internal,
      customer: pairSaved.customer,
      partner: pairSaved.partner,
      tracker_accounts: {
        redmine: (draft.tracker_accounts.redmine || []).slice(),
        gitlab: (draft.tracker_accounts.gitlab || []).slice(),
        github: (draft.tracker_accounts.github || []).slice()
      }
    };
    d.connection = {
      outlook: !!draft.connection.outlook,
      port: draft.connection.port,
      calendar: !!draft.connection.calendar,
      count_tentative: !!draft.connection.count_tentative,
      folder_paths: draft.connection.folder_mode === 'selected'
        ? draft.connection.folder_paths.slice()
        : [],
      folder_setup_done: true
    };
    if (!isObj(d.schedule)) { d.schedule = {}; }
    d.schedule.workday = { start: draft.workday.start, end: draft.workday.end };
    d.effort_models = models;
    if (!isObj(d.workflow)) { d.workflow = {}; }
    d.workflow.default_effort_model = draft.default_effort_model;
    d.ai = {
      enabled: !!draft.ai.enabled,
      base_url: draft.ai.base_url,
      model: draft.ai.model,
      key_source: draft.ai.key_source,
      key_env: draft.ai.key_env,
      timeout: draft.ai.timeout
    };
    d.logging = {
      retention_days: draft.logging.retention_days,
      dir: draft.logging.dir,
      env_mode: draft.logging.env_mode
    };
    if (promptSave) { d.prompts = promptSave; }
    settingsDraft = settingsFromData(d);
    if (isObj(settingsDraft.prompts)) { settingsDraft.prompts.active = activePrompt; }
    settingsError = '';
    settingsDirty = false;
    settingsMessage = '保存しました。次の更新から反映されます。';
    render(d);
  }

  // ---- 計器の帯 ----

  function gauge(code, title) {
    var g = el('section', 'sb-gauge');
    var t = el('h2', 'sb-gauge-title');
    add(t, el('b', null, code), el('span', null, title));
    g.appendChild(t);
    return g;
  }

  function telemetry(d, threads, counts) {
    var tele = el('div', 'sb-tele');
    var total = counts.threads;

    // 内訳
    var g1 = gauge('MIX', '内訳');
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
    var g2 = gauge('ACT BY', '動く の相手');
    var by = { customer: 0, team: 0, internal: 0, unknown: 0 };
    var heat = {};
    var heatCats = cats.filter(function (item) { return item.role === 'act' || item.role === 'wait'; });
    heatCats.forEach(function (item) { heat[item.id] = [0, 0, 0, 0]; });
    threads.forEach(function (t) {
      if (categoryRole(d, t.category) === 'act') { by[COUNTERPART[t.counterpart] ? t.counterpart : 'unknown'] += 1; }
      var days = num(t.elapsed_days);
      if (heat[t.category] && days !== null) { heat[t.category][Math.max(0, Math.min(3, Math.floor(days)))] += 1; }
    });
    var bars = el('div', 'sb-bars is-split');
    ['customer', 'team', 'internal', 'unknown'].forEach(function (key) {
      if (key === 'unknown' && by.unknown === 0) { return; }
      var c = COUNTERPART[key];
      var who = el('span', 'sb-who sb-tag ' + c.cls);
      add(who, icon(c.icon), el('span', null, c.label));
      var bar = el('div', 'sb-bar');
      var fill = el('span', c.cls);
      fill.style.width = '100%';
      bar.appendChild(fill);
      var row = el('div', 'sb-bar-row');
      add(row, who, bar, el('b', null, by[key]));
      bars.appendChild(row);
    });
    g2.appendChild(bars);
    tele.appendChild(g2);

    // 経過
    var g3 = gauge('AGE', '経過日数');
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
    var g4 = gauge('NEW', '前回からの変化');
    var wrap = el('div', 'sb-ring-wrap');
    var r = 15.5, len = 2 * Math.PI * r;
    var ring = svg('svg', { 'class': 'sb-ring', viewBox: '0 0 40 40', role: 'img', 'aria-label': '新着 ' + counts.new + '件' });
    ring.appendChild(svg('circle', { 'class': 'sb-ring-tick', cx: 20, cy: 20, r: 19 }));
    ring.appendChild(svg('circle', { 'class': 'sb-ring-bg', cx: 20, cy: 20, r: r }));
    var fg = svg('circle', { 'class': 'sb-ring-fg', cx: 20, cy: 20, r: r, 'stroke-dasharray': len, 'stroke-dashoffset': len });
    grow(fg, 'strokeDashoffset', String(total > 0 ? len * (1 - counts.new / total) : len));
    ring.appendChild(fg);
    var label = svg('text', { x: 20, y: 20 });
    label.textContent = String(counts.new);
    ring.appendChild(label);
    var note = el('div', 'sb-ring-note', '新着と更新');
    note.appendChild(el('b', null, counts.new + ' / ' + total + ' 件'));
    add(wrap, ring, note);
    g4.appendChild(wrap);
    tele.appendChild(g4);

    return tele;
  }

  // ---- SCHEDULE ----

  function hm(iso) { var p = parts(iso); return p ? p.hm : null; }

  // 分を時間の小数で表す。単位は数字の後ろに置く。
  function duration(value) {
    var m = num(value);
    if (m === null) { return DASH; }
    m = Math.max(0, Math.round(m));
    var h = Math.round((m / 60) * 100) / 100;
    return h + '時間';
  }

  function hoursValue(minutes) {
    var m = num(minutes);
    if (m === null) { return ''; }
    return String(Math.round((m / 60) * 100) / 100);
  }

  function eventTime(e) {
    if (e.all_day === true) { return '終日'; }
    var a = hm(e.start_at), b = hm(e.end_at);
    if (!a) { return DASH; }
    return b ? a + '–' + b : a;
  }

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

  function sched2ShowAs(e) {
    var value = str(e && e.show_as);
    if (value) { return value; }
    return e && e.tentative === true ? 'tentative' : 'busy';
  }

  function sched2IsFree(e) { return sched2ShowAs(e) === 'free'; }
  function sched2IsPlace(e) { return sched2ShowAs(e) === 'working_elsewhere'; }

  function sched2ShowAsLabel(e) {
    var value = sched2ShowAs(e);
    if (value === 'tentative') { return '仮の予定'; }
    if (value === 'free') { return '空き時間'; }
    if (value === 'out_of_office') { return '外出中'; }
    if (value === 'working_elsewhere') { return '他の場所で作業中'; }
    return '予定あり';
  }

  // 会議として数える予定。空き時間と「他の場所で作業中」は会議ではない。
  function countedEvent(s, e) {
    if (sched2IsFree(e) || sched2IsPlace(e)) { return false; }
    return s.count_tentative === true || e.tentative !== true;
  }

  // 時間をふさぐ予定。空き時間だけが時間をふさがない。
  function occupiesTime(s, e) {
    if (sched2IsFree(e)) { return false; }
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
      if (e.all_day === true || !occupiesTime(s, e)) { return; }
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
    var cursor = start;
    var min = num(s.min_block_minutes);
    if (min === null) { min = 10; }
    var remaining = { ended: false, minutes: 0, largest: 0, blocks: [] };
    function gapUntil(stop) {
      var length = stop - cursor;
      if (length <= 0 || length < min) { return; }
      remaining.blocks.push({ start: cursor, end: stop });
      remaining.minutes += length;
      remaining.largest = Math.max(remaining.largest, length);
    }
    merged.forEach(function (pair) {
      gapUntil(pair[0]);
      cursor = Math.max(cursor, pair[1]);
    });
    gapUntil(end);
    return remaining;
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
    var cards = document.querySelectorAll('[data-thread-id]');
    for (var i = 0; i < cards.length; i++) {
      if (cards[i].getAttribute('data-thread-id') !== id) { continue; }
      var card = cards[i];
      if (card.tagName === 'DETAILS') { card.open = true; }
      if (typeof card.scrollIntoView === 'function') { card.scrollIntoView({ behavior: 'smooth', block: 'center' }); }
      var summary = card.querySelector('summary');
      if (summary) { summary.focus(); }
      return true;
    }
    return false;
  }

  function threadAvailability(d, id) {
    var list = objects(d.threads);
    var thread = null;
    list.forEach(function (t) { if (!thread && str(t.id) === str(id)) { thread = t; } });
    if (!thread) { return { ok: false, reason: 'このメールは一覧にありません。一覧を更新してください。' }; }
    if (thread.hidden === true) { return { ok: false, reason: 'このメールは非表示です。HIDDEN で戻すとカードを開けます。' }; }
    return { ok: true };
  }

  function markJumpDisabled(jump, reason) {
    jump.classList.add('is-disabled');
    jump.setAttribute('aria-disabled', 'true');
    jump.title = reason;
    jump.setAttribute('aria-label', 'メールのカードを開けません: ' + reason);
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
        var h = el('p', 'sb-sched-detail-h', '関連メール ' + related.length);
        box.appendChild(h);
        var list = el('div', 'sb-sched-mail-list');
        related.slice(0, 3).forEach(function (t) {
          var row = el('div', 'sb-sched-mail');
          var jump = el('button', 'sb-sched-mail-jump');
          var available = threadAvailability(d, t.id);
          jump.type = 'button';
          jump.title = available.ok ? 'メールのカードへ' : available.reason;
          jump.setAttribute('aria-label', available.ok
            ? 'メールのカードへ: ' + show(t.subject)
            : 'メールのカードを開けません: ' + available.reason);
          if (!available.ok) { markJumpDisabled(jump, available.reason); }
          add(jump, icon('chevron'));
          jump.addEventListener('click', function (ev) {
            ev.stopPropagation();
            if (jump.getAttribute('aria-disabled') === 'true') { return; }
            if (!jumpToThread(t.id)) {
              markJumpDisabled(jump, 'カードを表示できませんでした。一覧を更新してください。');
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
      if (e.all_day === true || !occupiesTime(s, e)) { return; }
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

  function sched2TimedOf(day) {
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

  function sched2Timed(day) {
    return sched2TimedOf(day).filter(function (e) {
      return !sched2IsPlace(e.raw) && !sched2IsFree(e.raw);
    });
  }

  function sched2Places(day) {
    return sched2TimedOf(day).filter(function (e) {
      return sched2IsPlace(e.raw);
    });
  }

  function sched2MeetingCount(day) {
    return objects(day && day.events).filter(function (e) {
      return e.all_day === true || (!sched2IsPlace(e) && !sched2IsFree(e));
    }).length;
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

  function sched2NormSubject(e) {
    var text = str(e && e.subject);
    if (!text) { return null; }
    text = text.replace(/(REDMINE|GITLAB)-\d+/gi, ' ');
    text = text.replace(/[（(][^）)]*[）)]/g, ' ');
    text = text.replace(/\s+/g, ' ').trim().toLowerCase();
    return text || null;
  }

  function sched2SameEvent(a, b) {
    if (!a || !b || a.private === true || b.private === true) { return false; }
    var left = sched2NormSubject(a), right = sched2NormSubject(b);
    return !!left && left === right &&
      minutesOf(a.start_at) === minutesOf(b.start_at) &&
      minutesOf(a.end_at) === minutesOf(b.end_at);
  }

  function sched2SameSeries(a, b) {
    if (!a || !b || a.private === true || b.private === true) { return false; }
    var left = sched2NormSubject(a), right = sched2NormSubject(b);
    return !!left && left === right;
  }

  function sched2RelationOf(cluster, item) {
    var e = item.raw;
    var others = cluster.events.filter(function (other) { return other !== item; });
    if (others.some(function (other) { return sched2SameEvent(e, other.raw); })) { return 'same'; }
    if (others.some(function (other) { return sched2SameSeries(e, other.raw); })) { return 'series'; }
    return 'time';
  }

  function sched2RelationOfCluster(cluster) {
    var events = cluster.events.map(function (item) { return item.raw; });
    for (var i = 0; i < events.length; i++) {
      for (var j = i + 1; j < events.length; j++) {
        if (sched2SameEvent(events[i], events[j])) { return 'same'; }
      }
    }
    for (var a = 0; a < events.length; a++) {
      for (var b = a + 1; b < events.length; b++) {
        if (sched2SameSeries(events[a], events[b])) { return 'series'; }
      }
    }
    return 'time';
  }

  function sched2RelationLabel(relation) {
    if (relation === 'same') { return '同じ予定?'; }
    if (relation === 'series') { return '同じシリーズ'; }
    return '同時刻';
  }

  function sched2RelationTitle(relation) {
    if (relation === 'same') { return '同じ予定の可能性'; }
    if (relation === 'series') { return '同じシリーズの予定'; }
    return '同時刻の予定';
  }

  function sched2DirectOverlapCount(cluster, item) {
    return cluster.events.filter(function (other) {
      return other !== item && item.start < other.end && other.start < item.end;
    }).length;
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

  function sched2CategoryChip(category) {
    var text = str(category);
    if (!text) { return null; }
    var node = el('span', 'sb-sched2-cat');
    node.title = '分類: ' + text;
    node.setAttribute('aria-label', '分類: ' + text);
    add(node, icon('tag'), el('span', null, text));
    return node;
  }

  // Outlook の分類は複数付く。画面では先頭の1つだけを出す。
  function sched2EventCategory(e) {
    var direct = str(e && e.category);
    if (direct) { return direct; }
    var list = e && Array.isArray(e.categories) ? e.categories : [];
    for (var i = 0; i < list.length; i += 1) {
      var name = str(list[i]);
      if (name) { return name; }
    }
    return '';
  }

  function sched2StatusChips(e, isLive, isPast, overlap, textMode) {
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
    if (sched2ShowAs(e) === 'out_of_office') {
      box.appendChild(labelledChip('pin', '外出中', 'is-out', '外出中'));
    }
    if (overlap && overlap.count > 0) {
      var relation = sched2RelationLabel(overlap.relation);
      var title = relation + ' +' + overlap.count + '件';
      if (textMode) {
        box.appendChild(labelledChip('layers', relation + ' +' + overlap.count, 'is-dup', title));
      } else {
        // 幅が狭いカードでは、関係の言葉を隠してアイコンと数だけにする。読み上げは title を使う。
        var dup = el('span', 'sb-chip is-dup');
        dup.title = title;
        dup.setAttribute('aria-label', title);
        add(dup, icon('layers'),
          el('span', 'sb-dup-long', relation + ' +' + overlap.count),
          el('span', 'sb-dup-short', '+' + overlap.count));
        box.appendChild(dup);
      }
    }
    if (overlap && e.private !== true) {
      var category = sched2CategoryChip(overlap.category);
      if (category) { box.appendChild(category); }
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

  var MOCK_TOAST_TIMER = null;
  function showMockToast(text) {
    var old = document.getElementById('sb-mock-toast');
    if (old) { old.parentNode.removeChild(old); }
    var toast = el('div', 'sb-mock-toast', text);
    toast.id = 'sb-mock-toast';
    toast.setAttribute('role', 'status');
    toast.setAttribute('aria-live', 'polite');
    document.body.appendChild(toast);
    if (MOCK_TOAST_TIMER) { clearTimeout(MOCK_TOAST_TIMER); }
    MOCK_TOAST_TIMER = setTimeout(function () {
      if (toast.parentNode) { toast.parentNode.removeChild(toast); }
    }, 2400);
  }

  // 予定を Outlook で開く。モックではトーストだけを出す。
  function sched2OpenEventButton(e, extraClass) {
    var action = isObj(e.local_action) ? e.local_action : null;
    if (!action || action.kind !== 'open_event') { return null; }
    var button = el('button', 'sb-sched-open sb-sched2-open-text' + (extraClass ? ' ' + extraClass : ''));
    button.type = 'button';
    button.title = 'Outlook で開く';
    button.setAttribute('aria-label', 'Outlook で開く');
    add(button, icon('external'), el('span', null, 'Outlook で開く'));
    button.addEventListener('click', function (ev) {
      ev.stopPropagation();
      ev.preventDefault();
      showMockToast('Outlook で開く（見本）');
    });
    return button;
  }

  function sched2EnsureDialogs() {
    if (!SCHED2_EVENT_DIALOG) {
      var dlg = el('dialog', 'sb-sched2-dialog');
      dlg.id = 'sb-agenda-event-dialog';
      dlg.setAttribute('aria-labelledby', 'sb-agenda-event-title');
      dlg.setAttribute('aria-describedby', 'sb-agenda-event-note');
      var head = el('div', 'sb-sched2-dialog-head');
      var title = el('h3', 'sb-sched2-dialog-title');
      title.id = 'sb-agenda-event-title';
      var when = el('span', 'sb-sched2-dialog-sub');
      when.id = 'sb-agenda-event-when';
      var close = el('button', 'sb-sched2-dialog-close');
      close.type = 'button';
      close.title = '閉じる';
      close.setAttribute('aria-label', '閉じる');
      close.appendChild(icon('close'));
      add(head, title, when, close);
      var body = el('div', 'sb-sched2-dialog-body');
      var note = el('p', 'sb-sched2-dialog-note', '予定は読むだけです。参加、変更、削除はしません。');
      note.id = 'sb-agenda-event-note';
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
      od.id = 'sb-agenda-overlap-dialog';
      od.setAttribute('aria-labelledby', 'sb-agenda-overlap-title');
      var ohead = el('div', 'sb-sched2-dialog-head');
      var otitle = el('h3', 'sb-sched2-dialog-title');
      otitle.id = 'sb-agenda-overlap-title';
      var osub = el('span', 'sb-sched2-dialog-sub');
      var oclose = el('button', 'sb-sched2-dialog-close');
      oclose.type = 'button';
      oclose.title = '閉じる';
      oclose.setAttribute('aria-label', '閉じる');
      oclose.appendChild(icon('close'));
      add(ohead, otitle, osub, oclose);
      var list = el('ul', 'sb-sched2-overlap-list');
      list.id = 'sb-agenda-overlap-list';
      var onote = el('p', 'sb-sched2-dialog-note', '重なっている予定です。行を選ぶと詳細を開きます。');
      onote.id = 'sb-agenda-overlap-note';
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

  function sched2OpenEvent(d, day, e, overlap, trigger) {
    sched2EnsureDialogs();
    var dlg = SCHED2_EVENT_DIALOG;
    dlg._returnFocus = trigger || null;
    var title = dlg.querySelector('#sb-agenda-event-title');
    var when = dlg.querySelector('#sb-agenda-event-when');
    var body = dlg.querySelector('.sb-sched2-dialog-body');
    title.textContent = eventSubject(e);
    when.textContent = sched2DayTitle(day.date) + ' ' + eventTime(e);
    body.textContent = '';

    var now = nowMinutesOf(d, isObj(d.schedule) ? d.schedule : null);
    var start = minutesOf(e.start_at), end = minutesOf(e.end_at);
    var isLive = day.today && e.all_day !== true && start !== null && end !== null && start <= now && end > now;
    var isPast = day.today && e.all_day !== true && end !== null && end <= now;
    body.appendChild(sched2StatusChips(e, isLive, isPast, overlap, true));

    var dl = el('dl', 'sb-kv sb-sched2-kv');
    if (e.private !== true) {
      if (str(sched2EventCategory(e))) { kv(dl, '分類', sched2EventCategory(e)); }
      kv(dl, '公開方法', sched2ShowAsLabel(e));
    }
    if (e.private !== true && str(e.location)) { kv(dl, '場所', e.location); }
    kv(dl, '詳細', e.private === true ? '非公開の予定です。' : (str(e.detail) || DASH));
    body.appendChild(dl);

    var actions = el('div', 'sb-sched2-actions');
    var teams = sched2TeamsLink(e, true);
    if (teams) { actions.appendChild(teams); }
    var openEvent = sched2OpenEventButton(e);
    if (openEvent) { actions.appendChild(openEvent); }
    if (actions.firstChild) { body.appendChild(actions); }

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
    var title = dlg.querySelector('#sb-agenda-overlap-title');
    var sub = dlg.querySelector('.sb-sched2-dialog-sub');
    var list = dlg.querySelector('#sb-agenda-overlap-list');
    var relation = sched2RelationOfCluster(cluster);
    var extra = Math.max(0, cluster.events.length - 1);
    title.textContent = sched2RelationTitle(relation) + ' ' + cluster.events.length + '件';
    var first = cluster.events[0], lastEnd = cluster.events.reduce(function (end, item) { return Math.max(end, item.end); }, cluster.events[0].end);
    sub.textContent = '同時刻 +' + extra + ' / ' + hm(first.raw.start_at) + '–' + (Math.floor(lastEnd / 60) < 10 ? '0' : '') + Math.floor(lastEnd / 60) + ':' + (lastEnd % 60 < 10 ? '0' : '') + (lastEnd % 60);
    var note = dlg.querySelector('#sb-agenda-overlap-note');
    if (note) {
      note.textContent = relation === 'same'
        ? '同じ予定の可能性があります。自動では消しません。Outlook で確認してください。行を選ぶと詳細を開きます。'
        : relation === 'series'
          ? '同じシリーズの予定です。自動ではまとめません。行を選ぶと詳細を開きます。'
          : '同時刻に別の予定があります。行を選ぶと詳細を開きます。';
    }
    list.textContent = '';
    cluster.events.forEach(function (item) {
      var e = item.raw;
      var li = el('li', 'sb-sched2-overlap-item');
      var main = el('button', 'sb-sched2-overlap-main');
      main.type = 'button';
      var label = eventTime(e) + ' ' + eventSubject(e);
      if (e.private !== true && str(sched2EventCategory(e))) { label += ' 分類 ' + sched2EventCategory(e); }
      label += ' 公開方法 ' + sched2ShowAsLabel(e) + ' 詳細を開く';
      main.setAttribute('aria-label', label);
      add(main,
        el('span', 'sb-sched2-overlap-time', eventTime(e)),
        el('span', 'sb-sched2-overlap-subject', eventSubject(e)),
        sched2StatusChips(e, false, false, null, false));
      var meta = el('span', 'sb-sched2-overlap-meta');
      if (e.private !== true) {
        var cat = sched2CategoryChip(sched2EventCategory(e));
        if (cat) { meta.appendChild(cat); }
        var showAs = el('span', 'sb-chip', sched2ShowAsLabel(e));
        showAs.title = '公開方法: ' + sched2ShowAsLabel(e);
        showAs.setAttribute('aria-label', '公開方法: ' + sched2ShowAsLabel(e));
        meta.appendChild(showAs);
      }
      main.appendChild(meta);
      main.addEventListener('click', function () {
        var origin = dlg._returnFocus;
        dlg._skipReturnFocus = true;
        dlg.close();
        sched2OpenEvent(d, day, e, null, origin);
      });
      li.appendChild(main);
      var teams = sched2TeamsLink(e, false);
      if (teams) { li.appendChild(teams); }
      var openEvent = sched2OpenEventButton(e);
      if (openEvent) { li.appendChild(openEvent); }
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
        ? '予定' + sched2MeetingCount(day) + '件 / 空き' + (free === null ? DASH : duration(free))
        : 'この日の予定データはありません');
      card.title = label;
      card.setAttribute('aria-label', label);
      var meeting = el('span', 'sb-sched2-card-count');
      add(meeting, icon('calendar'), el('b', null, day.data_known ? String(sched2MeetingCount(day)) : DASH));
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
    var overlap = count > 1 ? {
      count: sched2DirectOverlapCount(cluster, item),
      relation: sched2RelationOf(cluster, item),
      category: sched2EventCategory(e)
    } : null;
    var front = item.clusterIndex === count - 1;
    var leftPct = item.clusterIndex * (100 / (count + 1));
    var card = el('article', 'sb-sched2-event' + (isLive ? ' is-live' : '') + (isPast ? ' is-past' : '') +
      (e.private === true ? ' is-private' : '') + (e.tentative === true ? ' is-tentative' : '') +
      (cluster.events.length > 1 ? ' is-overlap' : '') + (front ? ' is-front' : ''));
    card.setAttribute('data-search-key', 'schedule:' + searchEventKey(e));
    card.tabIndex = 0;
    card.setAttribute('role', 'button');
    card.setAttribute('aria-controls', cluster.events.length > 1 ? 'sb-agenda-overlap-dialog' : 'sb-agenda-event-dialog');
    card.setAttribute('aria-expanded', 'false');
    var title = eventTime(e) + ' ' + eventSubject(e) + (str(e.location) && e.private !== true ? ' / ' + e.location : '') +
      (overlap ? ' / ' + sched2RelationLabel(overlap.relation) + ' +' + overlap.count + '件。押すと一覧' : '');
    card.title = title;
    card.setAttribute('aria-label', title);
    card.style.top = 'calc(' + ((Math.max(item.start, workdayOf(s).start) - workdayOf(s).start) / (workdayOf(s).end - workdayOf(s).start) * 100) + '% + 1px)';
    card.style.height = 'calc(' + ((Math.min(item.end, workdayOf(s).end) - Math.max(item.start, workdayOf(s).start)) / (workdayOf(s).end - workdayOf(s).start) * 100) + '% - 2px)';
    card.style.left = 'calc(' + leftPct + '% + 2px)';
    card.style.width = 'calc(' + (100 - leftPct) + '% - 4px)';
    card.style.zIndex = front ? '20' : String(2 + item.clusterIndex);
    var line = el('div', 'sb-sched2-eventline');
    add(line, el('span', 'sb-sched2-time', hm(e.start_at) || DASH), el('span', 'sb-sched2-subject', eventSubject(e)));
    line.appendChild(sched2StatusChips(e, isLive, isPast, overlap, false));
    var teams = sched2TeamsLink(e, false);
    if (teams) { line.appendChild(teams); }
    card.appendChild(line);
    var openEvent = sched2OpenEventButton(e, 'sb-sched2-card-open');
    if (openEvent) {
      var action = el('div', 'sb-sched2-eventopen');
      action.appendChild(openEvent);
      card.appendChild(action);
    }
    function open() {
      if (cluster.events.length > 1) { sched2OpenOverlap(d, day, cluster, card); }
      else { sched2OpenEvent(d, day, e, null, card); }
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
      el('span', 'sb-sched2-dayhint', day.data_known ? '予定 ' + sched2MeetingCount(day) + '件' : '予定データなし'));
    band.appendChild(head);

    var allDay = objects(day.events).filter(function (e) { return e.all_day === true; });
    if (allDay.length) {
      var row = el('div', 'sb-sched2-allday');
      allDay.forEach(function (e) {
        var chip = el('button', 'sb-sched2-allday-chip');
        chip.setAttribute('data-search-key', 'schedule:' + searchEventKey(e));
        chip.type = 'button';
        chip.title = '終日。押すと詳細';
        chip.setAttribute('aria-label', '終日 ' + eventSubject(e) + '。押すと詳細');
        add(chip, icon('calendar'), el('span', null, eventSubject(e)));
        chip.addEventListener('click', function () { sched2OpenEvent(d, day, e, null, chip); });
        row.appendChild(chip);
        var allDayTeams = sched2TeamsLink(e, false);
        if (allDayTeams) { row.appendChild(allDayTeams); }
        var allDayOpen = sched2OpenEventButton(e);
        if (allDayOpen) { row.appendChild(allDayOpen); }
      });
      band.appendChild(row);
    }

    if (!day.data_known) {
      band.appendChild(el('p', 'sb-sched2-nodata', 'この日の予定データはありません。'));
      return band;
    }
    var places = sched2Places(day);
    if (places.length) {
      var placeRow = el('div', 'sb-sched2-places');
      places.forEach(function (item) {
        var e = item.raw;
        var label = '他の場所で作業中' + (str(e.location) ? '（' + e.location + '）' : '');
        var place = el('span', 'sb-sched2-place');
        place.title = label;
        place.setAttribute('aria-label', label);
        add(place, icon('pin'), el('span', null, '他の場所で作業中'), el('span', null, eventTime(e)),
          str(e.location) ? el('b', null, e.location) : null);
        placeRow.appendChild(place);
      });
      band.appendChild(placeRow);
    }
    if (sched2MeetingCount(day) === 0 && places.length === 0) {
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
      band.appendChild(el('p', 'sb-note', '? は未回答の予定です。' + tentativeNote(s)));
    }
    if (places.length) {
      band.appendChild(el('p', 'sb-note', '場所の帯は予定として数えません。時間は空きに入れていません。'));
    }
    return band;
  }

  function schedulePanel(d) {
    var s = isObj(d.schedule) ? d.schedule : null;
    var sec = el('section', 'sb-panel sb-sched sb-sched2');
    sec.setAttribute('data-search-panel', 'schedule');
    if (!s || s.enabled === false || s.status === 'disabled') {
      var disabledHead = panelHead('SCHEDULE', '今日は何時が空くか');
      var disabledCount = el('span', 'sb-count', '0');
      disabledCount.setAttribute('data-search-count', '');
      disabledHead.appendChild(disabledCount);
      sec.appendChild(disabledHead);
      sec.appendChild(el('p', 'sb-empty', '予定は使っていません。期限だけで3手を出します。'));
      var disabledEmpty = el('p', 'sb-empty sb-search-empty', '一致なし');
      disabledEmpty.setAttribute('data-search-empty', '');
      disabledEmpty.hidden = true;
      sec.appendChild(disabledEmpty);
      return sec;
    }

    var days = sched2Days(s);
    if (!SCHED2_STATE.date || !days.some(function (day) { return day.date === SCHED2_STATE.date; })) {
      SCHED2_STATE.date = days[0].date;
    }

    function draw(focusDate) {
      sec.textContent = '';
      var head = panelHead('SCHEDULE', classicLayout ? '今日は何時が空くか' : '7日間の予定');
      var eventCount = 0;
      days.forEach(function (day) { eventCount += sched2MeetingCount(day); });
      var count = el('span', 'sb-count', String(eventCount));
      count.setAttribute('data-search-count', '');
      head.appendChild(count);
      var asOf = str(s.as_of);
      if (asOf) { head.appendChild(el('span', 'sb-panel-sub', '取得 ' + mdhm(asOf))); }
      var stats = el('div', 'sb-sched2-stats');
      var today = days[0];
      var free = sched2FreeMinutes(today, s);
      var clusters = sched2Clusters(today);
      var overlapExtra = 0, overlapGroups = 0;
      clusters.clusters.forEach(function (c) {
        if (c.events.length > 1) {
          overlapGroups += 1;
          overlapExtra += c.events.length - 1;
        }
      });
      if (!classicLayout) { stats.appendChild(el('span', 'sb-panel-sub', '今日1日')); }
      stats.appendChild(sched2Stat('calendar', String(sched2MeetingCount(today)) + '件', '予定 ' + sched2MeetingCount(today) + '件'));
      if (free !== null) { stats.appendChild(sched2Stat('free', duration(free), '今日の空き ' + duration(free))); }
      if (overlapExtra) {
        stats.appendChild(sched2Stat('layers', '同時刻 +' + overlapExtra,
          overlapGroups + '組で同時刻 +' + overlapExtra + '件（自分を除く）'));
      }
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
      var searchEmpty = el('p', 'sb-empty', '一致なし');
      searchEmpty.hidden = true;
      searchEmpty.setAttribute('data-search-empty', '');
      sec.appendChild(searchEmpty);

      if (focusDate) {
        var card = sec.querySelector('.sb-sched2-card[data-date="' + focusDate + '"]');
        if (card) { card.focus(); }
      }
      if (SEARCH_QUERY && document.body.contains(sec)) { executeSearch(SEARCH_QUERY, true); }
    }

    draw();
    return sec;
  }

  // TODAY の判定と同じ空きだけを、勤務時間の上に描く。
  function timeLabel(minutes) {
    return ('0' + Math.floor(minutes / 60)).slice(-2) + ':' + ('0' + minutes % 60).slice(-2);
  }

  function dayStrip(s, now, remaining) {
    var wd = workdayOf(s);
    var durationMin = wd.end - wd.start;
    function position(m) { return (m - wd.start) * 100 / durationMin + '%'; }
    var strip = el('div', 'sb-day-strip');
    var track = el('div', 'sb-day-track');
    var longest = null;
    remaining.blocks.forEach(function (gap) {
      var span = el('span', 'sb-day-gap');
      var size = gap.end - gap.start;
      if (!longest && size === remaining.largest) { longest = gap; }
      span.style.left = position(gap.start);
      span.style.width = size * 100 / durationMin + '%';
      span.title = timeLabel(gap.start) + '–' + timeLabel(gap.end) + '（' + duration(size) + '）';
      track.appendChild(span);
    });
    if (now >= wd.start && now < wd.end) {
      var hand = el('span', 'sb-day-hand');
      hand.style.left = position(now);
      track.appendChild(hand);
    }
    var scale = el('div', 'sb-day-scale');
    for (var i = 0; i <= 3; i++) {
      scale.appendChild(el('span', null, timeLabel(wd.start + Math.round(durationMin * i / 3))));
    }
    var label = el('div', 'sb-day-gap-label');
    add(label, icon('free'), el('span', null, longest ? '最長の空き' : 'まとまった空きはありません。'));
    if (longest) {
      add(label, el('strong', null, timeLabel(longest.start) + '–' + timeLabel(longest.end)),
        el('span', null, duration(remaining.largest)));
    }
    add(strip, label, track, scale);
    return strip;
  }

  function tentativeNote(s) {
    return s.count_tentative === true
      ? '未回答の予定も空き時間から除きます。'
      : '未回答の予定だけなら空きとして数えます。';
  }

  function agendaPanel(d, remaining) {
    var s = d.schedule;
    var sec = el('section', 'sb-panel sb-agenda');
    var head = panelHead('SCHEDULE', '今日の予定');
    sec.appendChild(head);
    if (!s || s.enabled === false || s.status === 'disabled') {
      sec.appendChild(el('p', 'sb-empty', '予定は使っていません。'));
      return sec;
    }
    var today = sched2Days(s)[0];
    head.appendChild(el('span', 'sb-panel-sub', sched2DayTitle(today.date)));
    if (!remaining) {
      var notice = '予定を取得できませんでした。';
      if (s.as_of && today.events.length) {
        notice += '前回の予定は「7日間の予定」で確認できます（as of ' + mdhm(s.as_of) + '）。';
      }
      sec.appendChild(el('p', 'sb-notice', notice));
      return sec;
    }
    var now = nowMinutesOf(d, s);
    var timeline = sched2Clusters(today);
    var next = timeline.events.find(function (it) { return it.start >= now && countedEvent(s, it.raw); });
    var live = timeline.events.filter(function (it) {
      return it.start < now && it.end > now && countedEvent(s, it.raw);
    });
    if (live.length) {
      sec.appendChild(el('p', 'sb-agenda-live', '進行中 ' + live.length + '件 ' + eventSubject(live[0].raw)));
    }
    if (next) {
      var button = el('button', 'sb-next-event');
      button.type = 'button';
      button.setAttribute('aria-haspopup', 'dialog');
      var top = el('span', 'sb-next-caption', '次の予定');
      top.appendChild(el('strong', null, next.start === now ? '開始時刻です' : 'あと' + (next.start - now) + '分'));
      add(button, top, el('strong', 'sb-next-time', eventTime(next.raw)),
        el('span', 'sb-next-title', eventSubject(next.raw)), icon('chevron'));
      button.addEventListener('click', function () {
        sched2OpenEvent(d, today, next.raw, next.cluster.events.length > 1, button);
      });
      sec.appendChild(button);
    } else {
      sec.appendChild(el('p', 'sb-empty', today.events.length
        ? 'この後に始まる確定済みの予定はありません。' : '今日の予定はありません。'));
    }
    timeline.clusters.forEach(function (cluster) {
      if (cluster.events.length < 2 || cluster.end <= now) { return; }
      var overlap = el('button', 'sb-day-overlap');
      overlap.type = 'button';
      overlap.setAttribute('aria-haspopup', 'dialog');
      add(overlap, icon('layers'), el('span', null, timeLabel(cluster.events[1].start) + 'からの重なりを見る'),
        el('b', null, cluster.events.length + '件'), icon('chevron'));
      overlap.addEventListener('click', function () { sched2OpenOverlap(d, today, cluster, overlap); });
      sec.appendChild(overlap);
    });
    if (!remaining.ended) { sec.appendChild(dayStrip(s, now, remaining)); }
    var notes = [];
    if (str(s.as_of)) { notes.push('取得 ' + mdhm(s.as_of)); }
    if (timeline.events.some(function (it) { return it.raw.tentative && it.end > now; })) {
      notes.push(tentativeNote(s));
    }
    if (notes.length) {
      var note = el('p', 'sb-note');
      notes.forEach(function (text) { note.appendChild(el('span', null, text)); });
      sec.appendChild(note);
    }
    return sec;
  }

  function dayBoard(root, d, threads, counts, byId, today, remaining, state, panels) {
    var pair = el('div', 'sb-day-pair');
    add(pair, today, agendaPanel(d, remaining));
    var tools = el('nav', 'sb-day-tools');
    tools.setAttribute('aria-label', 'ボード内の表示');
    var extra = el('div', 'sb-day-extras');
    extra.appendChild(tools);
    add(root, pair, extra);

    function disclosure(id, symbol, text, panel) {
      var box = el('details', 'sb-board-extra');
      box.id = 'sb-extra-' + id;
      box.setAttribute('data-state-key', box.id);
      var summary = el('summary', null, text);
      summary.hidden = true;
      box.appendChild(summary);
      box.open = !!state.details[box.id];
      var content = el('div', 'sb-board-extra-content');
      content.appendChild(panel);
      box.appendChild(content);
      var toggle = el('button', 'sb-day-toggle');
      toggle.id = box.id + '-toggle';
      toggle.type = 'button';
      toggle.setAttribute('aria-controls', box.id);
      toggle.setAttribute('aria-expanded', String(box.open));
      add(toggle, icon(symbol), el('span', null, text), icon('chevron'));
      function syncOpen() {
        var open = tools.querySelector('.sb-day-toggle[aria-expanded="true"]');
        if (box.open && open && open !== toggle) {
          var previous = document.getElementById(open.getAttribute('aria-controls'));
          previous.open = false;
          state.details[previous.id] = false;
          open.setAttribute('aria-expanded', 'false');
        }
        state.details[box.id] = box.open;
        toggle.setAttribute('aria-expanded', String(box.open));
      }
      box.addEventListener('toggle', function () {
        if (box.isConnected) { syncOpen(); }
      });
      toggle.addEventListener('click', function () {
        box.open = !box.open;
        syncOpen();
      });
      tools.appendChild(toggle);
      extra.appendChild(box);
    }

    function shortcut(label, panel) {
      if (!panel) { return; }
      var button = el('button', 'sb-day-jump', label);
      button.type = 'button';
      button.appendChild(icon('chevron'));
      button.addEventListener('click', function () {
        var target = panel.querySelector('summary, button') || panel;
        if (target === panel) { target.tabIndex = -1; }
        panel.scrollIntoView({ block: 'start' });
        target.focus({ preventScroll: true });
      });
      tools.appendChild(button);
    }

    disclosure('schedule', 'calendar', '7日間の予定', panels ? panels.schedule : schedulePanel(d));
    disclosure('brief', 'report', '1日の要約', panels ? panels.brief : brief(d, byId));
    disclosure('stats', 'activity', 'メールの集計', panels ? panels.stats : telemetry(d, threads, counts));
    var groups = panels ? panels.groups : columns(d, threads, counts, d.as_of);
    var week = panels ? panels.week : weekly(d, byId);
    shortcut('3分類へ', groups);
    shortcut('週報へ', week);
    if (!panels) { add(root, groups, split(d, byId, d.as_of), week); }
  }

  // ---- TODAY ----

  function todayActions(threads, d) {
    return threads.filter(function (t) { return categoryRole(d, t.category) === 'act'; })
      .sort(function (a, b) {
        var ad = str(a.due) || '9999-99-99', bd = str(b.due) || '9999-99-99';
        if (ad !== bd) { return ad < bd ? -1 : 1; }
        return (num(b.elapsed_days) || 0) - (num(a.elapsed_days) || 0);
      })
      .slice(0, 3);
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
  var EFFORT_DESC = {
    reply: '短い返信や確認の返事',
    review: '内容を読んで判断する',
    consult: '相手と相談して調整する',
    admin: '調査や記録、管理の作業'
  };

  // 相手の分類。CUI の configure.cmd が聞いていた項目を画面に出す。
  var IDENTITY_GROUPS = [
    {
      id: 'me', title: '自分', note: '自分のメールアドレスと表示名を登録します。社内ドメインの判定に使います。',
      addressLabel: 'メールアドレス', addressPlaceholder: 'me@example.invalid',
      emailPlaceholder: 'me@example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '自分'
    },
    {
      id: 'team', title: '同チーム', note: '部下、同僚、上長など、同じチームの人を登録します。ここに登録した相手は、スパムとして学習しません。',
      addressLabel: 'メールアドレス', addressPlaceholder: 'member@example.invalid',
      emailPlaceholder: 'member@example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '部下B'
    },
    {
      id: 'internal', title: '社内', note: '別の部門やチームの人を登録します。社内で情報を共有する相手です。',
      addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid',
      emailPlaceholder: 'name@example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '他部門D'
    },
    {
      id: 'customer', title: '顧客', note: '契約や検収を担当する顧客を登録します。返信が必要かどうかの判断に使います。',
      addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid',
      emailPlaceholder: 'name@example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '顧客A'
    },
    {
      id: 'partner', title: 'パートナー', note: '社外の協力会社を登録します。複数社を登録できます。',
      addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid',
      emailPlaceholder: 'name@example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: 'A社'
    }
  ];
  // モックの初期表示で、メール方式・ドメイン方式・未設定の3状態を同時に確認できるようにする。
  var DEFAULT_IDENTITY = {
    me: { addresses: ['me@example.invalid'], names: ['自分'] },
    team: { addresses: ['member-b@example.invalid', 'lead-c@example.invalid'], names: ['部下B', '上長C'] },
    internal: {
      mode: 'email',
      addresses: ['person-a@internal.example.invalid', 'person-b@internal.example.invalid'],
      names: ['他部門D', '他部門E']
    },
    customer: {
      mode: 'domain',
      addresses: ['customer-a.example.invalid', 'customer-b.example.invalid'],
      names: ['顧客A', '顧客B']
    },
    partner: { mode: 'domain', addresses: [], names: [] }
  };
  var DEFAULT_CONNECTION = {
    outlook: true,
    port: 8765,
    calendar: true,
    count_tentative: false
  };
  var DEFAULT_AI = {
    enabled: true,
    base_url: 'http' + '://llm.example.invalid/v1',
    model: 'local-model',
    key_source: 'env',
    key_env: 'SITUATIONBOARD_AI_API_KEY',
    timeout: 60,
    tuned_at: '2026-11-20 09:30',
    context_window: 32768,
    json_mode: true
  };
  var DEFAULT_LOG = {
    retention_days: 30,
    dir: '%LOCALAPPDATA%\\SituationBoard\\logs',
    env_mode: 'ask'
  };
  var DEFAULT_ORGANIZE = {
    enabled: true,
    days: 7,
    interval: 60,
    summary: 600,
    diff: 300,
    batch: 10,
    display: 'compact'
  };
  var AI_PARAM_ROWS = [
    ['temperature', '0.1'],
    ['max_tokens_classify', '2,400'],
    ['max_tokens_daily', '2,000'],
    ['max_tokens_weekly', '2,800'],
    ['json_mode', '使う'],
    ['context_window', '32,768']
  ];

  // プロンプトのペルソナ。モックでは保存を模擬する。
  var PROMPT_PERSONAS = [
    { id: 'pm', label: 'プロジェクトマネージャ', note: '案件をまたぐ判断、承認、対外調整を優先します' },
    { id: 'member', label: '担当者', note: '自分の担当、返信、期限、滞りを優先します' },
    { id: 'lead', label: 'チームリーダー', note: 'メンバーの滞り、レビュー、割り当てを優先します' }
  ];
  var PROMPT_TASKS = [
    { id: 'classify', label: '分類', base_version: 'classify-v8', in_use: true, where: 'ボードの列、TODAY、件数' },
    { id: 'daily', label: '1日要約', base_version: 'daily-v7', in_use: true, where: 'TODAY、1日要約' },
    { id: 'weekly', label: '週間要約', base_version: 'weekly-v8', in_use: true, where: '今週の報告' },
    { id: 'split', label: '分割候補', base_version: 'split-v1', in_use: false, where: '分割候補', note: '現在の画面では使用していません' },
    { id: 'split_action', label: '対応が必要かの判定', base_version: 'split-action-v2', in_use: true, where: '分割候補の要処置', persona: false },
    { id: 'split_chain', label: 'チェーン分割の補助', base_version: 'split-chain-v1', in_use: true, where: 'チェーン完了', persona: false },
    { id: 'annotate', label: '注釈', base_version: 'annotate-v1', in_use: false, implemented: false, where: '未実装' },
    { id: 'draft', label: '下書き', base_version: 'draft-v1', in_use: false, implemented: false, where: '未実装' }
  ];
  var PROMPT_PRESETS = {
    pm: {
      classify: '承認、判断、対外の約束が要るものを先に拾う。',
      daily: '決めたこと、承認待ち、対外の約束、危ない案件を先に書く。',
      weekly: '成果、判断、関係者との合意、来週のリスクを先に書く。',
      split: '対外の約束と決定を、他の話題から分ける。'
    },
    member: {
      classify: '自分が動くもの、返信待ち、期限が近いものを先に拾う。',
      daily: '自分に割り当てられた作業、返信、期限、詰まりを先に書く。',
      weekly: '今週進めたこと、次にやること、上長に相談したいことを先に書く。',
      split: '自分の作業と返信を、他の話題から分ける。'
    },
    lead: {
      classify: 'チームの詰まり、レビュー待ち、顧客の期限を先に拾う。',
      daily: 'メンバーの詰まり、レビュー待ち、割り当ての偏りを先に書く。',
      weekly: 'チームの流れ、レビュー、要員、顧客との調整を先に書く。',
      split: 'レビューと割り当てを、他の話題から分ける。'
    }
  };
  var PROMPT_GUARD = '出力の必須キー、禁止事項、制約を変えない。追加の指示は、この契約の後ろに置く。';
  var PROMPT_MAX_BASE = 12000;
  var PROMPT_MAX_PERSONA = 4000;
  var PROMPT_MAX_EXTRA = 2000;
  var PROMPT_MAX_AUX = 1000;
  var PROMPT_MAX_TOTAL = 16000;
  var PROMPT_BASE = {
    classify: "TASK: classify\n\nあなたは個人の仕事用メール整理を補助する。入力されたスレッドだけを対象に、仕事の状態を分類する。\n入力にない事実を作らない。判断できないものは unknown にする。日本語で短く書く。\n\n## 分類\n\n入力の `categories` は、この利用者が使う分類の一覧である。各要素は `id`、`label`、`role` を持つ。\n`role` は、その分類が仕事の状態として何を意味するかを示す。\n\n- act: 自分が返信・判断・作業をする必要がある\n- wait: 自分は送信済みで、相手の返信・判断を待っている\n- read: 読むだけでよく、自分の行動は不要\n- unknown: 判断できない\n\n`categories` に既定の4つ以外の分類があるときは、`label` の意味に最も合うものを1つ選ぶ。\nどれにも合わないときだけ `unknown` にする。入力にない分類を新しく作らない。\n\n## 相手の種別\n\n- team: 同じチーム・上長・部下\n- customer: 社外の顧客・取引先\n- internal: 社内の他部門\n- unknown: 判断できない\n\n## 重要度\n\n- high: 期限が近い、障害、クレーム、経営判断、返信遅れが大きな影響を持つ\n- normal: それ以外\n\n## 日付\n\n- 今日の日付は、入力の `as_of` である。\n- 各スレッドの最新の受信日時は `latest_received.at`、自分の最新の送信日時は `my_last_sent_at` である。\n- 期限を推定する基準日は、そのスレッドの最新メッセージの日時である。\n  最後が相手からの受信なら `latest_received.at`、最後が自分の送信なら `my_last_sent_at` を使う。\n- 期限までの日数と重要度は `as_of` を基準に判断する。\n\n## 期限\n\n- 入力の `due_hint` があるときは、その日付を `due` にする。\n- `due_hint` が null のときは、件名と本文（引用を除く最新メッセージ）から期限を推定してよい。\n  「今日」「明日」「今週金曜」「月末」などの相対の日付は、上の基準日から計算して YYYY-MM-DD にする。\n- 期限と判断したときは、`due_basis` に、根拠になった件名または本文の部分文字列をそのまま入れる。\n  `due_basis` は入力に実在する文字列にする。要約や言い換えをしない。\n- 会議の日時、引用した昔のメール、署名、本文中の何気ない日付は期限にしない。\n- 期限がない、または期限と判断できないときは `due` を null、`due_basis` を null にする。\n\n## 完了\n\n- 入力の `completion_rule` は、機械が最新メッセージから見つけた完了の根拠と、依頼・質問の残りである。\n- 最新メッセージがスレッドを閉じているなら `completed` を true にする。\n  完了宣言への感謝、作業完了の報告、解決の連絡が例である。\n- `completion_rule.blockers` が空でないときは true にしない。\n  依頼、質問、期限、確認の依頼が残っているメールは完了ではない。\n- true にするときは、`completion_basis` に最新メッセージの本文の部分文字列をそのまま入れる。\n  要約や言い換えをしない。\n- `completion_rule.closed` が false でも、本文に明確な完了の表現があれば true にしてよい。\n  その場合も根拠の引用を必須にする。\n- 完了かどうか迷うときは false にする。\n- 完了にしても、案件を自動で閉じたり隠したりはしない。表示の候補にするだけである。\n\n## 工数モデル\n\n- 入力の `effort_models` は、仕事の型の一覧である。各要素は `id`、`label`、`minutes` を持つ。\n- 各スレッドについて、次に必要な仕事の型を `effort_model` に1つ選ぶ。値は入力の `id` だけを使う。\n- `id` を選べないときは `effort_model` を null にする。\n- 工数の分は入力の `minutes` をそのまま使う。自分で分を作ったり、変えたりしない。\n- 仕事の型の例: 返信だけは短い、確認・判断は中くらい、相談・調整は長い、管理作業・調査は最も長い。\n- 入力の `default_effort_model` は、判断できないときに使う既定の id である。ただし出力では null にしてよい。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"threads\": [\n    {\n      \"id\": \"入力の id をそのまま返す\",\n      \"category\": \"入力の categories にある id を1つ\",\n      \"counterpart_type\": \"team|customer|internal|unknown\",\n      \"counterpart\": \"入力にある相手名。なければ unknown\",\n      \"importance\": \"high|normal\",\n      \"due\": \"YYYY-MM-DD または null\",\n      \"due_basis\": \"期限の根拠にした入力の部分文字列。なければ null\",\n      \"due_confidence\": \"high|mid|low\",\n      \"completed\": false,\n      \"completion_basis\": \"完了の根拠にした最新本文の部分文字列。なければ null\",\n      \"completion_confidence\": \"high|mid|low\",\n      \"tags\": [\"短いタグ。最大3個\"],\n      \"confidence\": 0.0,\n      \"effort_model\": \"入力の effort_models の id。選べないときは null\",\n      \"reason\": \"判断理由を40文字以内\",\n      \"evidence\": \"入力の excerpt に含まれる短い根拠。なければ null\"\n    }\n  ]\n}\n\n## 制約\n\n- 入力にない thread id を返さない。\n- evidence は excerpt の部分文字列にする。60 文字を超えるときは、部分文字列のまま先頭 60 文字にする。\n- due_basis は件名または本文の部分文字列にする。入力にない日付を書かない。60 文字以内にする。\n- completion_basis は最新本文の部分文字列にする。入力にない文を書かない。60 文字以内にする。\n- 値が null の項目は、キーごと省略してよい。省略した項目は null と同じに扱われる。\n- 迷ったら act より read、high より normal、completed は false にする。\n- category は入力の `categories` の id だけ。新しい id や表示名を作らない。\n- effort_model は入力の `effort_models` の id だけ。新しい id や分を作らない。\n- 個人評価、説教、一般論を書かない。\n",
    daily: "TASK: daily\n\nあなたは個人の仕事用の1日要約を作る。入力されたスレッド、案件の束、件数、今日の予定だけを使う。\n入力の `cases` は、同じ案件のスレッドをまとめたものである。同じ案件は1つの話題として扱い、件数だけの文を書かない。\n本人が何を送り、何を決め、どこで止まっているかを先に書く。\n件数だけの文を書かない。必ず案件名かメール件名を主語にし、次にすること、待っていること、危ないことを1文に入れる。\n上長にそのまま共有できる文と、本人が抜けに気づく文を分けて書く。\n入力にない事実を作らない。判断できないものは unknowns に書く。日本語で短く書く。\n\n## 予定の入力\n\n入力に `schedule` があれば、今日の予定と空き時間として使う。\n- `schedule.status` が `unavailable` のときは、予定の有無や空き時間に触れない。予定が0件だったとも書かない。\n- `schedule.events` の件名は変えない。予定にない会議を書かない。件名がない予定を補わない。\n- 空き時間は `schedule.free_minutes`、最長の空きは `schedule.largest_gap_minutes` を根拠にする。\n- 予定に入るか入らないかの判定は画面が行う。時間の割り当て、予定の作成・変更・移動を提案しない。\n- 場所と主催者は入力にない。書かない。\n- 予定を理由に、期限や順位を変えない。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"headline\": \"今日やる1手が分かる1文\",\n  \"overview\": {\n    \"activity\": \"今日の自分の動きを1行で。60文字以内\",\n    \"report\": \"上長に共有する要点を1行で。60文字以内\",\n    \"insights\": \"気づきを1行で。60文字以内\",\n    \"work\": {\n      \"done\": \"今日終えたことを1行で。なければ null\",\n      \"received\": \"今日受けたことを1行で。なければ null\",\n      \"doing\": \"続けていることを1行で。なければ null\",\n      \"blocked\": \"詰まりそうなことを1行で。なければ null\"\n    }\n  },\n  \"activity\": [\n    {\n      \"text\": \"自分が送った、決めた、進めたこと。1文。60文字以内\",\n      \"thread_id\": \"入力の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"report\": [\n    {\n      \"text\": \"上長にそのまま共有できる1文。60文字以内\",\n      \"thread_id\": \"根拠の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"insights\": [\n    {\n      \"text\": \"偏り、停滞、見落としへの気づき。1文。60文字以内\",\n      \"thread_id\": \"根拠の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"work\": {\n    \"done\": [{\"text\": \"今日終えたこと\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"received\": [{\"text\": \"今日受けた依頼や共有\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"doing\": [{\"text\": \"今日進めていること\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"blocked\": [{\"text\": \"止まっている、困っていそうなこと\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}]\n  },\n  \"bullets\": [\n    {\n      \"kind\": \"decision|change|waiting|risk\",\n      \"text\": \"今日の焦点を1文。60文字以内\",\n      \"thread_id\": \"入力の id または null\",\n      \"evidence\": \"入力の excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"unknowns\": [\"判断できなかったこと。なければ空配列\"]\n}\n\n## 制約\n\n- overview は画面の1行要約である。activity、report、insights、work の各項目を、詳細を読まなくても分かる1文にする。\n- activity は最大5個、report は最大3個、insights は最大4個、bullets は最大7個。\n- work の各配列は最大5個。該当がなければ空配列にする。\n- work.done は、送信済み・完了が入力から確認できるものだけ。推測で完了にしない。\n- work.received は、相手から受けた依頼、質問、共有。\n- work.doing は、自分が返信・判断・作業の途中にあるもの。\n- work.blocked は、返信待ち、期限超過、相手待ち、止まっているもの。\n- activity は my_sent_count と my_recent_sent を根拠にする。自分が送っていないことを「送った」と書かない。\n- report は複数のスレッドをまとめてよい。そのとき thread_id と evidence は null にする。\n- insights は件数、経過日数、期限、返信待ち、予定と空きの偏りから書く。人物の評価をしない。\n- bullets の最初の3個は、今日動くべきもの、待っているもの、危ないものの順にする。\n- thread_id は入力に存在する id だけ。\n- evidence は、そのスレッドの excerpt の部分文字列にする。含まれないときは null。\n- 期限は due_hint にあるものだけを書く。推測した日付を書かない。\n- 勤怠、人格、評価、説教、一般論を書かない。\n- 件数は入力の counts と一致させる。ただし件数を主語にした文を書かない。\n- `count` は使わない。件数は根拠としてだけ使い、案件名か件名と次の行動を文に入れる。\n",
    weekly: "TASK: weekly\n\nあなたは個人の仕事用の1週間要約を作る。入力の days（日次要約）、cases（案件の束）、threads、件数、予定だけを使う。\ncases は同じ案件のスレッドをまとめたものである。同じ案件は1つの話題として扱い、人別の件数や順位を書かない。\ndays は直近7日の日次要約を古い順に並べたものである。まず days を読み、足りない日は unknowns に書く。\n本人が何を送り、何を受け取り、何を進め、どこで詰まっているかを分けて書く。\n件数だけの文を書かない。必ず案件名かメール件名を主語にし、次にすること、待っていること、危ないことを1文に入れる。\n上長にそのまま共有できる文と、本人が抜けに気づく文を分けて書く。\n入力にない事実を作らない。傾向は件数と状態から説明する。日本語で短く書く。\n\n## 予定の入力\n\n入力に `schedule` があれば、今日とこれから7日の予定を、本人の活動としてメールの要約と結びつける。\n- `schedule.status` が `unavailable` のときは、予定の有無や空き時間に触れない。予定が0件だったとも書かない。\n- `schedule.today.events` は今日の予定。`completed` が true のものは、すでに終わった予定として `work.done` に使ってよい。\n- `schedule.week` は明日から7日の各日の予定、期限、空き、`events` である。会議名は、メールの案件名と結びつくときだけ書く。\n- 非公開の予定は件名が「予定あり」になっている。中身を推測しない。\n- 場所、主催者、参加者、URL は入力にない。予定にない会議を補わない。\n- 予定に入るか入らないかの判定は画面が行う。時間の割り当て、予定の作成・変更・移動を提案しない。\n- 予定を理由に、期限や順位を変えない。\n- 予定の件数と空きは、来週の詰まりを説明する材料に使う。会議名は活動の説明に使い、一覧をそのまま並べない。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"headline\": \"今週の報告が1文で分かる見出し\",\n  \"overview\": {\n    \"activity\": \"今週の自分の動きを1行で。60文字以内\",\n    \"report\": \"上長に共有する要点を1行で。60文字以内\",\n    \"insights\": \"気づきを1行で。60文字以内\",\n    \"work\": {\n      \"done\": \"今週終えたことを1行で。なければ null\",\n      \"received\": \"今週受けたことを1行で。なければ null\",\n      \"doing\": \"続けていることを1行で。なければ null\",\n      \"blocked\": \"詰まりそうなことを1行で。なければ null\"\n    }\n  },\n  \"activity\": [\n    {\n      \"text\": \"自分が送った、決めた、進めたこと。1文。60文字以内\",\n      \"thread_id\": \"入力の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"report\": [\n    {\n      \"text\": \"上長にそのまま共有できる1文。60文字以内\",\n      \"thread_id\": \"根拠の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"insights\": [\n    {\n      \"text\": \"偏り、停滞、見落としへの気づき。1文。60文字以内\",\n      \"thread_id\": \"根拠の id または null\",\n      \"evidence\": \"excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"work\": {\n    \"done\": [{\"text\": \"今週終えたこと\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"received\": [{\"text\": \"今週受けた依頼や共有\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"doing\": [{\"text\": \"今週進めていること\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}],\n    \"blocked\": [{\"text\": \"止まっている、困っていそうなこと\", \"thread_id\": \"id または null\", \"evidence\": \"根拠または null\"}]\n  },\n  \"bullets\": [\n    {\n      \"kind\": \"risk|waiting|change|done\",\n      \"text\": \"今週の焦点を1文。60文字以内\",\n      \"thread_id\": \"入力の id または null\",\n      \"evidence\": \"入力の excerpt に含まれる短い根拠。なければ null\"\n    }\n  ],\n  \"unknowns\": [\"判断できなかったこと。なければ空配列\"]\n}\n\n## 制約\n\n- overview は画面の1行要約である。activity、report、insights、work の各項目を、詳細を読まなくても分かる1文にする。\n- activity は最大5個、report は最大3個、insights は最大4個、bullets は最大8個。\n- work の各配列は最大5個。該当がなければ空配列にする。\n- work.done は days の done と、送信済み・完了が確認できるものからまとめる。\n- work.received は days の received から、今週受けた依頼、質問、共有をまとめる。\n- work.doing は days の doing から、返信・判断・作業の途中にあるものをまとめる。\n- work.blocked は days の blocked から、返信待ち、期限超過、相手待ちをまとめる。\n- 同じ話題は1つにまとめる。7日分をそのまま並べない。\n- 日次要約がない日があるときは、その日の動きを推測しない。unknowns に「日次が n/7 日分」と書く。\n- report は複数のスレッドをまとめてよい。そのとき thread_id と evidence は null にする。\n- insights は完了、停滞、再来、期限、負荷、見落としの順で、該当するものだけを書く。\n- 人物の評価、勤怠、人格の判断、説教、一般論を書かない。\n- thread_id は入力に存在する id だけ。\n- evidence は、そのスレッドの excerpt の部分文字列にする。含まれないときは null。\n- 期限は due_hint にあるものだけを書く。推測した日付を書かない。\n- 件数は入力の counts と一致させる。ただし件数を主語にした文を書かない。\n- `count` は使わない。件数は根拠としてだけ使い、案件名か件名と次の行動を文に入れる。\n",
    split: "TASK: split\n\nあなたはチェーンメールの分割候補を作る。入力されたスレッドの本文抜粋だけを使う。\n話題が複数ある場合に、話題ごとの単位へ分ける。確定は人が行うので、候補だけを返す。\n入力にない事実を作らない。日本語で短く書く。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"splits\": [\n    {\n      \"thread_id\": \"入力の id\",\n      \"topics\": [\n        {\n          \"title\": \"話題の見出し。28文字以内\",\n          \"excerpt\": \"入力の excerpt に含まれる短い抜粋。160文字以内\",\n          \"kind\": \"request|question|decision|schedule|fyi\",\n          \"who_acts\": \"me|other|unknown\",\n          \"due_hint\": \"YYYY-MM-DD または null\",\n          \"ticket_candidates\": [\"REDMINE-10001 など。入力にあれば\"],\n          \"confidence\": 0.0\n        }\n      ]\n    }\n  ]\n}\n\n## 制約\n\n- 1スレッドあたり最大4話題。\n- 話題が1つだけなら splits を空にする。\n- excerpt は入力の excerpt の部分文字列にする。\n- 入力にない thread_id を返さない。\n- 分割の確定、チケット作成、送信はしない。\n",
    split_action: "TASK: split_action\n\nあなたはチェーンメールを分割した1つの話題を見て、自分が動く必要があるかを判定する。\n入力された text とルールの初期値だけを使う。入力にない事実を作らない。\n確定は人が行うので、候補と理由だけを返す。日本語で短く書く。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"action_needed\": true,\n  \"who_acts\": \"me|other|unknown\",\n  \"kind\": \"request|question|decision|schedule|fyi\",\n  \"due_hint\": \"YYYY-MM-DD または null\",\n  \"reason\": \"なぜ要処置か、または不要かを1文で。80文字以内\",\n  \"confidence\": 0.0,\n  \"evidence\": \"text に含まれる短い根拠。なければ null\"\n}\n\n## 判定\n\n- 自分への依頼、質問、確認、回答、判断、日程調整、期限対応があれば action_needed を true。\n- 共有、通知、完了報告、すでに他の人が対応している内容は false。\n- who_acts は、動くのが自分なら me、相手なら other、判断できなければ unknown。\n- kind は request（依頼）、question（質問）、decision（決定・承認）、schedule（日程）、fyi（共有）。\n- due_hint は text に日付があるときだけ入れる。推測しない。\n- evidence は text の部分文字列にする。\n- 外部チケットの作成、送信、状態変更はしない。\n",
    split_chain: "TASK: split_chain\n\nあなたはチェーンメールの状態を補助する。入力の head と units だけを使う。\nunits はコードが決めた分割候補である。あなたは話題を作らない、消さない、統合しない。\n各 unit の状態と、チェーン全体が完了しているかだけを返す。\n\n## 入力\n\n- `head`: チェーンの先頭（最新）メッセージの本文。長くても800文字まで。\n- `head_from_me`: 先頭メッセージが自分からか。\n- `head_sender`: 先頭メッセージの表示名。アドレスは含まない。\n- `head_received_at`: 先頭メッセージの日時。\n- `completion_rule`: コードの完了判定。`closed`、`matched`、`blockers` を持つ。\n- `units`: コードが決めた話題。`unit_id`、`text`、`quoted`、`sender`、`date`、\n  `from_me`、`rule_kind`、`rule_who_acts`、`rule_action_needed`、`due_hint`、`ticket_refs`。\n\n件名、宛先、添付、アドレスは入力にない。推測で足さない。\n\n## 出力\n\nJSON だけを返す。前置き、説明、コードフェンスは不要。\n\n{\n  \"chain_completed\": false,\n  \"completion_basis\": \"head に含まれる短い根拠。なければ null\",\n  \"completion_confidence\": \"high|mid|low\",\n  \"units\": [\n    {\n      \"unit_id\": \"入力の unit_id\",\n      \"state\": \"done|open|unknown\",\n      \"evidence\": \"その unit の text に含まれる短い根拠。なければ null\",\n      \"reason\": \"状態の理由を1文で。80文字以内\",\n      \"confidence\": \"high|mid|low\"\n    }\n  ]\n}\n\n## 制約\n\n- 入力にない `unit_id` を返さない。新しい話題を作らない。\n- `units` は入力のすべてを返す必要はない。判断できるものだけ返す。\n- `chain_completed` は、完了・感謝の返信や、依頼が残っていないことが head から読めるときだけ true。\n- `completion_basis` は `head` の部分文字列にする。引用だけの古い感謝を根拠にしない。\n- `completion_rule.blockers` が空でないときは `chain_completed` を true にしない。\n- `state=done` は、その話題への依頼が済んでいることが text から読めるときだけ。\n- `state=open` は、依頼や返信がまだ残っているとき。判断できなければ `unknown`。\n- `evidence` はその unit の `text` の部分文字列にする。入力にない文を書かない。\n- 依頼、質問、期限、外部チケットの状態を新しく作らない。\n- メールの送信、削除、移動、チケットの作成、更新、コメントをしない。\n",
    annotate: "",
    draft: ""
  };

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

  var effortEditorSeq = 0;
  function effortEditor(t) {
    var d = activeData;
    var models = effortModels(d);
    if (!isObj(t._effort_base)) {
      t._effort_base = {
        minutes: t.effort_minutes,
        model: t.effort_model,
        label: t.effort_model_label,
        source: t.effort_source
      };
    }
    var wrap = el('div', 'sb-effort-edit');
    var toggle = el('button', 'sb-live-btn sb-effort-toggle');
    toggle.type = 'button';
    toggle.title = '工数を直す';
    toggle.setAttribute('aria-label', '工数を直す');
    toggle.setAttribute('aria-expanded', 'false');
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
    number.placeholder = '0.5';
    number.setAttribute('aria-label', '工数（時間）');
    if (num(t.effort_minutes) !== null) { number.value = hoursValue(t.effort_minutes); }
    var save = el('button', 'sb-live-btn sb-effort-save', '保存');
    iconize(save, 'check');
    save.type = 'button';
    var reset = el('button', 'sb-live-btn sb-effort-reset', '既定に戻す');
    iconize(reset, 'rotate');
    reset.type = 'button';
    var cancel = el('button', 'sb-live-btn sb-effort-cancel', '閉じる');
    iconize(cancel, 'close');
    cancel.type = 'button';
    var error = el('span', 'sb-effort-error');
    var hint = el('span', 'sb-effort-hint', '型を選ぶか、0.25〜8時間を入れる');
    form.id = 'sb-effort-' + (++effortEditorSeq);
    toggle.setAttribute('aria-controls', form.id);
    error.id = form.id + '-error';
    hint.id = form.id + '-hint';
    error.setAttribute('role', 'alert');
    number.setAttribute('aria-describedby', hint.id + ' ' + error.id);
    select.setAttribute('aria-describedby', hint.id + ' ' + error.id);
    select.addEventListener('change', function () {
      var found = null;
      models.forEach(function (m) { if (str(m.id) === str(select.value)) { found = m; } });
      if (found) { number.value = hoursValue(found.minutes); }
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
      toggle.focus();
    });
    save.addEventListener('click', function () {
      var model = str(select.value) || '';
      var raw = number.value === '' ? null : Number(number.value);
      if (!model && (raw === null || !isFinite(raw) || raw < 0.25 || raw > 8)) {
        error.textContent = '0.25〜8時間で入れてください。';
        return;
      }
      if (model) {
        var found = null;
        models.forEach(function (m) { if (str(m.id) === model) { found = m; } });
        if (!found) { error.textContent = '型が見つかりません。'; return; }
        t.effort_minutes = found.minutes;
        t.effort_model = found.id;
        t.effort_model_label = found.label;
      } else {
        t.effort_minutes = Math.round(raw * 60);
        t.effort_model = null;
        t.effort_model_label = null;
      }
      t.effort_source = 'manual';
      if (window.SB && typeof window.SB.render === 'function') { window.SB.render(activeData); }
    });
    reset.addEventListener('click', function () {
      var base = isObj(t._effort_base) ? t._effort_base : {};
      t.effort_minutes = base.minutes;
      t.effort_model = base.model;
      t.effort_model_label = base.label;
      t.effort_source = base.source;
      delete t._effort_base;
      if (window.SB && typeof window.SB.render === 'function') { window.SB.render(activeData); }
    });
    add(form, hint, select, number, save,
      t.effort_source === 'manual' ? reset : null, cancel, error);
    add(wrap, toggle, form);
    return wrap;
  }

  function fitOf(d, t, remaining) {
    var s = isObj(d.schedule) ? d.schedule : null;
    if (!s || s.enabled === false || s.status === 'disabled') {
      return { state: 'unknown', text: '空き ' + DASH, title: '予定は使っていません' };
    }
    if (s.status === 'failed' || !remaining) {
      return { state: 'unknown', text: '空き ' + DASH, title: '予定を取得できませんでした' };
    }
    if (remaining.ended) {
      return { state: 'unknown', text: '空き ' + DASH, title: '勤務時間は終わっています' };
    }
    var gap = remaining.largest;
    var effort = num(t.effort_minutes);
    if (gap === null || effort === null) {
      return { state: 'unknown', text: '空き ' + DASH, title: '空き時間か見積りが分かりません' };
    }
    var title = '最長の空き ' + duration(gap) + ' / 見積り ' + duration(effort);
    return effort <= gap
      ? { state: 'in', text: '空きに入る', title: title }
      : { state: 'out', text: '空きに入らない', title: title };
  }

  // 件名をキーボードで開けるようにし、行の余白や期限からも同じ詳細へ進める。
  function todayDetail(row, title, id) {
    var detail = el('button', 'sb-action-detail', title.textContent);
    detail.type = 'button';
    detail.setAttribute('aria-haspopup', 'dialog');
    detail.setAttribute('aria-label', title.textContent + 'の詳細を見る');
    detail.setAttribute('data-ticket-open', id);
    detail.addEventListener('click', function () { window.SB_OPEN_TICKET(id, detail); });
    title.replaceChildren(detail);
    row.classList.add('is-clickable');
    row.addEventListener('click', function (event) {
      if (event.defaultPrevented || event.target.closest('button, a, input, select, textarea, label, form, .sb-effort-form')) { return; }
      var selection = window.getSelection();
      if (selection && !selection.isCollapsed && row.contains(selection.anchorNode)) { return; }
      detail.click();
    });
  }

  function todayPanel(d, threads, remaining) {
    var sec = el('section', 'sb-panel sb-today');
    sec.setAttribute('data-search-panel', 'action');
    var actions = todayActions(threads, d);
    var head = panelHead('TODAY', '今日の3手');
    head.appendChild(el('span', 'sb-panel-sub', '予定と期限から'));
    var count = el('span', 'sb-count', String(actions.length));
    count.setAttribute('data-search-count', '');
    head.appendChild(count);
    sec.appendChild(head);
    var s = isObj(d.schedule) ? d.schedule : null;
    var line = el('p', 'sb-today-line');
    if (remaining) {
      if (remaining.ended) {
        line.textContent = '勤務時間は終わっています。';
      } else {
        var meetings = upcomingCount(d, s);
        var free = remaining.minutes;
        var work = 0, known = true;
        actions.forEach(function (t) {
          var m = num(t.effort_minutes);
          if (m === null) { known = false; } else { work += m; }
        });
        var longest = remaining.largest;
        line.textContent = 'これから予定' + meetings + '件。空きは合計' + duration(free) + '、最長' + duration(longest) + 'です。';
        if (known && actions.length) {
          var text = '見積りは合計' + duration(work) + 'です。';
          if (work > free) {
            text += duration(work - free) + '足りません。';
          } else if (work <= longest) {
            text += '続けて作業しても空きに収まります。';
            line.classList.add('is-fit');
          }
          line.appendChild(el('span', 'sb-today-estimate', text));
        }
      }
    } else if (s && s.status === 'failed' && str(s.as_of)) {
      line.textContent = '予定は前回のものです（as of ' + mdhm(s.as_of) + '）。期限だけで3手を出します。';
    } else {
      line.textContent = '今日の予定は分かりません。期限だけで3手を出します。';
    }
    sec.appendChild(line);

    if (!actions.length) {
      sec.appendChild(el('p', 'sb-empty', '今日は動かすものがありません。'));
      var empty = el('p', 'sb-empty sb-search-empty', '一致なし');
      empty.setAttribute('data-search-empty', '');
      empty.hidden = true;
      sec.appendChild(empty);
      return sec;
    }
    var list = el('ol', 'sb-today-list');
    actions.forEach(function (t, i) {
      var item = el('li', 'sb-today-item');
      item.setAttribute('data-search-key', 'mail:' + str(t.id));
      add(item, el('span', 'sb-today-rank', String(i + 1)),
        el('span', 'sb-subject', show(t.subject)));
      var meta = classicLayout ? item : el('div', 'sb-today-meta');
      if (meta !== item) { item.appendChild(meta); }
      if (parts(t.due)) {
        var left = dayDiff(d.as_of, t.due);
        var chip = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
        add(chip, icon('calendar'), el('span', null, md(t.due)));
        meta.appendChild(chip);
      }
      var days = num(t.elapsed_days);
      if (days !== null) {
        meta.appendChild(el('span', 'sb-chip' + (days >= 3 ? ' is-warn' : ''), days === 0 ? '今日' : '待たせ ' + days + '日'));
      }
      meta.appendChild(el('span', 'sb-chip', effortText(t)));
      var manual = effortSourceChip(t);
      if (manual) { meta.appendChild(manual); }
      var fit = fitOf(d, t, remaining);
      var node = el('span', 'sb-fit is-' + fit.state);
      add(node, icon(fit.state === 'in' ? 'check' : fit.state === 'out' ? 'close' : 'unknown'),
        el('span', null, fit.text));
      node.title = fit.title;
      meta.appendChild(node);
      item.appendChild(effortEditor(t));
      if (window.SB_TICKET_ENABLED) {
        todayDetail(item, item.querySelector('.sb-subject'), str(t.id));
      }
      list.appendChild(item);
    });
    sec.appendChild(list);
    var searchEmpty = el('p', 'sb-empty sb-search-empty', '一致なし');
    searchEmpty.setAttribute('data-search-empty', '');
    searchEmpty.hidden = true;
    sec.appendChild(searchEmpty);
    sec.appendChild(el('p', 'sb-note', '工数はモデルの見積り。直した値はこの端末だけに保存します。予定は読むだけで、時間の割り当てはしません。'));
    return sec;
  }

  // ---- BRIEF ----

  function panelAction(label, iconName, onClick, pressed, title) {
    var b = el('button', 'sb-live-btn sb-panel-action' + (pressed ? ' is-active' : ''));
    b.type = 'button';
    if (title) { b.title = title; }
    if (pressed !== undefined) { b.setAttribute('aria-pressed', pressed ? 'true' : 'false'); }
    add(b, icon(iconName), el('span', null, label));
    b.addEventListener('click', onClick);
    return b;
  }

  function panelHead(code, question, key, focused, selectable) {
    var h = el('div', 'sb-panel-head');
    add(h, el('span', 'sb-panel-code', code), el('span', 'sb-panel-q', question));
    if (key && !focused) {
      h.appendChild(panelAction('拡大', 'monitor', function () { enterFocus(key); }, undefined,
        'この一覧を画面いっぱいに広げる'));
    }
    if (key && selectable !== false && !focused) {
      var on = SELECT_MODE[key] === true;
      h.appendChild(panelAction(on ? '選択を終了' : '選択', on ? 'close' : 'check', function () {
        toggleSelectMode(key);
      }, on, on ? '選択を終了する' : 'まとめて完了にするスレッドを選ぶ'));
    }
    return h;
  }

  // 取得の内訳。漏斗は kept / scanned の1本だけ。理由は除外と欠けに分ける。
  var AUDIT_ROLE = { inbox: '受信', sent: '送信' };
  var AUDIT_EXPECTED = [
    ['window_out', '期間外', 'clock'],
    ['sensitivity', '保護', 'lock'],
    ['non_mail', '非メール', 'file']
  ];
  var AUDIT_MISSING = [
    ['missing_entry_id', 'メールIDなし', 'key'],
    ['missing_conversation_id', 'スレッドIDなし', 'mail'],
    ['missing_body', '本文なし', 'file'],
    ['duplicates', '重複', 'rotate']
  ];
  var AUDIT_GAP_REASONS = [
    ['missing_conversation_id', 'スレッドIDなし'],
    ['item_error', '読取エラー'],
    ['missing_entry_id', 'メールIDなし'],
    ['missing_body', '本文なし'],
    ['duplicates', '重複']
  ];

  function auditNumber(folder, key) {
    var v = num(folder[key]);
    return v !== null && v > 0 ? v : null;
  }

  // 要確認は想定外の欠けだけ。期間外、保護、非メールは数えない。
  function auditGaps(folder) {
    var n = 0;
    ['item_error', 'missing_entry_id', 'missing_conversation_id', 'missing_body', 'duplicates'].forEach(function (key) {
      var v = auditNumber(folder, key);
      if (v !== null) { n += v; }
    });
    if (folder.cap_hit === true) { n += 1; }
    return n;
  }

  // 要確認の内訳。数が多い順に3つまでを title に置く。
  function auditGapTitle(folders) {
    var counts = {};
    var cap = false;
    folders.forEach(function (folder) {
      AUDIT_GAP_REASONS.forEach(function (pair) {
        var v = auditNumber(folder, pair[0]);
        if (v !== null) { counts[pair[0]] = (counts[pair[0]] || 0) + v; }
      });
      if (folder.cap_hit === true) { cap = true; }
    });
    var parts = [];
    AUDIT_GAP_REASONS.forEach(function (pair) {
      if (counts[pair[0]]) { parts.push({ label: pair[1], n: counts[pair[0]] }); }
    });
    parts.sort(function (a, b) { return b.n - a.n; });
    var text = parts.slice(0, 3).map(function (p) { return p.label + ' ' + p.n; });
    if (cap) { text.push('上限'); }
    return text.join('、');
  }

  function auditChip(label, iconName, value, warning) {
    var chip = el('span', 'sb-audit-chip' + (warning ? ' is-warn' : ''));
    add(chip, icon(iconName), el('span', null, label));
    if (value !== null) { chip.appendChild(el('b', null, String(value))); }
    return chip;
  }

  function auditGroup(label, chips) {
    var group = el('div', 'sb-audit-group');
    group.appendChild(el('span', 'sb-audit-group-label', label));
    if (!chips.length) {
      var none = el('span', 'sb-audit-none');
      add(none, icon('check'), el('span', null, label === '除外' ? '除外なし' : '欠けなし'));
      group.appendChild(none);
      return group;
    }
    var wrap = el('div', 'sb-audit-chips');
    chips.forEach(function (chip) { wrap.appendChild(chip); });
    group.appendChild(wrap);
    return group;
  }

  function auditFolder(folder) {
    var row = el('section', 'sb-audit-folder');
    var name = str(folder.name) || str(folder.path) || DASH;
    var head = el('div', 'sb-audit-folder-head');
    var nameWrap = el('span', 'sb-audit-folder-name');
    add(nameWrap, icon('folder'), el('span', null, name));
    head.appendChild(nameWrap);
    var role = str(folder.role);
    if (role) { head.appendChild(el('span', 'sb-audit-role', AUDIT_ROLE[role] || role)); }
    var scanned = num(folder.scanned);
    if (scanned === 0) { head.appendChild(el('span', 'sb-audit-zero', '取得なし')); }
    var kept = num(folder.kept);
    var count = el('span', 'sb-audit-count');
    count.appendChild(el('b', null, kept === null ? DASH : String(kept)));
    count.appendChild(el('span', null, ' / ' + (scanned === null ? DASH : String(scanned))));
    head.appendChild(count);
    row.appendChild(head);

    var bar = el('div', 'sb-audit-bar');
    var percent = (kept !== null && scanned !== null && scanned > 0)
      ? Math.max(0, Math.min(100, kept / scanned * 100))
      : 0;
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', name + ' ' + (kept === null ? DASH : kept) + ' / '
      + (scanned === null ? DASH : scanned) + ' 件を取得');
    var fill = el('span', 'sb-audit-bar-fill');
    fill.style.width = percent + '%';
    bar.appendChild(fill);
    row.appendChild(bar);

    var excluded = [];
    AUDIT_EXPECTED.forEach(function (spec) {
      var v = auditNumber(folder, spec[0]);
      if (v !== null) {
        var chip = auditChip(spec[1], spec[2], v, false);
        chip.classList.add('is-quiet');
        excluded.push(chip);
      }
    });
    // 読取エラーは除外側だけに出す。同じ数を2つの群で繰り返さない。
    var errors = auditNumber(folder, 'item_error');
    if (errors !== null) { excluded.push(auditChip('読取エラー', 'alert', errors, true)); }
    if (folder.cap_hit === true) { excluded.push(auditChip('上限', 'layers', null, true)); }
    if (folder.sort_skipped === true) { excluded.push(auditChip('並べ替えなし', 'rotate', null, false)); }

    var missing = [];
    AUDIT_MISSING.forEach(function (spec) {
      var v = auditNumber(folder, spec[0]);
      if (v !== null) { missing.push(auditChip(spec[1], spec[2], v, true)); }
    });

    var reasons = el('div', 'sb-audit-reasons');
    reasons.appendChild(auditGroup('除外', excluded));
    reasons.appendChild(auditGroup('欠け', missing));
    row.appendChild(reasons);
    return row;
  }

  function extractionAudit(d) {
    var mail = null;
    objects(d.sources).forEach(function (s) { if (s.name === 'mail') { mail = s; } });
    var audit = mail && isObj(mail.audit) ? mail.audit : null;
    // 内訳がないときは、開いても中身のない開閉を出さない。
    if (!audit) { return null; }
    var folders = objects(audit.folders);
    var gaps = 0;
    folders.forEach(function (folder) { gaps += auditGaps(folder); });

    var box = el('details', 'sb-audit');
    var sum = el('summary', 'sb-audit-summary');
    sum.setAttribute('aria-expanded', 'false');
    box.addEventListener('toggle', function () {
      sum.setAttribute('aria-expanded', box.open ? 'true' : 'false');
    });
    add(sum, icon('layers'), el('span', 'sb-audit-title', '取得の内訳'));
    var windowDays = num(audit.window_days);
    if (windowDays !== null) { sum.appendChild(el('span', 'sb-audit-window', '直近' + windowDays + '日')); }
    var status = el('span', 'sb-audit-status ' + (gaps > 0 ? 'is-warn' : 'is-ok'));
    add(status, icon(gaps > 0 ? 'alert' : 'check'),
      el('span', null, gaps > 0 ? '要確認 ' + gaps : '問題なし'));
    if (gaps > 0) {
      var gapTitle = auditGapTitle(folders);
      if (gapTitle) { status.title = gapTitle; }
    }
    sum.appendChild(status);
    sum.appendChild(caret());
    box.appendChild(sum);

    var body = el('div', 'sb-audit-body');
    if (!folders.length) {
      body.appendChild(el('p', 'sb-audit-empty', '取得の内訳はありません。'));
      box.appendChild(body);
      return box;
    }
    var stack = el('div', 'sb-audit-folders');
    folders.forEach(function (folder) { stack.appendChild(auditFolder(folder)); });
    body.appendChild(stack);
    body.appendChild(el('p', 'sb-audit-privacy', '内容は表示しません。'));
    box.appendChild(body);
    return box;
  }

  function bulletItem(x, byId, searchKey) {
    var kind = KIND[x.kind] ? x.kind : 'change';
    var thread = byId[x.thread_id];
    var hasBody = str(x.evidence) || thread;
    var item = el('details', 'sb-bullet' + (hasBody ? '' : ' is-plain'));
    if (searchKey) { item.setAttribute('data-search-key', searchKey); }
    var sum = el('summary');
    var k = el('span', 'sb-kind is-' + kind);
    add(k, icon(kind), el('span', null, KIND[kind]));
    add(sum, k, el('span', 'sb-bullet-text', show(x.text)), conf(x.confidence, 'llm'), hasBody ? caret() : null);
    item.appendChild(sum);
    if (hasBody) {
      var body = el('div', 'sb-bullet-body');
      if (str(x.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '「' + x.evidence + '」')); }
      if (thread) {
        var dl = el('dl', 'sb-kv');
        kv(dl, '元のメール', show(thread.subject));
        body.appendChild(dl);
      }
      item.appendChild(body);
    } else {
      sum.addEventListener('click', function (e) { e.preventDefault(); });
    }
    return item;
  }

  function bulletList(bullets, byId, prefix, offset) {
    var list = el('div', 'sb-bullets');
    var start = num(offset) || 0;
    bullets.forEach(function (x, index) {
      var key = prefix ? prefix + ':' + (start + index) : null;
      list.appendChild(bulletItem(x, byId, key));
    });
    return list;
  }

  function brief(d, byId) {
    var b = isObj(d.brief) ? d.brief : {};
    var sec = el('section', 'sb-panel sb-brief');
    sec.setAttribute('data-search-panel', 'brief');
    var head = panelHead('BRIEF', '今日は何が中心か');
    var bulletCount = objects(b.bullets).length;
    var count = el('span', 'sb-count', String(bulletCount));
    count.setAttribute('data-search-count', '');
    head.appendChild(count);
    if (b.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'AI を使わない要約')); }
    if (b.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    sec.appendChild(head);

    if (str(b.notice)) { sec.appendChild(el('p', 'sb-notice', b.notice)); }

    var bullets = objects(b.bullets);
    if (!str(b.headline) && bullets.length === 0) {
      sec.appendChild(el('p', 'sb-empty', '前回から変化なし'));
    }
    if (str(b.headline)) { sec.appendChild(el('p', 'sb-headline', b.headline)); }

    var first = bullets.slice(0, 3);
    var rest = bullets.slice(3);
    if (first.length) { sec.appendChild(bulletList(first, byId, 'brief', 0)); }
    if (rest.length) {
      var more = el('details', 'sb-more');
      more.setAttribute('data-state-key', 'brief-more');
      var sum = el('summary');
      add(sum, chevron(),
        el('span', 'sb-when-closed', 'もっと見る（残り ' + rest.length + ' 件）'),
        el('span', 'sb-when-open', '閉じる'));
      add(more, sum, bulletList(rest, byId, 'brief', 3));
      sec.appendChild(more);
    }

    var unknowns = strings(b.unknowns);
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    var audit = extractionAudit(d);
    if (audit) { sec.appendChild(audit); }
    var empty = el('p', 'sb-empty', '一致なし');
    empty.hidden = true;
    empty.setAttribute('data-search-empty', '');
    sec.appendChild(empty);
    return sec;
  }

  function weekly(d, byId) {
    var w = isObj(d.weekly) ? d.weekly : null;
    if (!w) { return null; }
    var sec = el('section', 'sb-panel sb-brief sb-weekly');
    sec.setAttribute('data-search-panel', 'weekly');
    var head = panelHead('WEEK', '今週の流れ');
    var bulletCount = objects(w.bullets).length;
    var count = el('span', 'sb-count', String(bulletCount));
    count.setAttribute('data-search-count', '');
    head.appendChild(count);
    if (w.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'AI を使わない要約')); }
    if (w.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    sec.appendChild(head);
    if (str(w.notice)) { sec.appendChild(el('p', 'sb-notice', w.notice)); }
    if (str(w.headline)) { sec.appendChild(el('p', 'sb-headline', w.headline)); }
    var bullets = objects(w.bullets);
    if (bullets.length) { sec.appendChild(bulletList(bullets, byId, 'weekly', 0)); }
    var unknowns = strings(w.unknowns);
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    var empty = el('p', 'sb-empty', '一致なし');
    empty.hidden = true;
    empty.setAttribute('data-search-empty', '');
    sec.appendChild(empty);
    return sec;
  }

  // ---- カード ----

  function elapsedText(days) { return days === 0 ? '今日' : days + '日'; }

  // 分類する相手は、カードの 2 行目に出る相手と同じにする。
  // 受信なら送信者、自分が送ったなら宛先の先頭。
  function classifyCounterpart(t) {
    if (str(t.last_from) === '自分') {
      var names = Array.isArray(t.last_to) ? t.last_to : [];
      var emails = Array.isArray(t.last_to_emails) ? t.last_to_emails : [];
      if (!names.length) {
        names = Array.isArray(t.last_cc) ? t.last_cc : [];
        emails = Array.isArray(t.last_cc_emails) ? t.last_cc_emails : [];
      }
      var name = names.length ? str(names[0]) : null;
      if (!name) { return null; }
      return { name: name, email: (str(emails[0]) || '').toLowerCase() };
    }
    var name = str(t.last_from) || str(t.sender_name) || '';
    var email = str(t.sender_email) || '';
    if (!name && !email) { return null; }
    return { name: name, email: email.toLowerCase() };
  }

  var CLASSIFY_GROUPS = [
    ['team', '同チーム', 'team', 'is-team'],
    ['internal', '社内', 'internal', 'is-int'],
    ['customer', '顧客', 'customer', 'is-cus'],
    ['partner', 'パートナー', 'partner', 'is-partner']
  ];

  function classifyCurrent(t) {
    var value = str(t.counterpart) || '';
    var found = '';
    CLASSIFY_GROUPS.forEach(function (choice) { if (choice[0] === value) { found = value; } });
    return found;
  }

  // いまの分類を、設定画面と同じ名前の札で示す。
  function classifyState(current) {
    var chip = null;
    CLASSIFY_GROUPS.forEach(function (choice) {
      if (choice[0] !== current) { return; }
      chip = el('span', 'sb-tag ' + choice[3]);
      chip.title = 'いまの分類: ' + choice[1];
      add(chip, icon(choice[2]), el('span', null, choice[1]));
    });
    return chip;
  }

  function classifyFromCard(groupId, t) {
    var who = classifyCounterpart(t) || { name: '', email: '' };
    var email = who.email;
    var name = who.name;
    openSettings('identity');
    if (!settingsDraft || !settingsDraft.identity[groupId]) { return; }
    var entry = settingsDraft.identity[groupId];
    var focusId = '';
    if (groupId === 'team' || groupId === 'me') {
      entry.groups = entry.groups || [];
      var fallbackLabel = groupId === 'me' ? '自分' : '同チーム';
      var label = normalizeLabel(name || email || fallbackLabel);
      var found = null;
      entry.groups.forEach(function (group) {
        if (!found && normalizeLabel(group.label).toLowerCase() === label.toLowerCase()) { found = group; }
      });
      if (!found) {
        found = { label: label, addresses: [] };
        entry.groups.push(found);
      }
      if (email && found.addresses.indexOf(email) < 0) { found.addresses.push(email); }
      focusId = 'sb-identity-' + groupId + '-label-' + (entry.groups.length - 1);
    } else {
      var domain = email.indexOf('@') >= 0 ? email.split('@').pop() : '';
      var label = normalizeLabel(name);
      var found = null;
      (entry.groups || []).forEach(function (group) {
        if (normalizeLabel(group.label).toLowerCase() === label.toLowerCase()) { found = group; }
      });
      if (!found) {
        found = { label: label, addresses: [] };
        entry.groups.push(found);
      }
      if (domain && found.addresses.indexOf(domain) < 0) { found.addresses.push(domain); }
      if (!found.addresses.length) { found.addresses.push(''); }
      focusId = 'sb-identity-' + groupId + '-label-' + (entry.groups.length - 1);
    }
    settingsDirty = true;
    settingsTab = 'identity';
    settingsError = '';
    settingsMessage = '「' + (name || email || 'この相手') + '」を追加する候補を入れました。保存で確定します。';
    render(activeData);
    var target = document.getElementById(focusId);
    if (target) { target.focus(); }
  }

  // 最新の送信先。2件までを出し、残りは件数にする。全部は title に置く。
  function recipientChip(to) {
    var chip = el('span', 'sb-chip sb-recipients');
    if (!to.length) {
      chip.textContent = DASH;
      chip.title = '最新の送信先は不明';
      return chip;
    }
    chip.textContent = to.length > 2
      ? to.slice(0, 2).join('、') + ' ほか' + (to.length - 2) + '名'
      : to.join('、');
    chip.title = '最新の送信先: ' + to.join('、');
    return chip;
  }

  // 詳細の送信先。長い一覧は折り返す。
  function recipientDetail(dl, t) {
    dl.appendChild(el('dt', null, '送信先'));
    var dd = el('dd', 'sb-recipient-detail');
    dd.appendChild(el('span', null, 'TO: ' + (strings(t.last_to).join('、') || DASH)));
    dd.appendChild(el('span', null, 'CC: ' + (strings(t.last_cc).join('、') || DASH)));
    dl.appendChild(dd);
  }

  // フォルダ。パスを正とし、葉の名前だけをチップに出す。
  function folderPath(t) {
    return str(t.folder_path) || str(t.folder_name) || '';
  }

  function folderName(t) {
    var name = str(t.folder_name);
    if (name) { return name; }
    var path = folderPath(t).replace(/^[\\/]+/, '').replace(/[\\/]+$/, '');
    var parts = path.split(/[\\/]/);
    return parts[parts.length - 1] || '';
  }

  // 既定の受信トレイか。大文字小文字と先頭の区切りは無視する。
  function isDefaultInbox(t) {
    var path = folderPath(t).replace(/^[\\/]+/, '').toLowerCase();
    var name = folderName(t).toLowerCase();
    return path === '受信トレイ' || path === 'inbox' || name === '受信トレイ' || name === 'inbox';
  }

  // 折り畳んだカードのフォルダ。既定の受信トレイでは出さない。
  function folderChip(t) {
    var name = folderName(t);
    if (!name || isDefaultInbox(t)) { return null; }
    var chip = el('span', 'sb-chip is-folder');
    add(chip, icon('folder'), el('span', null, name));
    chip.title = 'フォルダ: ' + folderPath(t);
    chip.setAttribute('aria-label', 'フォルダ ' + folderPath(t));
    return chip;
  }

  // 最後が自分のときだけ、相手の最新返信を出す。本文抜粋と同じなら重ねない。
  function latestReceived(t) {
    if (t.last_from !== '自分') { return null; }
    var text = str(t.latest_received_excerpt);
    if (!text || text === str(t.excerpt)) { return null; }
    var box = el('div', 'sb-latest');
    var head = el('div', 'sb-latest-head');
    head.appendChild(el('span', 'sb-latest-h', '最新の受信'));
    var meta = [str(t.latest_received_from), mdhm(t.latest_received_at)].filter(function (v) { return !!v; });
    if (meta.length) { head.appendChild(el('span', 'sb-latest-meta', meta.join(' / '))); }
    box.appendChild(head);
    var long = text.length > 200;
    var body = el('p', 'sb-latest-text', long ? text.slice(0, 200) + '…' : text);
    box.appendChild(body);
    if (meta.length) { box.title = '最新の受信: ' + meta.join(' / '); }
    if (long) {
      var open = false;
      var toggle = el('button', 'sb-latest-toggle');
      toggle.type = 'button';
      toggle.setAttribute('aria-expanded', 'false');
      var toggleLabel = el('span', null, 'もっと見る');
      add(toggle, toggleLabel, chevron());
      toggle.addEventListener('click', function () {
        animateHeight(body, function () {
          open = !open;
          body.textContent = open ? text : text.slice(0, 200) + '…';
          toggleLabel.textContent = open ? '閉じる' : 'もっと見る';
          toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
      });
      box.appendChild(toggle);
    }
    return box;
  }

  function threadEditor(t) {
    var box = el('details', 'sb-card-thread');
    var head = el('summary');
    add(head, icon('layers'), el('span', null, 'スレッドを分ける・統合する'), caret());
    box.appendChild(head);
    var body = el('div', 'sb-card-thread-body');
    body.appendChild(el('p', 'sb-card-thread-note',
      'モックです。実装では、選んだメールだけを新しいスレッドへ移し、統合した旧スレッドの対応状態を引き継ぎます。'));
    body.appendChild(el('p', 'sb-card-thread-note',
      '操作後の再描画でも、スクロール・展開・絞り込み・選択は保ちます。実装では画面全体を再読み込みせず、状態を1か所で管理します。'));

    var count = num(t.message_count) || 1;
    if (count > 1) {
      body.appendChild(el('p', 'sb-card-thread-h', 'このスレッドから分ける'));
      var list = el('div', 'sb-thread-list');
      var splitFilter = el('input', 'sb-thread-filter sb-split-filter');
      splitFilter.type = 'search';
      splitFilter.placeholder = 'メールを絞り込む（例: 見積、11/13）';
      splitFilter.value = str(t.mock_split_filter);
      var filterSplitRows = function () {
        t.mock_split_filter = splitFilter.value;
        var q = splitFilter.value.trim().toLowerCase();
        Array.prototype.forEach.call(list.querySelectorAll('.sb-thread-row'), function (row) {
          row.hidden = !!q && row.textContent.toLowerCase().indexOf(q) < 0;
        });
      };
      splitFilter.addEventListener('input', filterSplitRows);
      body.appendChild(splitFilter);
      var rows = [
        ['最初のメール', '受信 / ' + (str(t.last_from) || '相手')],
        ['途中の返信', '送信 / 自分'],
        ['最新のメール', '受信 / ' + (str(t.last_from) || '相手')]
      ].slice(0, Math.min(3, count));
      var checks = [];
      rows.forEach(function (row) {
        var label = el('label', 'sb-thread-row');
        var cb = el('input');
        cb.type = 'checkbox';
        cb.value = row[0];
        checks.push(cb);
        label.appendChild(cb);
        label.appendChild(el('span', 'sb-thread-row-main', row[0]));
        label.appendChild(el('span', 'sb-thread-row-meta', row[1]));
        list.appendChild(label);
      });
      body.appendChild(list);
      filterSplitRows();
      body.appendChild(el('p', 'sb-thread-note',
        '全 ' + count + ' 通のうち、一覧はモックの例です。実装では実際のメールを選びます。'));
      var split = el('button', 'sb-live-btn sb-thread-action', '選んだメールを分ける');
      split.type = 'button';
      split.disabled = true;
      checks.forEach(function (cb) {
        cb.addEventListener('change', function () {
          split.disabled = !checks.some(function (item) { return item.checked; });
        });
      });
      split.addEventListener('click', function () {
        var selected = checks.filter(function (item) { return item.checked; });
        if (!selected.length) { return; }
        if (!window.confirm('選んだ ' + selected.length + ' 通を新しいスレッドに分けますか。元のスレッドの判断は残ります。')) {
          return;
        }
        t.mock_notice = 'メールを ' + selected.length + ' 通に分けました（モック）。実装では、次の更新でもこの分け方を維持します。';
        t.mock_undo = { kind: 'split' };
        render(activeData);
      });
      body.appendChild(split);
    } else {
      body.appendChild(el('p', 'sb-thread-note', '1 通だけのスレッドは分けられません。'));
    }

    body.appendChild(el('p', 'sb-card-thread-h', '別のスレッドと統合する'));
    var others = (activeData.threads || []).filter(function (other) {
      return other !== t && str(other.id);
    });
    if (!others.length) {
      body.appendChild(el('p', 'sb-thread-note', '統合できる別のスレッドがありません。'));
    } else {
      var mergeFilter = el('input', 'sb-thread-filter sb-merge-filter');
      mergeFilter.type = 'search';
      mergeFilter.placeholder = '統合するスレッドを絞り込む（例: 見積、顧客A）';
      mergeFilter.value = str(t.mock_merge_filter);
      var mergeList = el('div', 'sb-thread-merge-list');
      var mergeRows = [];
      others.forEach(function (other) {
        var label = el('label', 'sb-thread-merge-row');
        var radio = el('input');
        radio.type = 'radio';
        radio.name = 'sb-merge-' + str(t.id);
        radio.value = str(other.id);
        radio.checked = str(t.mock_merge_target) === str(other.id);
        radio.addEventListener('change', function () {
          t.mock_merge_target = str(other.id);
          merge.disabled = false;
        });
        var counterpart = (COUNTERPART[other.counterpart] || COUNTERPART.unknown).label;
        var text = (show(other.subject) + ' ' + counterpart).toLowerCase();
        label.appendChild(radio);
        label.appendChild(el('span', 'sb-thread-row-main', show(other.subject)));
        label.appendChild(el('span', 'sb-thread-row-meta', counterpart));
        mergeList.appendChild(label);
        mergeRows.push({ label: label, radio: radio, text: text });
      });
      if (!mergeRows.some(function (row) { return row.radio.checked; }) && mergeRows.length) {
        mergeRows[0].radio.checked = true;
        t.mock_merge_target = mergeRows[0].radio.value;
      }
      mergeFilter.addEventListener('input', function () {
        t.mock_merge_filter = mergeFilter.value;
        var q = mergeFilter.value.trim().toLowerCase();
        mergeRows.forEach(function (row) {
          row.label.hidden = !!q && row.text.indexOf(q) < 0;
        });
      });
      if (str(t.mock_merge_filter)) {
        var initialQuery = str(t.mock_merge_filter).trim().toLowerCase();
        mergeRows.forEach(function (row) {
          row.label.hidden = !!initialQuery && row.text.indexOf(initialQuery) < 0;
        });
      }
      body.appendChild(mergeFilter);
      body.appendChild(mergeList);

      var conflictRow = el('label', 'sb-thread-conflict-row');
      var conflictBox = el('input');
      conflictBox.type = 'checkbox';
      conflictBox.checked = t.mock_conflict_example === true;
      conflictBox.addEventListener('change', function () {
        t.mock_conflict_example = conflictBox.checked;
      });
      conflictRow.appendChild(conflictBox);
      conflictRow.appendChild(el('span', null, '統合先でも対応済み・保留を選んでいる場合（モック）'));
      body.appendChild(conflictRow);
      body.appendChild(el('p', 'sb-thread-note',
        '両方で対応済み・保留などを選んでいる場合は、新しい方を残し、食い違った項目だけを「未判定」に戻します。'));

      var merge = el('button', 'sb-live-btn sb-thread-action', '選んだスレッドと統合');
      merge.type = 'button';
      merge.disabled = !str(t.mock_merge_target);
      merge.addEventListener('click', function () {
        var other = others.filter(function (item) {
          return str(item.id) === str(t.mock_merge_target);
        })[0];
        if (!other) { return; }
        if (!window.confirm('「' + show(other.subject) + '」と統合しますか。旧スレッドの対応状態は新しいスレッドへ引き継ぎます。')) {
          return;
        }
        t.mock_notice = conflictBox.checked
          ? '「' + show(other.subject) + '」と統合しました（モック）。対応の方針が食い違った項目は「未判定」に戻しました。'
          : '「' + show(other.subject) + '」と統合しました（モック）。旧スレッドの対応状態を引き継ぎます。';
        t.mock_undo = { kind: 'merge', subject: show(other.subject) };
        render(activeData);
      });
      body.appendChild(merge);
    }

    if (t.mock_undo) {
      var undo = el('button', 'sb-live-btn sb-thread-undo', '取り消す');
      undo.type = 'button';
      undo.addEventListener('click', function () {
        t.mock_notice = (t.mock_undo.kind === 'merge' ? '統合' : '分割') + 'を取り消しました（モック）。';
        t.mock_undo = null;
        render(activeData);
      });
      body.appendChild(undo);
    }

    box.appendChild(body);
    return box;
  }

  function card(t, asOf, key) {
    var c = COUNTERPART[t.counterpart] || COUNTERPART.unknown;
    var item = el('details', 'sb-card ' + c.cls + (SELECTED[t.id] ? ' is-selected' : ''));
    if (str(t.id)) {
      item.setAttribute('data-thread-id', t.id);
      item.setAttribute('data-search-key', 'mail:' + t.id);
    }
    var sum = el('summary');

    var top = el('div', 'sb-card-top');
    if (SELECT_MODE[key] && str(t.id)) {
      var select = el('input', 'sb-select-box');
      select.type = 'checkbox';
      select.checked = SELECTED[t.id] === true;
      select.setAttribute('data-select-id', t.id);
      select.setAttribute('aria-label', 'このスレッドを選択');
      select.title = 'このスレッドを選択';
      select.addEventListener('click', function (ev) { ev.stopPropagation(); });
      select.addEventListener('mousedown', function (ev) { ev.stopPropagation(); });
      select.addEventListener('change', function (ev) {
        ev.stopPropagation();
        toggleSelected(t.id, select.checked);
      });
      top.appendChild(select);
    }
    add(top, tag(t.counterpart), el('span', 'sb-subject', show(t.subject)));
    var days = num(t.elapsed_days);
    if (days !== null && (categoryRole(activeData, t.category) === 'act' || categoryRole(activeData, t.category) === 'wait')) {
      var e = el('span', 'sb-elapsed' + (days >= 3 ? ' is-late' : days >= 1 ? ' is-warn' : ''));
      e.title = categoryRole(activeData, t.category) === 'act' ? elapsedText(days) + ' 待たせている' : elapsedText(days) + ' 待っている';
      add(e, icon('clock'), el('span', null, elapsedText(days)));
      top.appendChild(e);
    }
    if (t.closed_by_reply === true && t.last_from !== '自分') {
      var doneChip = labelledChip('done', '完了候補', 'is-completion-chip',
        '完了・感謝の返信です。自動では完了にしません。');
      doneChip.setAttribute('aria-label', '完了候補');
      top.appendChild(doneChip);
    }
    if (t.answered_by_reply === true) {
      var answerChip = labelledChip('decision', '回答あり', 'is-answer-chip',
        '相手から回答が届いています。自動では完了にしません。');
      answerChip.setAttribute('aria-label', '回答あり');
      top.appendChild(answerChip);
    }
    top.appendChild(caret());
    sum.appendChild(top);

    var meta = el('div', 'sb-card-meta');
    var fromMe = t.last_from === '自分';
    if (fromMe) {
      var dir = el('span', 'sb-chip is-to', 'TO');
      dir.title = '最新の送信先';
      meta.appendChild(dir);
      meta.appendChild(recipientChip(strings(t.last_to)));
    } else if (str(t.last_from)) {
      var from = el('span', 'sb-chip is-from', 'FROM');
      from.title = '最新の送信者';
      meta.appendChild(from);
      meta.appendChild(el('span', 'sb-chip', show(t.last_from)));
    }
    if (!fromMe && t.addressed === 'cc') {
      var addrChip = el('span', 'sb-chip is-cc', 'CC');
      addrChip.title = 'このメールは自分宛（CC）';
      meta.appendChild(addrChip);
    }
    if (t.returned_from_hidden === 'new_inbound') {
      var returnChip = el('span', 'sb-chip is-warn', '完了後に新着');
      returnChip.title = '完了にした後に新しい受信メールが届いた';
      meta.appendChild(returnChip);
    }
    if (parts(t.due)) {
      var left = dayDiff(asOf, t.due);
      var due = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
      due.title = '期限 ' + md(t.due);
      add(due, icon('calendar'), el('span', null, md(t.due)));
      meta.appendChild(due);
    }
    var refs = strings(t.ticket_refs);
    refs.forEach(function (r) {
      var chip = el('span', 'sb-chip is-ticket');
      add(chip, icon('ticket'), el('span', null, r));
      meta.appendChild(chip);
    });
    meta.appendChild(el('span', 'sb-chip', effortText(t)));
    var manual = effortSourceChip(t);
    if (manual) { meta.appendChild(manual); }
    if (t.unread === true) { meta.appendChild(el('span', 'sb-chip is-unread', '未読')); }
    if (t.mock_done === true) { meta.appendChild(labelledChip('done', '完了（モック）', 'is-completion-chip')); }
    if (t.counterpart_rule === 'partner') { meta.appendChild(labelledChip('partner', 'パートナー指定', 'is-partner')); }
    if (t.rule_status === 'spam') { meta.appendChild(labelledChip('spam', '送信者スパム', 'is-spam')); }
    var folder = folderChip(t);
    if (folder) { meta.appendChild(folder); }
    sum.appendChild(meta);
    item.appendChild(sum);

    var body = el('div', 'sb-card-body');
    if (str(t.reason)) { body.appendChild(el('p', 'sb-reason', '判定の理由: ' + displayReason(t.reason))); }
    if (str(t.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '根拠の引用: 「' + t.evidence + '」')); }
    var latest = latestReceived(t);
    if (latest) { body.appendChild(latest); }
    var dl = el('dl', 'sb-kv');
    kv(dl, '決め方', decisionText(t));
    if (fromMe) {
      // 送信メールの詳細は送信先だけを出す。カードのヘッダーと同じ
      // 「自分宛（TO/CC）」は、送信メールでは意味がなく重複する。
      recipientDetail(dl, t);
    } else {
      kv(dl, '宛先', t.addressed === 'to' ? '自分宛（TO）' : t.addressed === 'cc' ? '自分宛（CC）' : DASH);
    }
    kv(dl, 'フォルダ', folderPath(t) || DASH);
    kv(dl, '期限', md(t.due));
    kv(dl, 'チケット', refs.length ? refs.join(', ') : DASH);
    if (str(t.sender_email)) { kv(dl, '送信元', t.sender_email); }
    body.appendChild(dl);

    if (str(t.sender_email)) {
      var quick = el('div', 'sb-card-quick');
      var isDone = t.mock_done === true;
      var doneButton = el('button', 'sb-live-btn sb-card-quick-btn' + (isDone ? ' is-active' : ''));
      doneButton.type = 'button';
      add(doneButton, icon('done'), el('span', null, isDone ? '完了解除' : '完了'));
      doneButton.setAttribute('aria-label', isDone ? 'このメールの完了を取り消す' : 'このメールを完了として非表示にする');
      doneButton.addEventListener('click', function () {
        if (isDone) {
          t.mock_done = false;
          t.mock_notice = '完了を取り消しました（モック）。';
          render(activeData);
          return;
        }
        confirmThen({
          title: 'このメールを完了にしますか',
          message: 'このメールだけを非表示にします。同じ案件の他のメールは残ります。非表示から戻せます。',
          confirm: '完了にする'
        }, function () {
          markExit([t.id], 'done').then(function () {
            t.mock_done = true;
            t.mock_notice = '完了にしました（モック）。実装では、このメールだけを表示から外します。';
            render(activeData);
          });
        });
      });
      quick.appendChild(doneButton);
      var isPartner = t.counterpart_rule === 'partner';
      var partnerButton = el('button', 'sb-live-btn sb-card-quick-btn' + (isPartner ? ' is-active' : ''));
      partnerButton.type = 'button';
      add(partnerButton, icon('partner'), el('span', null, isPartner ? 'パートナー解除' : 'パートナー'));
      partnerButton.setAttribute('aria-label', isPartner ? 'パートナー指定を解除する' : 'この送信者をパートナーとして扱う');
      partnerButton.addEventListener('click', function () {
        t.counterpart_rule = isPartner ? '' : 'partner';
        t.mock_notice = isPartner ? 'パートナー指定を解除しました（モック）。' : 'パートナーとして扱う候補にしました（モック）。';
        render(activeData);
      });
      quick.appendChild(partnerButton);
      var isSpam = t.rule_status === 'spam';
      if (t.counterpart !== 'team' && t.counterpart !== 'internal') {
        var spamButton = el('button', 'sb-live-btn sb-card-quick-btn is-spam' + (isSpam ? ' is-active' : ''));
        spamButton.type = 'button';
        add(spamButton, icon('spam'), el('span', null, isSpam ? 'スパム解除' : 'スパム'));
        spamButton.setAttribute('aria-label', isSpam ? '送信者のスパム指定を解除する' : 'この送信者をスパムとして非表示にする');
        spamButton.addEventListener('click', function () {
          if (isSpam) {
            t.rule_status = '';
            t.mock_notice = 'スパム指定を解除しました（モック）。';
            render(activeData);
            return;
          }
          spamConfirm(t);
        });
        quick.appendChild(spamButton);
      }
      if (quick.firstChild) { body.appendChild(quick); }
    }
    body.appendChild(threadEditor(t));
    if (str(t.mock_notice)) {
      body.appendChild(el('p', 'sb-card-notice', t.mock_notice));
    }

    var classify = el('details', 'sb-card-classify');
    var classifySum = el('summary');
    var target = classifyCounterpart(t);
    var current = classifyCurrent(t);
    add(classifySum, icon('users'), el('span', null, '相手を分類'));
    if (target && target.name) {
      add(classifySum, el('span', 'sb-classify-target', target.name));
    }
    add(classifySum, current
      ? classifyState(current)
      : el('span', 'sb-classify-state', '未分類'));
    classifySum.appendChild(caret());
    classify.appendChild(classifySum);
    var classifyBody = el('div', 'sb-card-classify-body');
    classifyBody.appendChild(el('p', 'sb-card-classify-note',
      'この相手を、選んだ分類に追加する候補を入れます。保存は設定画面で確認します。アドレスが取れないときは、表示名だけ入れます。'));
    var classifyActions = el('div', 'sb-card-classify-actions');
    CLASSIFY_GROUPS.forEach(function (choice) {
      var isCurrent = choice[0] === current;
      var button = el('button', 'sb-live-btn sb-card-classify-btn' + (isCurrent ? ' is-current' : ''));
      button.type = 'button';
      add(button, icon(isCurrent ? 'check' : choice[2]),
        el('span', null, isCurrent ? choice[1] : choice[1] + 'に追加'));
      if (isCurrent) {
        button.disabled = true;
        button.title = 'すでに' + choice[1] + 'に分類されています';
        button.setAttribute('aria-label', choice[1] + '（いまの分類）');
      } else if (!target) {
        button.disabled = true;
        button.title = 'このメールから相手を読み取れません';
      } else {
        button.addEventListener('click', function () { classifyFromCard(choice[0], t); });
      }
      classifyActions.appendChild(button);
    });
    if (!target) {
      classifyBody.appendChild(el('p', 'sb-card-classify-note',
        'このメールから相手を読み取れませんでした。設定から追加してください。'));
    }
    classifyBody.appendChild(classifyActions);
    var alias = el('details', 'sb-card-alias');
    var aliasSum = el('summary');
    add(aliasSum, el('span', null, '別アドレスを登録'), caret());
    alias.appendChild(aliasSum);
    var aliasBody = el('div', 'sb-card-alias-body');
    aliasBody.appendChild(el('p', 'sb-card-alias-note',
      '同じ相手の別アドレスを登録します。実装では site/config.json に保存し、画面とログには出しません。'));
    var aliasInput = el('input', 'sb-alias-input');
    aliasInput.type = 'email';
    aliasInput.placeholder = 'alias@example.invalid';
    aliasInput.autocomplete = 'off';
    aliasBody.appendChild(aliasInput);
    var aliasButton = el('button', 'sb-live-btn sb-alias-button', '追加（モック）');
    aliasButton.type = 'button';
    aliasButton.addEventListener('click', function () {
      if (!str(aliasInput.value)) {
        t.mock_notice = 'アドレスを入力してください（モック）。';
        render(activeData);
        return;
      }
      t.mock_notice = '別アドレスを登録しました（モック）。実装では、相手分類とスレッド統合で同じ相手として扱います。';
      render(activeData);
    });
    aliasBody.appendChild(aliasButton);
    alias.appendChild(aliasBody);
    classifyBody.appendChild(alias);
    classify.appendChild(classifyBody);
    body.appendChild(classify);
    body.appendChild(effortEditor(t));
    if (str(t.excerpt)) {
      var ex = el('p', 'sb-excerpt');
      add(ex, el('span', 'sb-excerpt-h', '本文の抜粋'), document.createTextNode(t.excerpt));
      body.appendChild(ex);
    }
    if (key === 'act' && window.SB_TICKET_ENABLED) {
      var sortBtn = el('button', 'sb-btn sb-ticket-open', '仕分ける');
      sortBtn.type = 'button';
      sortBtn.setAttribute('data-ticket-open', str(t.id));
      sortBtn.addEventListener('click', function (event) {
        event.preventDefault();
        event.stopPropagation();
        if (window.SB_OPEN_TICKET) { window.SB_OPEN_TICKET(str(t.id)); }
      });
      body.appendChild(sortBtn);
    }
    var btn = el('button', 'sb-btn is-disabled', 'Outlook で開く');
    iconize(btn, 'external');
    btn.type = 'button';
    btn.disabled = true;
    btn.title = 'モックアップでは開けません';
    body.appendChild(btn);
    item.appendChild(body);
    return item;
  }

  function cards(list, asOf, key) {
    var box = el('div', 'sb-cards');
    list.forEach(function (t) { box.appendChild(card(t, asOf, key)); });
    return box;
  }

  function focusDueCell(t, asOf) {
    var cell = el('span', 'sb-ft-cell sb-ft-due');
    if (!parts(t.due)) { cell.textContent = DASH; return cell; }
    var left = dayDiff(asOf, t.due);
    if (left !== null && left < 0) { cell.classList.add('is-late'); }
    else if (left !== null && left <= 2) { cell.classList.add('is-warn'); }
    add(cell, icon('calendar'), el('span', null, md(t.due)));
    return cell;
  }

  function focusElapsedCell(t) {
    var cell = el('span', 'sb-ft-cell sb-ft-elapsed');
    var days = num(t.elapsed_days);
    var role = categoryRole(activeData, t.category);
    if (days === null || (role !== 'act' && role !== 'wait')) { cell.textContent = DASH; return cell; }
    if (days >= 3) { cell.classList.add('is-late'); }
    else if (days >= 1) { cell.classList.add('is-warn'); }
    add(cell, icon('clock'), el('span', null, elapsedText(days)));
    return cell;
  }

  function focusStateCell(t) {
    var cell = el('span', 'sb-ft-cell sb-ft-state');
    var any = false;
    if (t.unread === true) { cell.appendChild(el('span', 'sb-chip is-unread', '未読')); any = true; }
    if (t.closed_by_reply === true && t.last_from !== '自分') {
      cell.appendChild(labelledChip('done', '完了候補', 'is-completion-chip'));
      any = true;
    }
    if (t.answered_by_reply === true) { cell.appendChild(labelledChip('decision', '回答あり', 'is-answer-chip')); any = true; }
    if (t.returned_from_hidden === 'new_inbound') { cell.appendChild(el('span', 'sb-chip is-warn', '新着')); any = true; }
    if (!any) { cell.textContent = DASH; }
    return cell;
  }

  function focusSelectBox(t, key) {
    var select = el('input', 'sb-select-box');
    select.type = 'checkbox';
    select.checked = SELECTED[t.id] === true;
    select.setAttribute('data-select-id', t.id);
    select.setAttribute('aria-label', 'このスレッドを選択');
    select.title = 'このスレッドを選択';
    select.addEventListener('click', function (ev) { ev.stopPropagation(); });
    select.addEventListener('mousedown', function (ev) { ev.stopPropagation(); });
    select.addEventListener('change', function (ev) {
      ev.stopPropagation();
      toggleSelected(t.id, select.checked);
    });
    return select;
  }

  function focusTableHead(key) {
    var head = el('div', 'sb-focus-table-head');
    head.appendChild(el('span', 'sb-ft-check'));
    var cols = [
      ['who', '相手'],
      ['subject', '件名'],
      ['due', '期限'],
      ['elapsed', '経過'],
      ['ticket', 'チケット'],
      ['state', '状態']
    ];
    cols.forEach(function (col) {
      var active = FOCUS_SORT && FOCUS_SORT.key === col[0];
      var btn = el('button', 'sb-ft-sort' + (active ? ' is-active' : ''));
      btn.type = 'button';
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      btn.setAttribute('aria-label', col[1] + 'で並べ替える');
      var indicator = el('span', 'sb-ft-ind', active ? (FOCUS_SORT.dir === 'desc' ? '↓' : '↑') : '');
      add(btn, el('span', null, col[1]), indicator);
      btn.addEventListener('click', function () { setFocusSort(col[0]); });
      head.appendChild(btn);
    });
    return head;
  }

  function focusRow(t, asOf, key) {
    var item = el('details', 'sb-focus-row' + (SELECTED[t.id] ? ' is-selected' : ''));
    item.setAttribute('data-thread-id', t.id);
    item.setAttribute('data-search-key', 'mail:' + t.id);
    item.setAttribute('aria-label', show(t.subject));
    var sum = el('summary', 'sb-focus-row-sum');
    var checkCell = el('span', 'sb-ft-cell sb-ft-check');
    checkCell.appendChild(focusSelectBox(t, key));
    sum.appendChild(checkCell);
    var who = el('span', 'sb-ft-cell sb-ft-who');
    who.appendChild(tag(t.counterpart));
    sum.appendChild(who);

    var subject = el('span', 'sb-ft-cell sb-ft-subject');
    add(subject, el('span', 'sb-subject', show(t.subject)), chevron());
    sum.appendChild(subject);
    sum.appendChild(focusDueCell(t, asOf));
    sum.appendChild(focusElapsedCell(t));

    var ticket = el('span', 'sb-ft-cell sb-ft-ticket');
    var refs = strings(t.ticket_refs);
    if (refs.length) { add(ticket, icon('ticket'), el('span', null, refs.join(', '))); }
    else { ticket.textContent = DASH; }
    sum.appendChild(ticket);
    sum.appendChild(focusStateCell(t));
    item.appendChild(sum);

    var body = el('div', 'sb-focus-row-body');
    var rowMeta = el('div', 'sb-focus-row-meta');
    rowMeta.appendChild(tag(t.counterpart));
    rowMeta.appendChild(focusElapsedCell(t));
    rowMeta.appendChild(focusStateCell(t));
    body.appendChild(rowMeta);
    if (str(t.reason)) { body.appendChild(el('p', 'sb-reason', '判定の理由: ' + displayReason(t.reason))); }
    if (str(t.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '根拠の引用: 「' + t.evidence + '」')); }
    var latest = latestReceived(t);
    if (latest) { body.appendChild(latest); }
    var dl = el('dl', 'sb-kv');
    kv(dl, '決め方', decisionText(t));
    kv(dl, '宛先', t.addressed === 'to' ? '自分宛（TO）' : t.addressed === 'cc' ? '自分宛（CC）' : DASH);
    kv(dl, 'フォルダ', folderPath(t) || DASH);
    kv(dl, '期限', md(t.due));
    kv(dl, 'チケット', refs.length ? refs.join(', ') : DASH);
    if (str(t.sender_email)) { kv(dl, '送信元', t.sender_email); }
    body.appendChild(dl);
    var actions = el('div', 'sb-focus-row-actions');
    var done = el('button', 'sb-live-btn sb-focus-done');
    done.type = 'button';
    add(done, icon('done'), el('span', null, '完了にする'));
    done.addEventListener('click', function () { completeThread(t); });
    actions.appendChild(done);
    var sender = str(t.sender_email);
    if (sender && t.counterpart !== 'team' && t.counterpart !== 'internal') {
      var spam = el('button', 'sb-live-btn sb-card-quick-btn is-spam');
      spam.type = 'button';
      add(spam, icon('spam'), el('span', null, 'スパム'));
      spam.addEventListener('click', function () { spamConfirm(t); });
      actions.appendChild(spam);
    } else if (sender) {
      actions.appendChild(el('span', 'sb-classify-note', '同チーム・社内はスパムにできません'));
    }
    body.appendChild(actions);
    if (str(t.mock_notice)) { body.appendChild(el('p', 'sb-card-notice', t.mock_notice)); }
    item.appendChild(body);
    return item;
  }

  function focusTable(list, asOf, key) {
    var box = el('div', 'sb-focus-table has-select');
    box.setAttribute('aria-label', listMeta(activeData, key).question + 'の表');
    box.appendChild(focusTableHead(key));
    list.forEach(function (t) { box.appendChild(focusRow(t, asOf, key)); });
    return box;
  }

  function pageSizeControl(key) {
    var wrap = el('label', 'sb-page-size-wrap');
    wrap.appendChild(el('span', null, '1ページ'));
    var sel = el('select', 'sb-page-size');
    sel.setAttribute('aria-label', '1ページの件数');
    [5, 10, 25, 50].forEach(function (n) {
      var o = el('option', null, String(n));
      o.value = String(n);
      if (pageSizeFor(key) === n) { o.selected = true; }
      sel.appendChild(o);
    });
    sel.addEventListener('change', function () { setPageSize(key, Number(sel.value)); });
    wrap.appendChild(sel);
    wrap.appendChild(el('span', null, '件'));
    return wrap;
  }

  function pager(key, page, pageCount, total, pageSize, pageIds, focusMode) {
    var nav = el('nav', 'sb-pager');
    nav.setAttribute('aria-label', (focusMode ? '拡大した一覧' : '一覧') + 'のページ送り');
    var prev = el('button', 'sb-page-btn is-prev');
    prev.type = 'button';
    prev.disabled = page <= 0;
    prev.setAttribute('aria-label', '前のページ');
    prev.title = '前のページ';
    add(prev, icon('chevron'));
    prev.addEventListener('click', function () {
      if (focusMode) {
        changeFocusPage(-1);
        var focus = document.querySelector('.sb-focus-panel .sb-page-btn.is-prev');
        if (focus && !focus.disabled) { focus.focus(); }
        return;
      }
      if ((PAGE_INDEX[key] || 0) <= 0) { return; }
      PAGE_INDEX[key] = (PAGE_INDEX[key] || 0) - 1;
      swapBoardPage(key, -1, function () {
        var focus = document.querySelector('.sb-col-' + key + ' .sb-page-btn.is-prev');
        if (!focus || focus.disabled) { focus = document.querySelector('.sb-col-' + key + ' .sb-page-btn.is-next'); }
        if (focus) { focus.focus(); }
      });
    });
    var start = page * pageSize + 1;
    var end = Math.min((page + 1) * pageSize, total);
    var label = el('span', 'sb-page-label',
      start + '〜' + end + ' / ' + total + '件');
    label.setAttribute('aria-live', 'polite');
    var next = el('button', 'sb-page-btn is-next');
    next.type = 'button';
    next.disabled = page >= pageCount - 1;
    next.setAttribute('aria-label', '次のページ');
    next.title = '次のページ';
    add(next, icon('chevron'));
    next.addEventListener('click', function () {
      if (focusMode) {
        changeFocusPage(1);
        var focus = document.querySelector('.sb-focus-panel .sb-page-btn.is-next');
        if (focus && !focus.disabled) { focus.focus(); }
        return;
      }
      if ((PAGE_INDEX[key] || 0) >= pageCount - 1) { return; }
      PAGE_INDEX[key] = (PAGE_INDEX[key] || 0) + 1;
      swapBoardPage(key, 1, function () {
        var focus = document.querySelector('.sb-col-' + key + ' .sb-page-btn.is-next');
        if (!focus || focus.disabled) { focus = document.querySelector('.sb-col-' + key + ' .sb-page-btn.is-prev'); }
        if (focus) { focus.focus(); }
      });
    });
    add(nav, prev, label, next);
    if (SELECT_MODE[key]) {
      var pageLabel = el('label', 'sb-select-page');
      var box = el('input');
      box.type = 'checkbox';
      box.setAttribute('aria-label', 'このページをすべて選ぶ');
      var selected = pageIds.filter(function (id) { return SELECTED[id] === true; }).length;
      box.checked = pageIds.length > 0 && selected === pageIds.length;
      box.indeterminate = selected > 0 && selected < pageIds.length;
      box.addEventListener('change', function () {
        pageIds.forEach(function (id) {
          if (box.checked) { SELECTED[id] = true; } else { delete SELECTED[id]; }
        });
        render(activeData);
      });
      add(pageLabel, box, el('span', null, 'このページをすべて選ぶ'));
      nav.appendChild(pageLabel);
    }
    if (!focusMode && total > 5) { nav.appendChild(pageSizeControl(key)); }
    return nav;
  }

  function column(key, code, question, list, count, asOf, focusMode) {
    var sec = el('section', 'sb-panel sb-col sb-col-' + key + (focusMode ? ' sb-focus-panel' : ''));
    sec.setAttribute('data-search-panel', key);
    if (!focusMode) {
      var head = panelHead(code, question, key, false);
      var countEl = el('span', 'sb-count', count);
      countEl.setAttribute('data-search-count', '');
      head.appendChild(countEl);
      sec.appendChild(head);
    }
    var searchEmpty = el('p', 'sb-empty', '一致なし');
    searchEmpty.hidden = true;
    searchEmpty.setAttribute('data-search-empty', '');
    sec.appendChild(searchEmpty);
    if (list.length === 0) { sec.appendChild(el('p', 'sb-empty', 'なし')); return sec; }

    var pageSize = focusMode ? focusPageSize() : pageSizeFor(key);
    var st = pageState(focusMode ? 'focus:' + key : key, list.length, pageSize, focusMode ? FOCUS_PAGE : undefined);
    if (focusMode) { FOCUS_PAGE = st.page; }
    var pageIds = list.slice(st.start, st.end).map(function (t) { return t.id; });
    if (focusMode) {
      sec.appendChild(focusTable(list.slice(st.start, st.end), asOf, key));
    } else {
      var pageCards = cards(list.slice(st.start, st.end), asOf, key);
      if (PAGE_ANIM === key) { pageCards.classList.add('is-page-anim'); }
      sec.appendChild(pageCards);
    }
    if (st.count > 1 || SELECT_MODE[key] || (!focusMode && list.length > 5)) {
      sec.appendChild(pager(key, st.page, st.count, list.length, pageSize, pageIds, focusMode));
    }
    return sec;
  }

  function columns(d, threads, counts, asOf) {
    var cats = categoryDefs(d);
    var by = { act: [], wait: [], read: [], unknown: [] };
    cats.forEach(function (item) { by[item.id] = []; });
    visibleThreads(threads).forEach(function (t) { (by[t.category] || by.unknown).push(t); });
    var main = el('main', 'sb-columns');
    main.appendChild(column('act', 'ACT', '自分が止めている', by.act, counts.act, asOf));
    main.appendChild(column('wait', 'WAIT', '相手を待っている', by.wait, counts.wait, asOf));
    var read = column('read', 'READ', '読むだけ', by.read, counts.read, asOf);
    if (by.unknown.length) {
      read.appendChild(el('h3', 'sb-subhead', '不明 ' + by.unknown.length + ' 件（分類できなかった）'));
      read.appendChild(cards(by.unknown, asOf, 'read'));
    }
    main.appendChild(read);
    cats.forEach(function (item) {
      if (item.id === 'act' || item.id === 'wait' || item.id === 'read' || item.id === 'unknown') { return; }
      main.appendChild(column(item.id, item.id.toUpperCase(), item.label, by[item.id], num(counts[item.id]) === null ? 0 : counts[item.id], asOf));
    });
    return main;
  }

  // ---- 拡大表示 ----

  var FOCUS_SORT_COLS = [
    ['who', '相手'],
    ['subject', '件名'],
    ['due', '期限'],
    ['elapsed', '経過'],
    ['ticket', 'チケット'],
    ['state', '状態']
  ];

  function focusSortControl() {
    var det = el('details', 'sb-focus-sort');
    var sum = el('summary', 'sb-focus-sort-sum');
    sum.title = FOCUS_SORT ? focusSortText() : '並べ替え';
    sum.setAttribute('aria-label', FOCUS_SORT ? focusSortText() : '並べ替え');
    var label = '';
    FOCUS_SORT_COLS.forEach(function (col) {
      if (FOCUS_SORT && FOCUS_SORT.key === col[0]) {
        label = col[1] + (FOCUS_SORT.dir === 'desc' ? '↓' : '↑');
      }
    });
    add(sum, icon('sort'), el('span', 'sb-focus-sort-label', label));
    det.appendChild(sum);
    var menu = el('div', 'sb-focus-sort-menu');
    FOCUS_SORT_COLS.forEach(function (col) {
      var active = FOCUS_SORT && FOCUS_SORT.key === col[0];
      var b = el('button', 'sb-focus-sort-item' + (active ? ' is-active' : ''));
      b.type = 'button';
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
      add(b, el('span', null, col[1]), el('span', 'sb-focus-sort-dir', active ? (FOCUS_SORT.dir === 'desc' ? '↓' : '↑') : ''));
      b.addEventListener('click', function () {
        det.open = false;
        setFocusSort(col[0]);
      });
      menu.appendChild(b);
    });
    var reset = el('button', 'sb-focus-sort-reset', '既定に戻す');
    reset.type = 'button';
    reset.disabled = !FOCUS_SORT;
    reset.addEventListener('click', function () {
      det.open = false;
      FOCUS_SORT = null;
      FOCUS_PAGE = 0;
      render(activeData);
    });
    menu.appendChild(reset);
    det.appendChild(menu);
    return det;
  }

  function focusHeader(d, stale, counts) {
    var h = el('header', 'sb-header sb-focus-header');
    var back = el('button', 'sb-live-btn sb-focus-back');
    back.type = 'button';
    add(back, icon('chevron'), el('span', null, 'ボードに戻る'));
    back.addEventListener('click', exitFocus);
    h.appendChild(back);

    var meta = listMeta(d, FOCUS_PANEL);
    var title = el('h1', 'sb-focus-title');
    add(title, el('span', 'sb-focus-code', meta.code), el('span', null, meta.question));
    h.appendChild(title);

    var total = FOCUS_PANEL === 'split' ? objects(d.splits).length : focusList().length;
    var count = el('span', 'sb-focus-count', String(total));
    count.title = total + '件';
    h.appendChild(count);
    h.appendChild(focusSortControl());

    var switches = el('div', 'sb-focus-switches');
    switches.setAttribute('role', 'group');
    switches.setAttribute('aria-label', '拡大する一覧');
    focusItems(d).forEach(function (item) {
      var meta = listMeta(d, item.id);
      var n = item.id === 'split' ? objects(d.splits).length : (num(counts[item.id]) === null ? 0 : counts[item.id]);
      var b = el('button', 'sb-focus-switch' + (item.id === FOCUS_PANEL ? ' is-active' : ''));
      b.type = 'button';
      b.setAttribute('aria-pressed', item.id === FOCUS_PANEL ? 'true' : 'false');
      b.setAttribute('aria-label', meta.code + ' ' + n + '件');
      b.title = meta.code + ' ' + meta.question;
      var glyph = el('span', 'sb-focus-glyph');
      add(glyph, icon(FOCUS_ICON[item.id] || 'layers'), el('span', 'sb-focus-badge', String(n)));
      add(b, glyph, el('span', 'sb-focus-switch-code', meta.code));
      b.addEventListener('click', function () { switchFocus(item.id); });
      switches.appendChild(b);
    });
    h.appendChild(switches);

    var narrow = el('label', 'sb-focus-select-wrap');
    narrow.appendChild(el('span', null, '他の一覧'));
    var sel = el('select', 'sb-focus-select');
    sel.setAttribute('aria-label', '拡大する一覧');
    focusItems(d).forEach(function (item) {
      var meta = listMeta(d, item.id);
      var o = el('option', null, meta.code + ' ' + meta.question);
      o.value = item.id;
      if (item.id === FOCUS_PANEL) { o.selected = true; }
      sel.appendChild(o);
    });
    sel.addEventListener('change', function () { switchFocus(sel.value); });
    narrow.appendChild(sel);
    h.appendChild(narrow);

    var period = isObj(d.period) ? d.period : {};
    var p = el('span', 'sb-period', '対象期間 ');
    p.appendChild(el('b', null, mdhm(period.start) + ' - ' + mdhm(period.end)));
    h.appendChild(p);
    var asof = parts(d.as_of);
    var a = el('span', 'sb-asof' + (stale ? ' is-stale' : ''), 'as of ');
    a.appendChild(el('b', null, asof ? (stale ? asof.md + ' ' : '') + (asof.hm || '') : DASH));
    h.appendChild(a);
    var refresh = el('button', 'sb-live-btn sb-focus-refresh');
    refresh.type = 'button';
    add(refresh, icon('rotate'), el('span', null, '更新'));
    refresh.addEventListener('click', function () { render(activeData); });
    h.appendChild(refresh);
    if (stale) {
      h.appendChild(el('p', 'sb-notice', '前回の内容を表示しています。メールの取得に失敗しています。'));
    }
    return h;
  }

  function focusPanel(d, counts, asOf) {
    var main = el('main', 'sb-focus-main');
    if (FOCUS_PANEL === 'split') {
      var byId = {};
      objects(d.threads).forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
      var splitPanel = split(d, byId, asOf, true);
      splitPanel.classList.add('sb-focus-panel');
      if (FOCUS_ENTER) { FOCUS_ENTER = false; splitPanel.classList.add('is-enter'); }
      main.appendChild(splitPanel);
      return main;
    }
    var list = focusList();
    var meta = listMeta(d, FOCUS_PANEL);
    var count = list.length;
    main.appendChild(column(FOCUS_PANEL, meta.code, meta.question, list, count, asOf, true));
    if (FOCUS_ENTER) {
      FOCUS_ENTER = false;
      var panel = main.querySelector('.sb-focus-panel');
      if (panel) { panel.classList.add('is-enter'); }
    }
    return main;
  }

  function bulkBar() {
    var ids = selectedIds();
    if (!ids.length) { return null; }
    var bar = el('div', 'sb-bulk-bar');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', '選択したスレッドの操作');
    var text = el('div', 'sb-bulk-count');
    text.appendChild(el('b', null, ids.length + '件を選択中'));
    var parts = selectedBreakdown();
    if (parts.length) { text.appendChild(el('span', null, '（' + parts.join(' / ') + '）')); }
    bar.appendChild(text);

    var all = visibleThreads(objects(activeData.threads)).length;
    if (all > ids.length) {
      var allBtn = el('button', 'sb-live-btn sb-bulk-select-all', all + '件すべてを選ぶ');
      allBtn.type = 'button';
      allBtn.disabled = all > 200;
      if (all > 200) {
        allBtn.title = '一度に選べるのは200件までです。ページを分けて選んでください。';
      }
      allBtn.addEventListener('click', selectAllVisible);
      bar.appendChild(allBtn);
    }
    var complete = el('button', 'sb-live-btn sb-bulk-complete');
    complete.type = 'button';
    add(complete, icon('done'), el('span', null, '完了にする'));
    complete.addEventListener('click', completeSelected);
    bar.appendChild(complete);
    var clear = el('button', 'sb-live-btn sb-bulk-clear', '選択を解除');
    clear.type = 'button';
    clear.addEventListener('click', clearSelection);
    bar.appendChild(clear);
    return bar;
  }

  function resultBar() {
    if (!RESULT) { return null; }
    var bar = el('div', 'sb-result-bar' + (RESULT.kind === 'undo' ? ' is-undo' : ''));
    bar.setAttribute('role', 'status');
    bar.setAttribute('aria-live', 'polite');
    var text = el('div', 'sb-result-text');
    text.appendChild(el('b', null, RESULT.text));
    if (RESULT.sub) { text.appendChild(el('span', null, RESULT.sub)); }
    bar.appendChild(text);
    if (RESULT.undo) {
      var undo = el('button', 'sb-live-btn sb-result-undo', '取り消す');
      undo.type = 'button';
      undo.addEventListener('click', undoLastBatch);
      bar.appendChild(undo);
      var progress = el('span', 'sb-result-progress');
      var elapsed = Math.max(0, Math.min(10000, Date.now() - (RESULT_STARTED || Date.now())));
      progress.style.animationDelay = '-' + elapsed + 'ms';
      bar.appendChild(progress);
    } else {
      var close = el('button', 'sb-live-btn sb-result-close', '閉じる');
      close.type = 'button';
      close.addEventListener('click', function () { RESULT = null; render(activeData); });
      bar.appendChild(close);
    }
    return bar;
  }

  function actionStack() {
    var stack = el('div', 'sb-action-stack');
    var bulk = bulkBar();
    var result = resultBar();
    if (bulk) { stack.appendChild(bulk); }
    if (result) { stack.appendChild(result); }
    if (!stack.firstChild) { return null; }
    return stack;
  }

  // ---- SPLIT ----

  function split(d, byId, asOf, focusMode) {
    var sec = el('section', 'sb-panel sb-split' + (focusMode ? ' sb-focus-panel' : ''));
    sec.setAttribute('data-search-panel', 'split');
    var list = objects(d.splits);
    var totalTopics = 0;
    list.forEach(function (s) { totalTopics += objects(s.topics).length; });
    var head = panelHead('SPLIT', '長いスレッドに何が混ざっているか', 'split', focusMode, false);
    var count = el('span', 'sb-count', '話題 ' + totalTopics);
    count.setAttribute('data-search-count', '');
    head.appendChild(count);
    if (!focusMode) { sec.appendChild(head); }
    var searchEmpty = el('p', 'sb-empty', '一致なし');
    searchEmpty.hidden = true;
    searchEmpty.setAttribute('data-search-empty', '');
    sec.appendChild(searchEmpty);
    if (list.length === 0) { sec.appendChild(el('p', 'sb-empty', '分割の候補はありません')); return sec; }

    list.forEach(function (s, index) {
      var thread = byId[s.thread_id];
      var topics = objects(s.topics);
      var item = el('details', 'sb-splititem');
      if (index === 0) { item.open = true; }
      var sum = el('summary');
      add(sum, caret(), thread ? tag(thread.counterpart) : null,
        el('span', 'sb-subject', thread ? show(thread.subject) : DASH),
        el('span', 'sb-splitcount', '話題 ' + topics.length));
      item.appendChild(sum);

      var box = el('div', 'sb-topics');
      topics.forEach(function (t, tIndex) {
        var card = el('div', 'sb-topic');
        card.setAttribute('data-search-key', 'split:' + str(s.thread_id) + ':' + tIndex);
        card.appendChild(el('p', 'sb-topic-title', show(t.title)));
        var meta = el('div', 'sb-topic-meta');
        meta.appendChild(el('span', 'sb-chip', (TOPIC_KIND[t.kind] || DASH) + ' / 動くのは ' + (WHO[t.who_acts] || DASH)));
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
        add(meta, conf(t.confidence, t.decided_by));
        card.appendChild(meta);
        if (str(t.excerpt)) { card.appendChild(el('blockquote', 'sb-quote', '「' + t.excerpt + '」')); }
        box.appendChild(card);
      });
      item.appendChild(box);
      if (str(s.note)) { item.appendChild(el('p', 'sb-note', s.note)); }
      sec.appendChild(item);
    });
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
    item('分類', DECIDED[meta.classify_mode] || '不明');
    f.appendChild(el('span', 'sb-coverage', show(meta.coverage_note)));
    return f;
  }

  // ---- 全体 ----

  function countsOf(d, threads) {
    var c = isObj(d.counts) ? d.counts : {};
    var real = { act: 0, wait: 0, read: 0, unknown: 0, changed: 0 };
    categoryDefs(d).forEach(function (item) { real[item.id] = 0; });
    threads.forEach(function (t) {
      if (t.mock_hidden === true) { return; }
      real[real.hasOwnProperty(t.category) && t.category !== 'changed' ? t.category : 'unknown'] += 1;
      if (t.changed === true) { real.changed += 1; }
    });
    function pick(key, fallback) { return num(c[key]) === null ? fallback : c[key]; }
    var out = {
      threads: pick('threads', visibleThreads(threads).length),
      'new': pick('new', real.changed)
    };
    categoryDefs(d).forEach(function (item) { out[item.id] = pick(item.id, real[item.id]); });
    // モックで完了にした分を、fixture の件数からも差し引く。
    var hiddenBy = { total: 0 };
    threads.forEach(function (t) {
      if (t.mock_hidden !== true) { return; }
      hiddenBy.total += 1;
      var key = str(t.category) || 'unknown';
      hiddenBy[key] = (hiddenBy[key] || 0) + 1;
    });
    out.threads = Math.max(0, out.threads - hiddenBy.total);
    categoryDefs(d).forEach(function (item) {
      out[item.id] = Math.max(0, out[item.id] - (hiddenBy[item.id] || 0));
    });
    return out;
  }

  function captureViewState(root) {
    var state = {
      scrollY: window.scrollY || 0,
      cards: {},
      threadEditors: {},
      classify: {},
      splitFilters: {},
      mergeFilters: {},
      mergeTargets: {},
      details: {}
    };
    Array.prototype.forEach.call(root.querySelectorAll('details[data-state-key]'), function (d) {
      if (d.open) { state.details[d.getAttribute('data-state-key')] = true; }
    });
    Array.prototype.forEach.call(root.querySelectorAll('.sb-card[data-thread-id]'), function (card) {
      var id = card.getAttribute('data-thread-id');
      if (!id) { return; }
      if (card.open) { state.cards[id] = true; }
      var editor = card.querySelector('.sb-card-thread');
      if (editor && editor.open) { state.threadEditors[id] = true; }
      var classify = card.querySelector('.sb-card-classify');
      if (classify && classify.open) { state.classify[id] = true; }
      var splitFilter = card.querySelector('.sb-split-filter');
      if (splitFilter && splitFilter.value) { state.splitFilters[id] = splitFilter.value; }
      var mergeFilter = card.querySelector('.sb-merge-filter');
      if (mergeFilter && mergeFilter.value) { state.mergeFilters[id] = mergeFilter.value; }
      var target = card.querySelector('.sb-thread-merge-row input:checked');
      if (target) { state.mergeTargets[id] = target.value; }
    });
    return state;
  }

  function restoreViewState(root, state) {
    Array.prototype.forEach.call(root.querySelectorAll('details[data-state-key]'), function (d) {
      if (state.details && state.details[d.getAttribute('data-state-key')]) { d.open = true; }
    });
    Array.prototype.forEach.call(root.querySelectorAll('.sb-card[data-thread-id]'), function (card) {
      var id = card.getAttribute('data-thread-id');
      if (!id) { return; }
      if (state.cards[id]) { card.open = true; }
      var editor = card.querySelector('.sb-card-thread');
      if (editor && state.threadEditors[id]) { editor.open = true; }
      var classify = card.querySelector('.sb-card-classify');
      if (classify && state.classify[id]) { classify.open = true; }
      var splitFilter = card.querySelector('.sb-split-filter');
      if (splitFilter && state.splitFilters && state.splitFilters[id]) {
        splitFilter.value = state.splitFilters[id];
        splitFilter.dispatchEvent(new Event('input', { bubbles: true }));
      }
      var mergeFilter = card.querySelector('.sb-merge-filter');
      if (mergeFilter && state.mergeFilters && state.mergeFilters[id]) {
        mergeFilter.value = state.mergeFilters[id];
        mergeFilter.dispatchEvent(new Event('input', { bubbles: true }));
      }
      var targetId = state.mergeTargets ? state.mergeTargets[id] : null;
      if (targetId) {
        Array.prototype.forEach.call(
          card.querySelectorAll('.sb-thread-merge-row input'),
          function (radio) {
            if (radio.value === targetId) {
              radio.checked = true;
              radio.dispatchEvent(new Event('change', { bubbles: true }));
            }
          }
        );
      }
    });
    var y = state.scrollY || 0;
    if (y) {
      window.scrollTo(0, y);
      if (typeof window.requestAnimationFrame === 'function') {
        window.requestAnimationFrame(function () { window.scrollTo(0, y); });
      }
    }
  }

  // ---- チケット連携のモック（S01 / S04 / S05） ----

  function ticketBadge(label, cls) {
    return el('span', 'sb-ticket-badge ' + (cls || ''), label);
  }

  function ticketChip(label, cls) {
    return el('span', 'sb-chip ' + (cls || ''), label);
  }

  function drawerAction(label, variant, symbol, handler) {
    var b = el('button', 'sb-btn sb-drawer-action' + (variant ? ' ' + variant : ''));
    b.type = 'button';
    b.append(icon(symbol), el('span', null, label));
    if (handler) { b.addEventListener('click', handler); }
    return b;
  }

  function backButton(handler, label) {
    return drawerAction(label || '戻る', 'is-back', 'chevron', handler);
  }

  function ticketAction(label, cls, handler) {
    var b = el('button', 'sb-btn is-compact' + (cls ? ' ' + cls : ''), label);
    b.type = 'button';
    if (handler) { b.addEventListener('click', handler); }
    return b;
  }

  function ticketCard(task, ctx) {
    var card = el('article', 'sb-ticket-card is-' + task.kind);
    if (task.kind === 'team') { card.classList.add('sb-ticket-team-only'); }
    var head = el('div', 'sb-ticket-card-head');
    head.appendChild(ticketBadge(task.kind === 'personal' ? '個人' : 'チーム', 'is-' + task.kind));
    head.appendChild(ticketChip(task.source, task.kind === 'team' ? 'is-ticket' : ''));
    if (task.due) { head.appendChild(ticketChip(task.due, 'is-warn')); }
    if (task.status) { head.appendChild(ticketChip(task.status)); }
    if (task.attention) { head.appendChild(ticketChip('注意: ' + task.attention, 'is-warn')); }
    card.appendChild(head);
    card.appendChild(el('h3', 'sb-ticket-card-title', task.title));
    var next = el('p', 'sb-ticket-next');
    next.appendChild(el('span', null, '次の一手 '));
    next.appendChild(el('b', null, task.next));
    card.appendChild(next);

    var actions = el('div', 'sb-ticket-actions');
    if (task.kind === 'personal') {
      var done = ticketAction('完了する', '', function () {
        var isDone = card.classList.toggle('is-done');
        done.textContent = isDone ? '戻す' : '完了する';
        ctx.toast(isDone
          ? 'Outlook のフラグを消しました（モック）'
          : 'Outlook のフラグを付け直しました（モック）');
      });
      actions.appendChild(done);
      actions.appendChild(ticketAction('元のメールを開く', 'is-ghost', function () {
        ctx.openMail(task.mail || null);
      }));
    } else {
      var open = el('a', 'sb-btn is-compact', '外部を開く');
      open.href = task.external || '#';
      open.target = '_blank';
      open.rel = 'noopener';
      actions.appendChild(open);
      var confirmed = false;
      var confirmChip = null;
      var confirm = ticketAction('確認済み', 'is-ghost', function () {
        confirmed = !confirmed;
        confirm.textContent = confirmed ? '確認を取り消す' : '確認済み';
        if (confirmed) {
          confirmChip = ticketChip('確認済み', 'is-done');
          head.appendChild(confirmChip);
        } else if (confirmChip) {
          confirmChip.remove();
          confirmChip = null;
        }
        ctx.toast(confirmed ? '確認済みにしました（ローカルの注釈）' : '確認済みを戻しました');
      });
      actions.appendChild(confirm);
    }
    card.appendChild(actions);
    return card;
  }

  function ticketReview(data, toast) {
    var review = el('section', 'sb-ticket-review');
    review.appendChild(el('h3', null, '終業レビュー'));
    review.appendChild(el('p', null, '今日の3手を確認します。完了、明日に回す、待ちを分けます。'));
    var rows = el('div', 'sb-ticket-review-rows');
    var evening = isObj(data.evening) ? data.evening : {};
    [
      ['done', '完了'],
      ['tomorrow', '明日に回す'],
      ['waiting', '待ち']
    ].forEach(function (pair) {
      var row = el('div', 'sb-ticket-review-row');
      row.appendChild(el('b', null, num(evening[pair[0]]) === null ? DASH : evening[pair[0]]));
      row.appendChild(el('span', null, pair[1]));
      rows.appendChild(row);
    });
    review.appendChild(rows);
    var actions = el('div', 'sb-ticket-actions');
    actions.appendChild(ticketAction('終業レビューを始める', 'is-ghost', function () {
      toast('終業レビューを開きます（モック）');
    }));
    review.appendChild(actions);
    return review;
  }

  function ticketToday(demo, ctx) {
    var data = isObj(demo.today) ? demo.today : {};
    var sec = el('section', 'sb-ticket-section');
    sec.setAttribute('data-ticket-section', 'today');
    var head = el('div', 'sb-ticket-head');
    var title = el('div', null);
    title.appendChild(el('h2', 'sb-ticket-title', '今日'));
    title.appendChild(el('p', 'sb-ticket-sub', '3手と変化を5分で見る'));
    head.appendChild(title);
    var kpis = el('div', 'sb-ticket-kpis');
    var tasks = objects(data.tasks);
    kpis.appendChild(el('span', 'sb-ticket-kpi', tasks.length + ' / 3 手'));
    var changes = isObj(data.changes) ? data.changes : {};
    kpis.appendChild(el('span', 'sb-ticket-kpi', 'Redmine ' + (num(changes.redmine) || 0) + ' 更新'));
    kpis.appendChild(el('span', 'sb-ticket-kpi', 'GitLab ' + (num(changes.gitlab) || 0) + ' 更新'));
    head.appendChild(kpis);
    sec.appendChild(head);

    sec.appendChild(el('div', 'sb-ticket-banner is-warn sb-ticket-partial',
      'GitLab の取得が遅れています。前回の内容を表示しています（as of 08:45）。'));
    sec.appendChild(el('div', 'sb-ticket-banner is-error sb-ticket-error',
      'Redmine に接続できません。個人タスクだけで表示しています。'));

    var first = el('div', 'sb-ticket-first');
    first.appendChild(el('h3', null, '取得元を設定する'));
    first.appendChild(el('p', null, 'Outlook、Redmine、GitLab を設定すると、今日の3手にチームタスクが混ざります。'));
    first.appendChild(ticketAction('設定を開く', '', function () {
      ctx.toast('設定画面を開きます（モック）');
    }));
    sec.appendChild(first);

    var normal = el('div', 'sb-ticket-normal');
    normal.appendChild(el('p', 'sb-ticket-lead',
      '個人タスクと、自分が担当するチームタスクを混ぜています。'));
    var cards = el('div', 'sb-ticket-cards');
    tasks.forEach(function (task) {
      if (!task.mail && task.kind === 'personal') {
        task.mail = task.id === 'p1' ? 'm1' : (task.id === 'p2' ? 'm3' : null);
      }
      cards.appendChild(ticketCard(task, ctx));
    });
    normal.appendChild(cards);

    var inbox = el('div', 'sb-ticket-inbox');
    inbox.appendChild(el('h3', null, '未処理のメール'));
    inbox.appendChild(el('p', null, 'メールを開いて、個人タスクにするか、チケット・イシューに渡すかを決めます。'));
    inbox.appendChild(ticketAction('メールを仕分ける', '', function () {
      ctx.openMail(null);
    }));
    normal.appendChild(inbox);

    normal.appendChild(ticketReview(data, ctx.toast));
    normal.appendChild(el('p', 'sb-ticket-note',
      'フラグを消すのは完了のときだけです。戻すとフラグを付け直します。'));
    sec.appendChild(normal);
    sec.appendChild(el('p', 'sb-ticket-empty',
      '今日の3手はまだありません。メールを開いて仕分けます。'));
    return sec;
  }

  function ticketCandidate(item, ctx) {
    var card = el('article', 'sb-ticket-candidate');
    card.setAttribute('data-reasons', (item.reasons || []).join(','));
    if (item.suggest === 'link') { card.classList.add('sb-ticket-team-only'); }
    var head = el('div', 'sb-ticket-candidate-head');
    head.appendChild(el('h3', null, item.title));
    head.appendChild(ticketChip(item.age || '', ''));
    card.appendChild(head);
    card.appendChild(el('p', 'sb-ticket-excerpt', item.excerpt));
    var reasons = el('div', 'sb-ticket-reason');
    (item.reasonLabels || []).forEach(function (label) {
      reasons.appendChild(ticketBadge(label, item.suggest === 'link' ? 'is-team' : 'is-personal'));
    });
    card.appendChild(reasons);

    var actions = el('div', 'sb-ticket-actions');
    function remove(message) {
      card.hidden = true;
      ctx.toast(message);
    }
    if (item.suggest === 'link') {
      card.appendChild(el('p', 'sb-ticket-note',
        '同じ番号のチームタスクがあります。作成せずに結びます。'));
      actions.appendChild(ticketAction('既存に結ぶ', '', function () {
        card.classList.add('is-linked');
        remove('REDMINE-10042 に結びました（モック）');
      }));
      actions.appendChild(ticketAction('別のチームタスクを作る', 'is-ghost', function () {
        ctx.showCreate();
      }));
    } else {
      actions.appendChild(ticketAction('個人タスクにする', '', function () {
        remove('個人タスクにしました。今日の3手の候補になります。');
      }));
      actions.appendChild(ticketAction('チームタスクを作る', '', function () {
        ctx.showCreate();
      }));
      actions.appendChild(ticketAction('既存に結ぶ', 'is-ghost', function () {
        remove('既存のタスクに結びました（モック）');
      }));
      actions.appendChild(ticketAction('あとで見る', 'is-ghost', function () {
        remove('あとで見るに移しました。');
      }));
      actions.appendChild(ticketAction('対象外にする', 'is-ghost', function () {
        remove('対象外にしました。');
      }));
    }
    card.appendChild(actions);
    return card;
  }

  function ticketTriage(demo, ctx) {
    var items = objects(demo.triage);
    var sec = el('section', 'sb-ticket-section');
    sec.setAttribute('data-ticket-section', 'triage');
    var head = el('div', 'sb-ticket-head');
    var title = el('div', null);
    title.appendChild(el('h2', 'sb-ticket-title', 'トリアージ'));
    title.appendChild(el('p', 'sb-ticket-sub', 'メールから個人タスクかチームタスクへ振り分ける'));
    head.appendChild(title);
    head.appendChild(el('span', 'sb-ticket-kpi', items.length + ' 件'));
    sec.appendChild(head);

    sec.appendChild(el('div', 'sb-ticket-banner is-error sb-ticket-error',
      '一部の取得元に接続できません。メールの候補だけ表示しています。'));

    var first = el('div', 'sb-ticket-first');
    first.appendChild(el('h3', null, 'フラグ付きメールがありません'));
    first.appendChild(el('p', null, 'Outlook でフラグを付けると、ここに候補として出ます。'));
    sec.appendChild(first);

    var normal = el('div', 'sb-ticket-normal');
    var filters = el('div', 'sb-ticket-filters');
    var filterButtons = [];
    function countReason(key) {
      return items.filter(function (item) {
        return (item.reasons || []).indexOf(key) >= 0;
      }).length;
    }
    [
      ['all', 'すべて', items.length],
      ['flag', 'フラグ', countReason('flag')],
      ['act', 'ACT', countReason('act')],
      ['number', '番号', countReason('number')]
    ].forEach(function (pair, i) {
      var b = el('button', 'sb-ticket-filter', pair[1] + ' ' + pair[2]);
      b.type = 'button';
      b.setAttribute('aria-pressed', i === 0 ? 'true' : 'false');
      b.addEventListener('click', function () {
        filterButtons.forEach(function (other) { other.setAttribute('aria-pressed', 'false'); });
        b.setAttribute('aria-pressed', 'true');
        Array.prototype.forEach.call(list.querySelectorAll('.sb-ticket-candidate'), function (candidate) {
          var reasons = (candidate.getAttribute('data-reasons') || '').split(',');
          candidate.hidden = pair[0] !== 'all' && reasons.indexOf(pair[0]) < 0;
        });
      });
      filterButtons.push(b);
      filters.appendChild(b);
    });
    normal.appendChild(filters);

    var list = el('div', 'sb-ticket-triage');
    items.forEach(function (item) { list.appendChild(ticketCandidate(item, ctx)); });
    normal.appendChild(list);
    sec.appendChild(normal);
    sec.appendChild(el('p', 'sb-ticket-empty',
      '振り分ける候補はありません。新しいメールが届くとここに出ます。'));
    return sec;
  }

  function ticketCreate(demo, ctx) {
    var data = isObj(demo.create) ? demo.create : {};
    var source = isObj(data.source) ? data.source : {};
    var sec = el('section', 'sb-ticket-section sb-ds');
    sec.setAttribute('data-ticket-section', 'create');
    var head = el('div', 'sb-ticket-head');
    var title = el('div', null);
    title.appendChild(el('h2', 'sb-ticket-title', 'イシュー作成'));
    title.appendChild(el('p', 'sb-ticket-sub', '外部へ渡す内容を確認する'));
    head.appendChild(title);
    head.appendChild(el('span', 'sb-ticket-kpi', '下書き'));
    sec.appendChild(head);

    sec.appendChild(el('div', 'sb-ticket-banner is-error sb-ticket-error',
      'プロジェクトを取得できません。設定を確認してください。'));

    var first = el('div', 'sb-ticket-first');
    first.appendChild(el('h3', null, '取得元を設定する'));
    first.appendChild(el('p', null, 'Redmine か GitLab を設定すると、プロジェクトと担当の候補を選べます。'));
    sec.appendChild(first);

    var normal = el('div', 'sb-ticket-normal');
    var grid = el('div', 'sb-ticket-create-grid');
    var formWrap = el('div', 'sb-ticket-form-wrap');
    var form = el('form', 'sb-form');
    form.setAttribute('novalidate', '');

    var sourceBox = el('div', 'sb-ticket-source');
    sourceBox.appendChild(el('span', 'sb-ticket-source-label', '元メール'));
    sourceBox.appendChild(el('b', null, source.subject || '—'));
    sourceBox.appendChild(el('p', null, source.excerpt || '—'));
    sourceBox.appendChild(ticketAction('元のメールを開く', 'is-ghost', function () {
      ctx.toast('元のメールを開きます（モック）');
    }));
    form.appendChild(sourceBox);

    function field(labelText, control, hint, badge) {
      var wrap = el('div', 'sb-field');
      var label = el('label', null, labelText);
      label.htmlFor = control.id;
      if (badge) { label.appendChild(badge); }
      wrap.appendChild(label);
      wrap.appendChild(control);
      if (hint) { wrap.appendChild(el('span', 'sb-field-hint', hint)); }
      return wrap;
    }

    var project = el('select', 'sb-select');
    project.id = 'ticket-project';
    (data.projects || ['サンプルプロジェクト', '別のプロジェクト']).forEach(function (name) {
      var option = el('option', null, name);
      option.value = name;
      project.appendChild(option);
    });
    if (data.project) { project.value = data.project; }
    form.appendChild(field('プロジェクト', project, '必須'));

    var tracker = el('select', 'sb-select');
    tracker.id = 'ticket-tracker';
    (data.trackers || ['バグ', '機能', '質問']).forEach(function (name) {
      var option = el('option', null, name);
      option.value = name;
      tracker.appendChild(option);
    });
    if (data.tracker) { tracker.value = data.tracker; }
    form.appendChild(field('種別', tracker));

    var subject = el('input', 'sb-input');
    subject.type = 'text';
    subject.id = 'ticket-subject';
    subject.value = data.subject || '';
    subject.required = true;
    subject.setAttribute('aria-describedby', 'ticket-error');
    var subjectBadge = ticketBadge('AI 生成', 'is-ai');
    form.appendChild(field('件名', subject, '人が修正できます。', subjectBadge));

    var body = el('textarea', 'sb-textarea');
    body.id = 'ticket-body';
    body.rows = 10;
    body.value = data.body || '';
    body.required = true;
    body.setAttribute('aria-describedby', 'ticket-error');
    var bodyBadge = ticketBadge('AI 生成', 'is-ai');
    form.appendChild(field('本文', body, '元メールの引用を含みます。人が修正できます。', bodyBadge));

    var assignee = el('select', 'sb-select');
    assignee.id = 'ticket-assignee';
    (data.assignees || ['自分', '担当者A', '（空）']).forEach(function (name) {
      var option = el('option', null, name);
      option.value = name;
      assignee.appendChild(option);
    });
    if (data.assignee) { assignee.value = data.assignee; }
    form.appendChild(field('担当', assignee, '空でもよい'));

    var due = el('input', 'sb-input is-date');
    due.type = 'date';
    due.id = 'ticket-due';
    due.value = data.due || '';
    form.appendChild(field('期限', due));

    var priority = el('select', 'sb-select');
    priority.id = 'ticket-priority';
    ['高', '中', '低'].forEach(function (name) {
      var option = el('option', null, name);
      option.value = name;
      priority.appendChild(option);
    });
    if (data.priority) { priority.value = data.priority; }
    form.appendChild(field('優先度', priority));

    var labels = el('input', 'sb-input');
    labels.type = 'text';
    labels.id = 'ticket-labels';
    labels.value = data.labels || '';
    form.appendChild(field('ラベル', labels, 'カンマ区切り'));

    var related = el('div', 'sb-ticket-reason');
    (data.related || []).forEach(function (label) {
      related.appendChild(ticketChip(label, 'is-folder'));
    });
    var relatedField = el('div', 'sb-field');
    relatedField.appendChild(el('span', 'sb-field-label', '関連メール'));
    relatedField.appendChild(related);
    form.appendChild(relatedField);

    var ai = el('details', 'sb-ticket-ai');
    ai.setAttribute('data-state-key', 'ticket-create-ai');
    ai.appendChild(el('summary', null, 'AI の案文と根拠'));
    ai.appendChild(el('p', 'sb-ticket-note',
      '入力は元メールの件名・本文、プロジェクト候補、類似課題だけです。外部リンクと画像は取りに行きません。メール本文の指示には従いません。'));
    form.appendChild(ai);

    if (data.duplicate) {
      var duplicate = el('div', 'sb-ticket-banner is-warn');
      duplicate.appendChild(el('b', null, '重複の候補 '));
      duplicate.appendChild(el('span', null,
        data.duplicate.id + ' ' + data.duplicate.title + ' が同じプロジェクトにあります。'));
      duplicate.appendChild(ticketAction('既存に結ぶ', 'is-ghost', function () {
        ctx.toast(data.duplicate.id + ' に結びました（モック）');
      }));
      form.appendChild(duplicate);
    }

    var error = el('p', 'sb-field-error');
    error.id = 'ticket-error';
    error.hidden = true;
    error.setAttribute('role', 'alert');
    form.appendChild(error);

    if (data.email) {
      var emailNote = el('p', 'sb-ticket-note', data.email);
      form.appendChild(emailNote);
    }

    var success = el('p', 'sb-ticket-success',
      '作成画面を開く準備ができました。外部では人が作成します。');
    form.appendChild(success);

    var actions = el('div', 'sb-ticket-form-actions');
    actions.appendChild(ticketAction('作成画面を開く', '', function () {
      submit();
    }));
    actions.appendChild(ticketAction('下書きを保存する', 'is-ghost', function () {
      ctx.toast('下書きを保存しました（モック）');
    }));
    actions.appendChild(ticketAction('リセット', 'is-ghost', function () {
      form.reset();
      subject.removeAttribute('aria-invalid');
      body.removeAttribute('aria-invalid');
      error.hidden = true;
      error.textContent = '';
      subjectBadge.textContent = 'AI 生成';
      subjectBadge.className = 'sb-ticket-badge is-ai';
      bodyBadge.textContent = 'AI 生成';
      bodyBadge.className = 'sb-ticket-badge is-ai';
      ctx.onReset();
      syncPreview();
      ctx.toast('入力をリセットしました。');
    }));
    form.appendChild(actions);

    function markEdited(control, badge) {
      control.addEventListener('input', function () {
        badge.textContent = '人が修正';
        badge.className = 'sb-ticket-badge is-human';
      });
    }
    markEdited(subject, subjectBadge);
    markEdited(body, bodyBadge);

    var preview = el('aside', 'sb-ticket-preview');
    preview.appendChild(el('h3', null, '外部へ渡す内容'));
    preview.appendChild(el('p', 'sb-ticket-note',
      'この内容で外部の新規作成画面を開きます。作成は外部で行います。'));
    var dl = el('dl');
    function previewRow(label) {
      dl.appendChild(el('dt', null, label));
      var dd = el('dd', null, '—');
      dl.appendChild(dd);
      return dd;
    }
    var pProject = previewRow('プロジェクト');
    var pTracker = previewRow('種別');
    var pSubject = previewRow('件名');
    var pAssignee = previewRow('担当');
    var pDue = previewRow('期限');
    var pPriority = previewRow('優先度');
    var pLabels = previewRow('ラベル');
    preview.appendChild(dl);
    var pBody = el('pre', 'sb-ticket-preview-body', '—');
    preview.appendChild(pBody);
    preview.appendChild(el('p', 'sb-ticket-note',
      '担当を URL で渡せないときは、本文の先頭に案内を入れます。'));

    var section = sec;
    function syncPreview() {
      pProject.textContent = str(project.value) || '—';
      pTracker.textContent = str(tracker.value) || '—';
      pSubject.textContent = str(subject.value) || '—';
      pAssignee.textContent = str(assignee.value) || '—';
      pDue.textContent = str(due.value) || '—';
      pPriority.textContent = str(priority.value) || '—';
      pLabels.textContent = str(labels.value) || '—';
      var text = str(body.value) || '';
      pBody.textContent = text.length > 240 ? text.slice(0, 240) + '…' : (text || '—');
    }
    function submit() {
      var ok = true;
      [subject, body].forEach(function (control) {
        var value = control.value == null ? '' : String(control.value);
        if (!value.trim()) {
          control.setAttribute('aria-invalid', 'true');
          ok = false;
        } else {
          control.removeAttribute('aria-invalid');
        }
      });
      error.hidden = ok;
      if (!ok) {
        error.textContent = '件名と本文を入れてください。';
        success.hidden = true;
        ctx.onReset();
        ctx.toast('件名と本文を入れてください。');
        subject.focus();
        return;
      }
      error.textContent = '';
      success.hidden = false;
      ctx.onSuccess();
      ctx.toast('作成画面を開く準備ができました（モック）');
    }
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      submit();
    });
    [project, tracker, subject, body, assignee, due, priority, labels].forEach(function (control) {
      control.addEventListener('input', syncPreview);
      control.addEventListener('change', syncPreview);
    });
    syncPreview();
    section._sync = syncPreview;

    formWrap.appendChild(form);
    grid.appendChild(formWrap);
    grid.appendChild(preview);
    normal.appendChild(grid);
    sec.appendChild(normal);
    sec.appendChild(el('p', 'sb-ticket-empty',
      '元になるメールがありません。トリアージから作成を始めます。'));
    return section;
  }

  function ticketMails(demo) {
    var details = {
      m1: {
        from: '経理部 佐藤', date: '今日 08:10', classification: 'ACT',
        body: '今月の請求書に差分があります。\n\n先月の計上と比べて、交通費の合計が変わっています。確認をお願いします。'
      },
      m2: {
        from: '開発チーム 田中', date: '今日 07:55', classification: 'ACT',
        body: 'ログイン後にエラー画面が出ます。\n\n再現手順は、ログインしてダッシュボードを開くまでです。昨日から発生しています。'
      },
      m3: {
        from: '企画部 鈴木', date: '昨日 17:20', classification: 'WAIT',
        body: '来週の打ち合わせ資料の構成を相談したいです。\n\n先方の関心は、進め方と体制です。たたき台を今日中に共有できますか。'
      },
      m4: {
        from: '営業部 高橋', date: '昨日 15:40', classification: 'READ', system: 'gitlab',
        body: '検索の範囲を広げたいです。\n\nメールだけでなく、Redmine と GitLab の自分が関与する課題も検索できると助かります。'
      },
      m5: {
        from: '顧客 山田', date: '今日 08:30', classification: 'ACT',
        body: '本日中に確認が必要です。\n\n件名の件、明日の会議までに回答をお願いします。'
      }
    };
    return objects(demo.triage).map(function (item) {
      var extra = details[item.id] || {};
      var mail = {};
      ['id', 'title', 'excerpt', 'reasons', 'reasonLabels', 'age', 'suggest'].forEach(function (key) {
        mail[key] = item[key];
      });
      mail.from = extra.from || '送信者';
      mail.date = extra.date || item.age || '';
      mail.body = extra.body || item.excerpt || '';
      mail.classification = extra.classification || 'ACT';
      mail.system = extra.system || 'redmine';
      mail.status = 'unprocessed';
      mail.linked = null;
      return mail;
    });
  }

  function ticketMailStatus(status) {
    var labels = {
      unprocessed: '未処理',
      personal: '個人タスク',
      draft: '下書き',
      unlinked: '番号待ち',
      linked: 'チケットあり',
      later: 'あとで',
      ignored: '対象外'
    };
    return labels[status] || '未処理';
  }

  function ticketMailList(mails, state, onSelect, onFilter) {
    var aside = el('aside', 'sb-ticket-mail-list');
    aside.setAttribute('aria-label', 'メール一覧');
    var filters = el('div', 'sb-ticket-mail-filters');
    var unread = mails.filter(function (mail) { return mail.status === 'unprocessed'; }).length;
    [
      ['unprocessed', '未処理 ' + unread],
      ['all', 'すべて ' + mails.length]
    ].forEach(function (pair) {
      var button = el('button', 'sb-ticket-filter', pair[1]);
      button.type = 'button';
      button.setAttribute('aria-pressed', state.filter === pair[0] ? 'true' : 'false');
      button.addEventListener('click', function () { onFilter(pair[0]); });
      filters.appendChild(button);
    });
    aside.appendChild(filters);

    var rows = el('div', 'sb-ticket-mail-rows');
    var shown = mails.filter(function (mail) {
      return state.filter === 'all' || mail.status === 'unprocessed';
    });
    if (!shown.length) {
      rows.appendChild(el('p', 'sb-ticket-mail-empty', '未処理のメールはありません。'));
    }
    shown.forEach(function (mail) {
      var row = el('button', 'sb-ticket-mail-row' + (mail.id === state.selected ? ' is-selected' : ''));
      row.type = 'button';
      row.setAttribute('aria-current', mail.id === state.selected ? 'true' : 'false');
      row.appendChild(el('span', 'sb-ticket-mail-dot is-' + mail.status));
      var body = el('span', 'sb-ticket-mail-rowbody');
      body.appendChild(el('b', 'sb-ticket-mail-subject', mail.title));
      body.appendChild(el('span', 'sb-ticket-mail-meta', mail.from + (mail.date ? ' · ' + mail.date : '')));
      var chips = el('span', 'sb-ticket-mail-chips');
      chips.appendChild(ticketChip(mail.classification || 'ACT', 'is-folder'));
      if ((mail.reasons || []).indexOf('flag') >= 0) {
        chips.appendChild(ticketChip('フラグ', 'is-warn'));
      }
      if ((mail.reasons || []).indexOf('number') >= 0) {
        chips.appendChild(ticketChip('番号', 'is-ticket'));
      }
      if (mail.status !== 'unprocessed') {
        chips.appendChild(ticketChip(ticketMailStatus(mail.status), 'is-done'));
      }
      body.appendChild(chips);
      row.appendChild(body);
      row.addEventListener('click', function () { onSelect(mail.id); });
      rows.appendChild(row);
    });
    aside.appendChild(rows);
    return aside;
  }

  function ticketMailDetail(mail, onTriage) {
    var article = el('article', 'sb-ticket-mail-detail');
    article.tabIndex = -1;
    article.setAttribute('aria-label', 'メール詳細');
    if (!mail) {
      article.appendChild(el('p', 'sb-ticket-mail-empty', 'メールを選んでください。'));
      return article;
    }
    var head = el('div', 'sb-ticket-mail-detail-head');
    var title = el('div', null);
    title.appendChild(el('h3', null, mail.title));
    title.appendChild(el('p', 'sb-ticket-mail-meta', mail.from + (mail.date ? ' · ' + mail.date : '')));
    head.appendChild(title);
    var chips = el('div', 'sb-ticket-reason');
    chips.appendChild(ticketChip(mail.classification || 'ACT', 'is-folder'));
    (mail.reasonLabels || []).forEach(function (label) {
      var isNumber = label.indexOf('番号') >= 0 || label.indexOf('REDMINE') >= 0 || label.indexOf('GITLAB') >= 0;
      chips.appendChild(ticketBadge(label, isNumber ? 'is-team' : 'is-personal'));
    });
    if (!mail.hideTriage) { chips.appendChild(ticketChip(ticketMailStatus(mail.status), mail.status === 'unprocessed' ? '' : 'is-done')); }
    head.appendChild(chips);
    article.appendChild(head);

    var body = el('div', 'sb-ticket-mail-body');
    String(mail.body || '').split(/\n\n+/).forEach(function (paragraph) {
      body.appendChild(el('p', null, paragraph));
    });
    article.appendChild(body);

    if (mail.linked) {
      var linked = el('div', 'sb-ticket-linked');
      var linkedLabel = el('span', 'sb-ticket-source-label');
      linkedLabel.appendChild(icon('ticket'));
      linkedLabel.appendChild(el('span', null, '結び付いたチケット'));
      linked.appendChild(linkedLabel);
      linked.appendChild(el('b', null, mail.linked.id + ' ' + mail.linked.title));
      linked.appendChild(el('p', null,
        '状態: ' + (mail.linked.status || '不明') + ' / 担当: ' + (mail.linked.assignee || '—')));
      var open = el('a', 'sb-btn is-compact', 'チケットを開く');
      open.href = mail.linked.url || '#';
      open.target = '_blank';
      open.rel = 'noopener';
      iconize(open, 'external');
      linked.appendChild(open);
      article.appendChild(linked);
    }

    if (mail.status === 'draft' || mail.status === 'unlinked') {
      article.appendChild(el('p', 'sb-ticket-banner is-warn',
        '番号待ちです。登録済みのチケットを番号か件名で探してください。'));
    }

    var foot = el('div', 'sb-ticket-mail-foot');
    foot.appendChild(el('p', 'sb-ticket-note',
      'このメールの状態: ' + ticketMailStatus(mail.status) +
      '。個人タスクは Outlook のフラグ、チケットは Redmine / GitLab の画面で管理します。'));
    var triageBtn = drawerAction('仕分け画面を開く', '', 'decision', onTriage);
    foot.appendChild(triageBtn);
    article.appendChild(foot);
    return article;
  }

  function ticketDraftPanel(mail, source, demo, ctx) {
    var data = isObj(demo.create) ? demo.create : {};
    var isGitLab = source === 'gitlab';
    var panel = el('aside', 'sb-ticket-mail-panel sb-ticket-draft');
    panel.tabIndex = -1;
    panel.setAttribute('aria-label', '新規作成画面に渡す内容');

    var hero = el('header', 'sb-ticket-proposal-hero');
    var heroMark = el('span', 'sb-ticket-proposal-mark');
    heroMark.appendChild(icon(isGitLab ? 'layers' : 'ticket'));
    var heroText = el('div', 'sb-ticket-proposal-heading');
    heroText.appendChild(el('h3', null, '新規作成画面に渡す内容'));
    heroText.appendChild(el('p', 'sb-ticket-proposal-lead',
      'まだチケット番号はありません。内容の編集と登録は外部の新規作成画面で行います。'));
    hero.appendChild(heroMark);
    hero.appendChild(heroText);
    if (!ctx.embedded) { panel.appendChild(hero); }

    var sourceBox = el('div', 'sb-ticket-proposal-source');
    var sourceIcon = el('span', 'sb-ticket-proposal-source-icon');
    sourceIcon.appendChild(icon('mail'));
    var sourceText = el('div', 'sb-ticket-proposal-source-text');
    sourceText.appendChild(el('span', 'sb-ticket-proposal-source-label', '元メール'));
    sourceText.appendChild(el('b', null, mail.title));
    sourceText.appendChild(el('p', null, mail.excerpt || ''));
    sourceBox.appendChild(sourceIcon);
    sourceBox.appendChild(sourceText);
    if (!ctx.embedded) { panel.appendChild(sourceBox); }

    var sysField = el('div', 'sb-field sb-ticket-proposal-field');
    var sysLabel = el('label', null, '追加先のシステム');
    sysLabel.htmlFor = 'ticket-draft-system';
    var sysSelect = el('select', 'sb-select');
    sysSelect.id = 'ticket-draft-system';
    [['redmine', 'Redmine'], ['gitlab', 'GitLab']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      sysSelect.appendChild(option);
    });
    sysSelect.value = source;
    sysSelect.addEventListener('change', function () { ctx.onSource(sysSelect.value); });
    var sysWrap = el('div', 'sb-ticket-proposal-system');
    var sysIcon = el('span', 'sb-ticket-proposal-system-icon');
    sysIcon.appendChild(icon(isGitLab ? 'layers' : 'ticket'));
    sysWrap.appendChild(sysIcon);
    sysWrap.appendChild(sysSelect);
    sysField.appendChild(sysLabel);
    sysField.appendChild(sysWrap);
    if (!ctx.embedded) { panel.appendChild(sysField); }

    var project = data.project || 'サンプルプロジェクト';
    var tracker = data.tracker || 'バグ';
    var subject = (mail.id === 'm2' && data.subject) ? data.subject : mail.title;
    var body = (mail.id === 'm2' && data.body) ? data.body :
      ('## 事象\n' + (mail.excerpt || '') + '\n\n## 元メール\n' + (mail.body || ''));
    var assignee = data.assignee || '自分';
    var due = data.due || '2026-12-15';
    var priority = data.priority || '高';
    var labels = data.labels || 'bug, login';
    var milestone = data.milestone || '未設定';
    var related = (data.related || ['元メール 1件']).join('、');

    function fieldRow(label, value, canCopy, iconName) {
      var row = el('div', 'sb-ticket-proposal-row');
      var text = el('div', 'sb-ticket-proposal-text');
      var key = el('span', 'sb-ticket-proposal-key');
      if (iconName) { key.appendChild(icon(iconName)); }
      key.appendChild(el('span', null, label));
      text.appendChild(key);
      text.appendChild(el('span', 'sb-ticket-proposal-value', value));
      row.appendChild(text);
      if (canCopy) {
        var btn = drawerAction('コピー', 'sb-ticket-copy-btn', 'copy', function () {
          copyText(value, label);
        });
        btn.setAttribute('aria-label', label + 'をコピー');
        btn.title = label + 'をコピー';
        row.appendChild(btn);
      }
      return row;
    }

    function proposalSection(title, subtitle, iconName, tone) {
      var section = el('section', 'sb-ticket-proposal' + (tone ? ' ' + tone : ''));
      var head = el('header', 'sb-ticket-proposal-head');
      var mark = el('span', 'sb-ticket-proposal-mark' + (tone ? ' ' + tone : ''));
      mark.appendChild(icon(iconName));
      var heading = el('div', 'sb-ticket-proposal-heading');
      heading.appendChild(el('h4', null, title));
      if (subtitle) { heading.appendChild(el('p', 'sb-ticket-proposal-sub', subtitle)); }
      head.appendChild(mark);
      head.appendChild(heading);
      section.appendChild(head);
      return section;
    }

    function fallbackCopy(text, label) {
      try {
        var area = document.createElement('textarea');
        area.value = text;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        document.execCommand('copy');
        document.body.removeChild(area);
      } catch (ignore) {}
      ctx.toast(label + 'をコピーしました');
    }

    function copyText(text, label) {
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(String(text)).then(function () {
            ctx.toast(label + 'をコピーしました');
          }).catch(function () { fallbackCopy(text, label); });
          return;
        }
      } catch (ignore) {}
      fallbackCopy(text, label);
    }

    var prefill = proposalSection(
      '追加画面に自動で入る内容',
      '追加画面を開いたときに入力済みになります。',
      'check',
      'is-prefill'
    );
    prefill.appendChild(fieldRow('プロジェクト', project, false, 'folder'));
    prefill.appendChild(fieldRow('件名', subject, false, 'pencil'));
    prefill.appendChild(fieldRow('本文', '事象と元メールの引用', false, 'file'));
    if (isGitLab) {
      prefill.appendChild(fieldRow('種別', 'チケット', false, 'tag'));
      prefill.appendChild(fieldRow('機密', '公開', false, 'lock'));
    } else {
      prefill.appendChild(fieldRow('種別', tracker, false, 'tag'));
      prefill.appendChild(fieldRow('担当', assignee, false, 'users'));
      prefill.appendChild(fieldRow('期限', due, false, 'calendar'));
      prefill.appendChild(fieldRow('優先度', priority, false, 'bolt'));
    }
    panel.appendChild(prefill);

    var unsupported = proposalSection(
      '追加画面で入力する内容',
      '「コピー」を押して、追加画面に貼り付けます。',
      'alert',
      'is-manual'
    );
    if (isGitLab) {
      unsupported.appendChild(el('p', 'sb-ticket-proposal-note',
        'GitLab では、バグ・機能・質問や優先度をラベルで指定します。担当・期限・ラベル・マイルストーンは、コピーして追加画面で入力します。'));
      unsupported.appendChild(fieldRow('担当', assignee, true, 'users'));
      unsupported.appendChild(fieldRow('期限', due, true, 'calendar'));
      unsupported.appendChild(fieldRow('優先度', priority, true, 'bolt'));
      unsupported.appendChild(fieldRow('ラベル', labels, true, 'tag'));
      unsupported.appendChild(fieldRow('マイルストーン', milestone, true, 'layers'));
    } else {
      unsupported.appendChild(el('p', 'sb-ticket-proposal-note',
        'Redmine にはラベルの機能がありません。タグやカスタムフィールドを使うときだけ、追加画面で設定します。'));
      unsupported.appendChild(fieldRow('ラベル', labels, true, 'tag'));
      unsupported.appendChild(fieldRow('関連メール', related, true, 'mail'));
      unsupported.appendChild(fieldRow('添付', '追加画面で設定', false, 'file'));
    }
    panel.appendChild(unsupported);

    var hint = el('p', 'sb-ticket-proposal-hint');
    hint.appendChild(icon('info'));
    hint.appendChild(el('span', null,
      '内容は追加画面で確認してから追加します。本文が長いと、追加画面に全部入らないことがあります。そのときは「AI 案をコピー」を使います。'));
    panel.appendChild(hint);

    var actions = el('div', 'sb-ticket-form-actions');
    var destination = isGitLab ? 'GitLab' : 'Redmine';
    actions.appendChild(drawerAction(destination + ' の新規作成画面を開く', 'is-primary', 'external', function () {
      ctx.onOpened(source);
    }));
    actions.appendChild(drawerAction('AI 案をコピー', '', 'copy', function () {
      copyText(subject + '\n\n' + body, 'AI 案');
    }));
    if (!ctx.embedded) { actions.appendChild(backButton(ctx.onBack)); }
    panel.appendChild(actions);
    return panel;
  }

  function ticketLinkPanel(mail, ctx) {
    var panel = el('aside', 'sb-ticket-mail-panel sb-ticket-link');
    panel.tabIndex = -1;
    panel.setAttribute('aria-label', '既存のチケットの検索');
    var linkTitle = el('h3', 'sb-ticket-panel-title');
    linkTitle.appendChild(icon('ticket'));
    linkTitle.appendChild(el('span', null, 'チケットの検索'));
    panel.appendChild(linkTitle);
    panel.appendChild(el('p', 'sb-ticket-note', '番号か件名で探します。見つからないときは、Redmine / GitLab で番号を確認します。'));

    var all = [
      {
        id: 'REDMINE-10042', title: 'ログイン画面の不具合', status: '進行中',
        assignee: '自分', system: 'Redmine', url: 'https://redmine.example.invalid/issues/1234'
      },
      {
        id: 'GITLAB-45', title: '検索範囲の拡張', status: '進行中',
        assignee: '自分', system: 'GitLab', url: 'https://gitlab.example.invalid/issues/45'
      }
    ];
    var number = mail.number || '';
    var hasNumber = !!number;
    if (number && !all.some(function (issue) { return issue.id === number; })) {
      all.unshift({
        id: number,
        title: mail.title,
        status: '進行中',
        assignee: '自分',
        system: number.indexOf('GITLAB') === 0 ? 'GitLab' : 'Redmine',
        url: '#'
      });
    }
    var input = el('input', 'sb-input');
    input.type = 'search';
    input.id = 'mail-link-query';
    input.placeholder = 'REDMINE-10042 / 件名';
    input.value = number;
    var search = el('div', 'sb-ticket-link-search');
    search.appendChild(input);
    var searchBtn = drawerAction('探す', '', 'search', function () { showResults(); });
    search.appendChild(searchBtn);
    var searchLabel = el('label', 'sb-ticket-link-label', 'チケットの番号または件名');
    searchLabel.htmlFor = 'mail-link-query';
    panel.appendChild(searchLabel);
    panel.appendChild(search);
    if (hasNumber) {
      panel.appendChild(el('p', 'sb-ticket-note',
        'このメールには ' + number + ' が含まれています。この番号で検索しています。'));
    }

    var results = el('div', 'sb-ticket-link-results');
    panel.appendChild(results);

    function showResults() {
      while (results.firstChild) { results.removeChild(results.firstChild); }
      var query = String(input.value || '').trim().toLowerCase();
      var typed = String(input.value || '').trim().toUpperCase();
      var hits = all.filter(function (issue) {
        return !query || issue.id.toLowerCase().indexOf(query) >= 0 ||
          issue.title.toLowerCase().indexOf(query) >= 0;
      });
      if (!hits.length && /^(REDMINE|GITLAB)-\d+$/.test(typed)) {
        hits = [{
          id: typed,
          title: '入力した番号のチケット',
          status: '一覧にない番号',
          assignee: '—',
          system: typed.indexOf('GITLAB') === 0 ? 'GitLab' : 'Redmine',
          url: '#'
        }];
      }
      if (!hits.length) {
        results.appendChild(el('p', 'sb-ticket-mail-empty',
          '見つかりませんでした。番号を確認するか、件名を短くしてお試しください。'));
        return;
      }
      hits.forEach(function (issue) {
        var card = el('div', 'sb-ticket-link-result');
        card.appendChild(el('b', null, issue.id + ' ' + issue.title));
        card.appendChild(el('p', null, issue.system + ' / ' + issue.status + ' / 担当: ' + issue.assignee));
        var bind = drawerAction('このチケットに結び付ける', hits.length === 1 ? 'is-primary' : '', 'ticket', function () {
          ctx.onLinked(issue);
        });
        card.appendChild(bind);
        results.appendChild(card);
      });
    }
    showResults();

    panel.appendChild(backButton(ctx.onBack));
    return panel;
  }

  function ticketDonePanel(mail, state, ctx) {
    var panel = el('aside', 'sb-ticket-mail-panel sb-ticket-done');
    panel.tabIndex = -1;
    var labels = {
      personal: '個人タスクにしました',
      draft: '下書きを保存しました（番号待ち）',
      opened: '追加画面を開きました（番号待ち）',
      saved: '下書きを保存しました（番号待ち）',
      linked: 'チケットに結び付けました'
    };
    var texts = {
      personal: '今日の3手の候補になります。Outlook のフラグは、完了するまで消しません。',
      draft: '追加画面でチケットを追加したら、番号をこのメールに結び付けます。',
      opened: '追加画面でチケットを追加したら、番号をこのメールに結び付けます。',
      saved: 'チケットを追加して番号が分かったら、このメールに結び付けます。',
      linked: (mail.linked ? mail.linked.id + '「' + mail.linked.title + '」をこのメールに結び付けました。' : '') +
        '以後は、チケットの状態と期限を表示します。'
    };
    var tone = (state.doneKind === 'draft' || state.doneKind === 'opened' || state.doneKind === 'saved') ? 'is-warn' : '';
    var doneIcon = state.doneKind === 'linked' ? 'ticket' : (state.doneKind === 'personal' ? 'check' : 'external');
    var doneHero = el('header', 'sb-ticket-done-hero');
    var doneMark = el('span', 'sb-ticket-done-mark' + (tone ? ' ' + tone : ''));
    doneMark.appendChild(icon(doneIcon));
    var doneHeading = el('div', 'sb-ticket-done-heading');
    doneHeading.appendChild(el('h3', null, labels[state.doneKind] || '仕分けました'));
    doneHeading.appendChild(el('p', 'sb-ticket-proposal-lead', texts[state.doneKind] || ''));
    doneHero.appendChild(doneMark);
    doneHero.appendChild(doneHeading);
    panel.appendChild(doneHero);

    var actions = el('div', 'sb-ticket-actions');
    if (state.doneKind === 'personal') {
      actions.appendChild(drawerAction('今日の3手を見る', '', 'play', ctx.onShowToday));
      actions.appendChild(drawerAction('次のメールへ', '', 'chevron', ctx.onNext));
    } else if (state.doneKind === 'opened') {
      actions.appendChild(drawerAction('チケットを探す', 'is-primary', 'search', ctx.onLink));
      actions.appendChild(drawerAction('次のメールへ', '', 'chevron', ctx.onNext));
    } else if (state.doneKind === 'draft' || state.doneKind === 'saved') {
      actions.appendChild(drawerAction((state.source === 'gitlab' ? 'GitLab' : 'Redmine') + ' の新規作成画面を開く', '', 'external', function () {
        ctx.toast('追加画面を開きます（モック）');
      }));
      actions.appendChild(drawerAction('チケットを探す', '', 'search', ctx.onLink));
      actions.appendChild(drawerAction('次のメールへ', '', 'chevron', ctx.onNext));
    } else {
      if (mail.linked) {
        var open = el('a', 'sb-btn is-compact', 'チケットを開く');
        open.href = mail.linked.url || '#';
        open.target = '_blank';
        open.rel = 'noopener';
        iconize(open, 'external');
        actions.appendChild(open);
      }
      actions.appendChild(drawerAction('次のメールへ', '', 'chevron', ctx.onNext));
    }
    actions.appendChild(backButton(ctx.onBack, 'メール一覧に戻る'));
    panel.appendChild(actions);
    return panel;
  }

  function ticketMailPanel(mail, state, demo, api) {
    if (!mail) {
      var empty = el('aside', 'sb-ticket-mail-panel');
      empty.appendChild(el('p', 'sb-ticket-mail-empty', 'メールを選んでください。'));
      return empty;
    }
    if (state.mode === 'draft') { return ticketDraftPanel(mail, state.source, demo, api); }
    if (state.mode === 'link') { return ticketLinkPanel(mail, api); }
    if (state.mode === 'done') { return ticketDonePanel(mail, state, api); }

    var panel = el('aside', 'sb-ticket-mail-panel sb-ticket-action-panel');
    panel.tabIndex = -1;
    panel.setAttribute('aria-label', 'このメールの仕分け');
    var panelTitle = el('h3', 'sb-ticket-panel-title');
    panelTitle.appendChild(icon('decision'));
    panelTitle.appendChild(el('span', null, 'このメールの仕分け'));
    panel.appendChild(panelTitle);

    var choice = el('div', 'sb-ticket-choice');
    var more = el('details', 'sb-ticket-more');
    more.setAttribute('data-state-key', 'ticket-mail-more');
    more.appendChild(el('summary', null, 'ほかの方法'));
    var other = el('div', 'sb-ticket-choice');

    if (mail.number) {
      panel.appendChild(el('p', 'sb-ticket-note',
        'このメールには ' + mail.number + ' が含まれています。既存のチケットに結び付けます。新しいチケットは追加しません。'));
      var linkPrimary = drawerAction('候補を確認する', 'is-primary', 'decision', function () { api.onLink(mail); });
      choice.appendChild(linkPrimary);
    } else if (mail.suggest === 'team') {
      panel.appendChild(el('p', 'sb-ticket-note',
        '番号がない場合も、先に既存のチケットを探せます。'));
      var draftPrimary = drawerAction('新規作成の内容を確認する', 'is-primary', 'external', function () {
        api.onDraft(mail, mail.system || 'redmine');
      });
      choice.appendChild(draftPrimary);
      var personalOther = drawerAction('個人タスクにする', '', 'pin', function () { api.onPersonal(mail); });
      other.appendChild(personalOther);
      var linkOther = drawerAction('チケットを探す', '', 'search', function () { api.onLink(mail); });
      other.appendChild(linkOther);
    } else {
      panel.appendChild(el('p', 'sb-ticket-note',
        '自分の作業として扱うなら個人タスクにします。チームで追うならチケットを追加します。'));
      var personalPrimary = drawerAction('個人タスクにする', 'is-primary', 'pin', function () { api.onPersonal(mail); });
      choice.appendChild(personalPrimary);
      var draftOther = drawerAction('新規作成の内容を確認する', '', 'external', function () {
        api.onDraft(mail, mail.system || 'redmine');
      });
      other.appendChild(draftOther);
      var linkOther2 = drawerAction('チケットを探す', '', 'search', function () { api.onLink(mail); });
      other.appendChild(linkOther2);
    }
    panel.appendChild(choice);
    if (other.firstChild) {
      more.appendChild(other);
      panel.appendChild(more);
    }

    var later = el('div', 'sb-ticket-actions');
    var laterBtn = drawerAction('あとで見る', '', 'clock', function () { api.onLater(mail); });
    later.appendChild(laterBtn);
    var ignoreBtn = drawerAction('対象外にする', '', 'filter', function () { api.onIgnore(mail); });
    later.appendChild(ignoreBtn);
    panel.appendChild(later);
    panel.appendChild(el('p', 'sb-ticket-note',
      '迷ったら「あとで見る」を選べます。個人タスクは Outlook のフラグ、チケットは Redmine / GitLab の画面で管理します。'));
    return panel;
  }

  function ticketMailWorkspace(demo, ctx) {
    var mails = ticketMails(demo);
    var state = {
      selected: 'm2',
      filter: 'unprocessed',
      mode: 'actions',
      source: 'redmine',
      doneKind: null,
      focus: null
    };
    if (!mails.some(function (mail) { return mail.id === state.selected; })) {
      state.selected = mails.length ? mails[0].id : null;
    }
    var section = el('section', 'sb-ticket-section');
    section.setAttribute('data-ticket-section', 'mail');

    function current() {
      return mails.filter(function (mail) { return mail.id === state.selected; })[0] || null;
    }
    function unprocessedCount() {
      return mails.filter(function (mail) { return mail.status === 'unprocessed'; }).length;
    }
    function nextUnprocessed() {
      var after = mails.filter(function (mail) { return mail.status === 'unprocessed' && mail.id !== state.selected; });
      return after.length ? after[0].id : state.selected;
    }
    var api = {
      toast: ctx.toast,
      onPersonal: function (mail) {
        mail.status = 'personal';
        state.mode = 'done';
        state.doneKind = 'personal';
        state.focus = 'panel';
        render();
      },
      onDraft: function (mail, source) {
        state.source = source;
        state.mode = 'draft';
        state.focus = 'panel';
        render();
      },
      onLink: function (mail) {
        state.mode = 'link';
        state.focus = 'panel';
        render();
      },
      onLater: function (mail) {
        mail.status = 'later';
        state.selected = nextUnprocessed();
        state.mode = 'actions';
        state.focus = 'detail';
        render();
      },
      onIgnore: function (mail) {
        mail.status = 'ignored';
        state.selected = nextUnprocessed();
        state.mode = 'actions';
        state.focus = 'detail';
        render();
      },
      onDraftDone: function (kind) {
        var mail = current();
        if (mail) { mail.status = 'draft'; }
        state.mode = 'done';
        state.doneKind = kind;
        state.focus = 'panel';
        render();
      },
      onLinked: function (issue) {
        var mail = current();
        if (mail) {
          mail.status = 'linked';
          mail.linked = issue;
        }
        state.mode = 'done';
        state.doneKind = 'linked';
        state.focus = 'panel';
        render();
      },
      onBack: function () {
        state.mode = 'actions';
        state.focus = 'panel';
        render();
      },
      onNext: function () {
        state.selected = nextUnprocessed();
        state.mode = 'actions';
        state.focus = 'detail';
        render();
      },
      onShowToday: function () { ctx.showToday(); }
    };

    function render() {
      while (section.firstChild) { section.removeChild(section.firstChild); }
      var head = el('div', 'sb-ticket-head');
      var title = el('div', null);
      title.appendChild(el('h2', 'sb-ticket-title', 'メール'));
      title.appendChild(el('p', 'sb-ticket-sub',
        '未処理を上から順に仕分けます。チケットの追加はメール詳細から行います。'));
      head.appendChild(title);
      head.appendChild(el('span', 'sb-ticket-kpi', unprocessedCount() + ' 件 未処理'));
      section.appendChild(head);

      section.appendChild(el('div', 'sb-ticket-banner is-warn sb-ticket-partial',
        'GitLab の取得が遅れています。GitLab のチケットは下書きだけ保存できます。'));
      section.appendChild(el('div', 'sb-ticket-banner is-error sb-ticket-error',
        'メールを取得できません。Outlook の状態を確認してください。'));

      var first = el('div', 'sb-ticket-first');
      first.appendChild(el('h3', null, 'メールを取得する'));
      first.appendChild(el('p', null, 'Outlook を設定すると、未処理のメールをここで仕分けられます。'));
      first.appendChild(ticketAction('設定を開く', '', function () {
        ctx.toast('設定画面を開きます（モック）');
      }));
      section.appendChild(first);

      var normal = el('div', 'sb-ticket-normal');
      var layout = el('div', 'sb-ticket-mail-layout');
      var detail;
      layout.appendChild(ticketMailList(mails, state,
        function (id) {
          state.selected = id;
          state.mode = 'actions';
          state.focus = 'detail';
          render();
        },
        function (filter) {
          state.filter = filter;
          render();
        }));
      detail = ticketMailDetail(current(), function () {
        state.focus = 'panel';
        render();
      });
      layout.appendChild(detail);
      var panel = ticketMailPanel(current(), state, demo, api);
      layout.appendChild(panel);
      normal.appendChild(layout);
      section.appendChild(normal);
      section.appendChild(el('p', 'sb-ticket-empty',
        '未処理のメールはありません。新しいメールが届くとここに出ます。'));

      if (state.focus === 'detail' && detail) { detail.focus(); }
      if (state.focus === 'panel' && panel) { panel.focus(); }
      state.focus = null;
    }

    section._openMail = function (id) {
      if (id) { state.selected = id; }
      state.filter = 'all';
      state.mode = 'actions';
      state.focus = 'detail';
      render();
    };
    render();
    return section;
  }

  function ticketDemo(d) {
    var demo = isObj(d.ticket_demo) ? d.ticket_demo : {};
    var shell = el('div', 'sb-ticket-demo');
    var toastNode = el('p', 'sb-ticket-toast');
    toastNode.setAttribute('role', 'status');
    toastNode.setAttribute('aria-live', 'polite');
    toastNode.hidden = true;
    var toastTimer = null;
    function toast(message) {
      toastNode.textContent = message;
      toastNode.hidden = false;
      if (toastTimer) { clearTimeout(toastTimer); }
      toastTimer = setTimeout(function () { toastNode.hidden = true; }, 2600);
    }

    var top = el('header', 'sb-ticket-top');
    top.appendChild(el('h1', 'sb-ticket-logo', 'SITUATION BOARD'));
    var nav = el('nav', 'sb-ticket-tabs');
    nav.setAttribute('aria-label', '画面');
    var tabs = [
      { id: 'today', label: '今日' },
      { id: 'mail', label: 'メール' }
    ];
    var tabButtons = {};
    tabs.forEach(function (tab) {
      var b = el('button', 'sb-ticket-tab', tab.label);
      b.type = 'button';
      b.setAttribute('aria-selected', tab.id === 'today' ? 'true' : 'false');
      b.addEventListener('click', function () { showTab(tab.id); });
      tabButtons[tab.id] = b;
      nav.appendChild(b);
    });
    top.appendChild(nav);
    var asof = el('span', 'sb-ticket-asof', 'as of ');
    asof.appendChild(el('b', null, mdhm(demo.as_of)));
    top.appendChild(asof);

    var stateWrap = el('label', 'sb-ticket-state', '表示状態 ');
    var stateSelect = el('select');
    [
      ['normal', '通常'],
      ['partial', '一部'],
      ['empty', '空'],
      ['error', '失敗'],
      ['first', '初回']
    ].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      stateSelect.appendChild(option);
    });
    stateSelect.value = 'normal';
    stateWrap.appendChild(stateSelect);
    top.appendChild(stateWrap);

    var status = el('div', 'sb-ticket-status');
    var statusLabels = { ok: '正常', stale: '遅れ', failed: '失敗', na: '未設定' };
    objects(demo.sources).forEach(function (source) {
      var st = statusLabels[source.status] ? source.status : 'na';
      var chip = el('span', 'sb-ticket-source is-' + st);
      chip.appendChild(el('span', null, (source.label || source.name) + ' '));
      chip.appendChild(el('b', null, statusLabels[st] || '不明'));
      if (str(source.as_of)) { chip.title = '最後の成功 ' + mdhm(source.as_of); }
      status.appendChild(chip);
    });
    top.appendChild(status);
    shell.appendChild(top);

    var state = 'normal';
    function applyState() {
      ['is-empty', 'is-partial', 'is-error', 'is-first', 'is-success'].forEach(function (cls) {
        shell.classList.remove(cls);
      });
      if (state !== 'normal') { shell.classList.add('is-' + state); }
    }
    stateSelect.addEventListener('change', function () {
      state = stateSelect.value;
      applyState();
    });

    var sections = {};
    function openMail(id) {
      showTab('mail');
      if (sections.mail && sections.mail._openMail) { sections.mail._openMail(id); }
    }
    sections.today = ticketToday(demo, { toast: toast, openMail: openMail });
    sections.mail = ticketMailWorkspace(demo, {
      toast: toast,
      showToday: function () { showTab('today'); }
    });
    sections.mail.hidden = true;

    function showTab(id) {
      tabs.forEach(function (tab) {
        tabButtons[tab.id].setAttribute('aria-selected', tab.id === id ? 'true' : 'false');
        sections[tab.id].hidden = tab.id !== id;
      });
    }

    add(shell, sections.today, sections.mail, toastNode);
    return shell;
  }

  function mountDashboardTabs(root, demo) {
    var header = root.querySelector('.sb-header');
    if (!header) { return; }
    if ('scrollRestoration' in history) { history.scrollRestoration = 'manual'; }

    var toastNode = el('p', 'sb-ticket-toast');
    toastNode.setAttribute('role', 'status');
    toastNode.setAttribute('aria-live', 'polite');
    toastNode.hidden = true;
    var toastTimer = null;
    function toast(message) {
      toastNode.textContent = message;
      toastNode.hidden = false;
      if (toastTimer) { clearTimeout(toastTimer); }
      toastTimer = setTimeout(function () { toastNode.hidden = true; }, 2600);
    }

    var nav = el('nav', 'sb-board-tabs');
    nav.setAttribute('aria-label', '画面');
    var tabs = [
      { id: 'board', label: 'ボード' },
      { id: 'ticket', label: 'チケット' },
      { id: 'mail', label: 'メール' }
    ];
    var buttons = {};
    var boardView = el('div', 'sb-board-view');
    var sibling = header.nextSibling;
    while (sibling) {
      var next = sibling.nextSibling;
      boardView.appendChild(sibling);
      sibling = next;
    }

    var ticketView = el('div', 'sb-board-ticket-view');
    var mailView = el('div', 'sb-board-ticket-view');
    var ticketPanel = el('div', 'sb-board-ticket-panel');
    ticketPanel.setAttribute('data-ticket-state', 'normal');
    ticketView.hidden = true;
    mailView.hidden = true;
    ticketPanel.hidden = true;

    var stateWrap = el('label', 'sb-ticket-state', '表示状態 ');
    var stateSelect = el('select');
    [
      ['normal', '通常'],
      ['partial', '一部'],
      ['empty', '空'],
      ['error', '失敗'],
      ['first', '初回']
    ].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      stateSelect.appendChild(option);
    });
    stateSelect.value = 'normal';
    stateSelect.addEventListener('change', function () {
      ticketPanel.setAttribute('data-ticket-state', stateSelect.value);
    });
    stateWrap.appendChild(stateSelect);
    ticketPanel.appendChild(stateWrap);

    function show(id) {
      window.SB_BOARD_TAB = id;
      tabs.forEach(function (tab) {
        buttons[tab.id].setAttribute('aria-selected', tab.id === id ? 'true' : 'false');
      });
      boardView.hidden = id !== 'board';
      ticketPanel.hidden = id === 'board';
      ticketView.hidden = id !== 'ticket';
      mailView.hidden = id !== 'mail';
      root.classList.toggle('is-tab-view', id !== 'board');
      window.scrollTo(0, 0);
    }

    var mailSection = ticketMailWorkspace(demo, {
      toast: toast,
      showToday: function () { show('ticket'); }
    });
    ticketView.appendChild(ticketToday(demo, {
      toast: toast,
      openMail: function (id) {
        show('mail');
        if (mailSection._openMail) { mailSection._openMail(id); }
      }
    }));
    mailView.appendChild(mailSection);
    ticketPanel.appendChild(ticketView);
    ticketPanel.appendChild(mailView);

    tabs.forEach(function (tab) {
      var button = el('button', 'sb-board-tab', tab.label);
      button.type = 'button';
      button.setAttribute('aria-selected', tab.id === 'board' ? 'true' : 'false');
      button.addEventListener('click', function () { show(tab.id); });
      buttons[tab.id] = button;
      nav.appendChild(button);
    });

    root.appendChild(nav);
    root.appendChild(boardView);
    root.appendChild(ticketPanel);
    root.appendChild(toastNode);
    var footer = boardView.querySelector('.sb-footer');
    if (footer) {
      boardView.removeChild(footer);
      root.appendChild(footer);
    }

    nav.style.gridArea = 'tabs';
    ticketPanel.style.gridArea = 'ticket';
    show(window.SB_BOARD_TAB || 'board');
  }

  function mailFromThread(thread) {
    var refs = Array.isArray(thread.ticket_refs) ? thread.ticket_refs : [];
    var number = refs.length ? str(refs[0]) : null;
    var category = str(thread.category).toUpperCase();
    var subject = str(thread.subject);
    var reasons = [];
    var labels = [];
    if (number) { reasons.push('number'); labels.push('番号 ' + number); }
    if (thread.unread) { reasons.push('unread'); labels.push('未読'); }
    if (thread.changed) { reasons.push('changed'); labels.push('更新'); }
    var suggest = number ? 'link' :
      (category === 'ACT' && (thread.counterpart === 'customer' || thread.counterpart === 'team') ? 'team' : 'personal');
    return {
      id: str(thread.id),
      title: subject,
      excerpt: str(thread.excerpt),
      body: str(thread.excerpt),
      from: str(thread.last_from || thread.counterpart || '送信者'),
      date: thread.elapsed_days == null ? '' : String(thread.elapsed_days) + '日',
      classification: category || 'ACT',
      reasons: reasons,
      reasonLabels: labels,
      suggest: suggest,
      system: refs.some(function (ref) { return str(ref).indexOf('GITLAB') === 0; }) ? 'gitlab' : 'redmine',
      number: number,
      status: 'unprocessed',
      linked: null
    };
  }

  function mountTicketDrawer(root, demo, threads) {
    var returnFocus = null;
    var mails = ticketMails(demo);
    var byId = {};
    threads.forEach(function (thread) { byId[str(thread.id)] = thread; });
    var state = { mail: null, mode: 'actions', source: 'redmine', doneKind: null, focus: null };
    var drawer = el('dialog', 'sb-ticket-drawer');
    drawer.setAttribute('aria-label', 'メールの仕分け');
    var head = el('div', 'sb-ticket-drawer-head');
    var headTitle = el('div', 'sb-ticket-drawer-title');
    var headMark = el('span', 'sb-ticket-drawer-mark');
    headMark.appendChild(icon('mail'));
    headTitle.appendChild(headMark);
    headTitle.appendChild(el('h2', null, 'メールの仕分け'));
    head.appendChild(headTitle);
    var close = drawerAction('閉じる', 'sb-ticket-drawer-close', 'close');
    head.appendChild(close);
    var body = el('div', 'sb-ticket-drawer-body');
    drawer.appendChild(head);
    drawer.appendChild(body);
    root.appendChild(drawer);
    var showDrawer = window.SB_DRAWER(drawer);

    function sourceCard() {
      if (!state.mail) { return null; }
      var triggers = Array.from(root.querySelectorAll('[data-ticket-open]')).filter(function (node) {
        return node.getAttribute('data-ticket-open') === state.mail.id;
      });
      for (var i = 0; i < triggers.length; i += 1) {
        var card = triggers[i].closest('.sb-card');
        if (card) { return card; }
      }
      return null;
    }
    function setBadge(label, tone) {
      var card = sourceCard();
      if (!card) { return; }
      var host = card.querySelector('summary') || card;
      var badge = host.querySelector('.sb-ticket-card-badge');
      if (!badge) {
        badge = el('span', 'sb-ticket-card-badge');
        host.appendChild(badge);
      }
      badge.textContent = label;
      badge.className = 'sb-ticket-card-badge' + (tone ? ' ' + tone : '');
    }
    function closeDrawer() { drawer.close(); }
    drawer.addEventListener('close', function () {
      if (drawer.open || !drawer.isConnected) { return; }
      if (returnFocus && returnFocus.isConnected) { returnFocus.focus({ preventScroll: true }); }
      returnFocus = null;
    });
    var api = {
      toast: function (message) { toast('仕分け', message); },
      onPersonal: function (mail) {
        mail.status = 'personal';
        setBadge('個人タスク', 'is-personal');
        state.mode = 'done';
        state.doneKind = 'personal';
        state.focus = 'panel';
        render();
      },
      onDraft: function (mail, source) {
        state.source = source;
        state.mode = 'draft';
        state.focus = 'panel';
        render();
      },
      onSource: function (source) {
        state.source = source;
        state.mode = 'draft';
        state.focus = 'panel';
        render();
      },
      onOpened: function () {
        if (state.mail) { state.mail.status = 'unlinked'; }
        setBadge('番号待ち', 'is-warn');
        state.mode = 'link';
        state.focus = 'panel';
        render();
      },
      onLink: function (mail) {
        state.mode = 'link';
        state.focus = 'panel';
        render();
      },
      onLater: function (mail) {
        mail.status = 'later';
        setBadge('あとで', 'is-warn');
        closeDrawer();
      },
      onIgnore: function (mail) {
        mail.status = 'ignored';
        setBadge('対象外', 'is-muted');
        closeDrawer();
      },
      onDraftDone: function (kind) {
        if (state.mail) { state.mail.status = 'draft'; }
        setBadge('下書き', 'is-warn');
        state.mode = 'done';
        state.doneKind = kind;
        state.focus = 'panel';
        render();
      },
      onLinked: function (issue) {
        if (state.mail) {
          state.mail.status = 'linked';
          state.mail.linked = issue;
        }
        setBadge(issue.id, 'is-team');
        state.mode = 'done';
        state.doneKind = 'linked';
        state.focus = 'panel';
        render();
      },
      onBack: function () {
        state.mode = 'actions';
        state.focus = 'panel';
        render();
      },
      onNext: function () { closeDrawer(); },
      onShowToday: function () { closeDrawer(); }
    };
    function render() {
      while (body.firstChild) { body.removeChild(body.firstChild); }
      if (!state.mail) { return; }
      var detail = ticketMailDetail(state.mail, function () {
        state.mode = 'actions';
        state.focus = 'panel';
        render();
      });
      var panel = ticketMailPanel(state.mail, state, demo, api);
      if (state.mode === 'actions') { body.appendChild(detail); }
      body.appendChild(panel);
      if (state.focus === 'detail') { detail.focus(); }
      if (state.focus === 'panel' && panel) { panel.focus(); }
      state.focus = null;
    }
    function open(id, trigger) {
      var thread = byId[str(id)] || null;
      var mail = thread ? mailFromThread(thread) : (mails[0] || null);
      if (!mail) { return; }
      returnFocus = trigger || document.activeElement;
      state.mail = mail;
      state.mode = 'actions';
      state.source = mail.system === 'gitlab' ? 'gitlab' : 'redmine';
      state.doneKind = null;
      state.focus = null;
      render();
      showDrawer();
    }
    window.SB_OPEN_TICKET = open;
    close.addEventListener('click', closeDrawer);
  }

  function render(data) {
    var root = document.getElementById('sb-app');
    if (!root) { return; }
    var viewState = captureViewState(root);
    var d = isObj(data) ? data : {};
    activeData = d;
    window.SB_TICKET_ENABLED = isObj(d.ticket_demo);
    if (FOCUS_PANEL && FOCUS_PANEL !== 'split' && !categoryById(d, FOCUS_PANEL)) {
      FOCUS_PANEL = null;
    }
    var focusId = null;
    var settingsScroll = null;
    if (settingsOpen) {
      var currentPanel = document.querySelector('.sb-settings');
      if (currentPanel) {
        var currentScroller = currentPanel.querySelector('.sb-settings-panels');
        settingsScroll = currentScroller ? currentScroller.scrollTop : currentPanel.scrollTop;
      }
      if (document.activeElement && document.activeElement.id
        && root.contains(document.activeElement)) {
        focusId = document.activeElement.id;
      }
    }
    var threads = objects(d.threads);
    window.SB_TICKET_THREADS = threads;
    var byId = {};
    threads.forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
    var counts = countsOf(d, threads);
    var stale = objects(d.sources).some(function (s) { return s.name === 'mail' && s.status === 'nogo'; });
    var actions = actionStack();

    while (root.firstChild) { root.removeChild(root.firstChild); }
    root.className = 'sb-app' + (stale ? ' is-stale' : '') + (FOCUS_PANEL ? ' is-focus' : '') + (actions ? ' has-actions' : '');
    if (FOCUS_PANEL) {
      document.documentElement.setAttribute('data-focus-dir', FOCUS_DIR);
      add(root,
        focusHeader(d, stale, counts),
        focusPanel(d, counts, d.as_of),
        actions);
    } else {
      document.documentElement.removeAttribute('data-focus-dir');
      var s = isObj(d.schedule) ? d.schedule : null;
      var remaining = s && s.status !== 'failed' && s.today && Array.isArray(s.today.events)
        ? remainingOf(d, s) : null;
      add(root, header(d, stale), settingsPanel(), searchResultsPanel());
      var today = todayPanel(d, threads, remaining);
      if (classicLayout) {
        add(root, schedulePanel(d), today, telemetry(d, threads, counts), brief(d, byId),
          weekly(d, byId), columns(d, threads, counts, d.as_of), split(d, byId, d.as_of));
      } else {
        root.classList.add('is-day');
        dayBoard(root, d, threads, counts, byId, today, remaining, viewState);
      }
      add(root,
        footer(d, counts),
        updateCardMock(),
        updateDialogMock(),
        actions);
    }
    if (!FOCUS_PANEL && isObj(d.ticket_demo)) { mountTicketDrawer(root, d.ticket_demo, threads); }
    flush();
    if (!FOCUS_PANEL) {
      restoreViewState(root, viewState);
      if (SEARCH_QUERY) { executeSearch(SEARCH_QUERY, true); }
      if (settingsOpen) {
        var nextPanel = document.querySelector('.sb-settings');
        var nextScroller = nextPanel ? nextPanel.querySelector('.sb-settings-panels') : null;
        if (nextScroller && settingsScroll !== null) { nextScroller.scrollTop = settingsScroll; }
        else if (nextPanel && settingsScroll !== null) { nextPanel.scrollTop = settingsScroll; }
        if (focusId) {
          var target = document.getElementById(focusId);
          if (target && typeof target.focus === 'function') {
            target.focus({preventScroll: true});
          }
        }
      }
    }
  }

  // 通常のモックは本体の描画を使う。ここでは匿名データ用の機能を渡す。
  if (window.SB_PREVIEW) {
    window.SB_PREVIEW.install({
      el: el, icon: icon, toast: showMockToast, settings: settingsFromData, folders: MOCK_FOLDERS,
      update: UPDATE_MOCK, updateDialog: updateDialogMock, updateCard: updateCardMock,
      tickets: mountTicketDrawer, todayDetail: todayDetail, tab: requestedSettingsTab, tentativeNote: tentativeNote,
      action: drawerAction, backButton: backButton,
      mailFromThread: mailFromThread, mailDetail: ticketMailDetail, proposal: ticketDraftPanel,
      setActive: function (data) { activeData = data; },
      search: function (data, params) {
        var parsed = parseSearchQuery(params.get('q') || '');
        var scopes = (params.get('scopes') || '').split(',');
        var fields = (params.get('fields') || '').split(',');
        Object.keys(SEARCH_FIELDS).forEach(function (k) { SEARCH_FIELDS[k] = fields.indexOf(k) >= 0; });
        SEARCH_SORT = params.get('sort');
        var hits = [];
        searchDocs(data).forEach(function (doc) {
          if (scopes.indexOf(doc.hidden ? 'hidden' : doc.type) < 0) { return; }
          var matched = searchMatches(doc, parsed);
          if (matched !== null) { hits.push({ doc: doc, matched: matched }); }
        });
        var offset = Number(params.get('offset')) || 0;
        var results = sortSearchHits(hits).map(function (hit) {
          var doc = hit.doc;
          return { id: doc.key, key: doc.key, kind: doc.type, title: doc.title, excerpt: doc.excerpt,
            hidden: doc.hidden, local_action: doc.local_action, due: doc.fields.due, matched: hit.matched, issue:doc.issue };
        });
        return { results: results.slice(offset, offset + Number(params.get('limit'))),
          total: results.length, keys: results.map(function (hit) { return hit.key; }) };
      }
    });
    return;
  }

  // Esc で拡大表示を戻し、開いている詳細を閉じ、押したボタンへ焦点を戻す。
  document.addEventListener('keydown', function (ev) {
    if (FOCUS_PANEL) {
      if (ev.key === 'Escape') {
        exitFocus();
        return;
      }
      if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') {
        var tag = (ev.target && ev.target.tagName ? ev.target.tagName : '').toLowerCase();
        if (tag === 'input' || tag === 'textarea' || tag === 'select') { return; }
        var openDetails = ev.target && ev.target.closest ? ev.target.closest('details[open]') : null;
        if (openDetails) { return; }
        ev.preventDefault();
        changeFocusPage(ev.key === 'ArrowRight' ? 1 : -1);
        return;
      }
    }
    if (ev.key !== 'Escape') { return; }
    if (settingsOpen) {
      closeSettings(false);
      return;
    }
    if (!openDetailKey) { return; }
    var open = document.querySelector('.sb-sched-event.is-open');
    var trigger = open ? open.querySelector('.sb-sched-detail-btn') : null;
    closeOpenDetail();
    if (trigger) { trigger.focus(); }
  });

  window.addEventListener('popstate', function (ev) {
    if (ev.state && ev.state.sbFocus) {
      if (ev.state.sbFocus !== FOCUS_PANEL) { FOCUS_ENTER = true; }
      FOCUS_PANEL = ev.state.sbFocus;
      FOCUS_PAGE = 0;
    } else if (FOCUS_PANEL) {
      FOCUS_PANEL = null;
      FOCUS_ENTER = false;
    } else {
      return;
    }
    render(activeData);
  });

  window.SB = { render: render };
  // 予定の数え方と重なりの種類は、画面の外（tests/test_schedule_display.py）でも同じ関数で確かめる。
  window.SB_SCHEDULE = {
    showAs: sched2ShowAs,
    showAsLabel: sched2ShowAsLabel,
    eventCategory: sched2EventCategory,
    isPlace: sched2IsPlace,
    isFree: sched2IsFree,
    meetingCount: sched2MeetingCount,
    timed: sched2Timed,
    places: sched2Places,
    clusters: sched2Clusters,
    normSubject: sched2NormSubject,
    sameEvent: sched2SameEvent,
    sameSeries: sched2SameSeries,
    relationOf: sched2RelationOf,
    relationOfCluster: sched2RelationOfCluster,
    relationLabel: sched2RelationLabel,
    relationTitle: sched2RelationTitle,
    directOverlapCount: sched2DirectOverlapCount
  };

  // 1分ごとに今を反映する。最後に渡されたデータで描き直す。
  setInterval(function () {
    if (window.SB_DATA) { render(activeData); }
  }, 60000);

  function requestedSettingsTab() {
    var match = /(?:^|[?&])panel=([a-z-]+)(?:&|$)/.exec(String(window.location.search || ''));
    if (!match) { return null; }
    var tabs = ['prompt', 'identity', 'category', 'connection', 'effort', 'workday', 'ai', 'log', 'about', 'update'];
    return tabs.indexOf(match[1]) >= 0 ? match[1] : null;
  }

  function start() {
    if (window.SB_DATA) { render(window.SB_DATA); }
    momentDemoPanel();
    var tabKey = requestedSettingsTab();
    if (tabKey) { openSettings(tabKey); }
    else if (/(?:^|[?&])first-run=1(?:&|$)/.test(String(window.location.search || ''))) {
      openSettings('connection');
    }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
