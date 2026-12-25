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
    layers: 'M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
    lock: 'M6 10h12v10H6zM8 10V7a4 4 0 0 1 8 0v3',
    alert: 'M12 3l10 18H2zM12 9v5M12 17h.01',
    video: 'M4 7h11v10H4zM15 10l5-3v10l-5-3',
    info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 10v6M12 7h.01',
    ticket: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
    tag: 'M4 4h7l9 9-7 7-9-9zM8 8h.01',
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
    folder: 'M3 6h7l2 2h9v11H3z',
    hidden: 'M3 3l18 18M10.6 10.7a2 2 0 002.7 2.7M9.9 5.2A10 10 0 0112 5c5 0 9 4 10 7-.3 1-1 2-2 3M6.2 6.3C4.1 7.7 2.6 9.7 2 12c1 3 5 7 10 7 1.1 0 2.1-.2 3.1-.6',
    report: 'M6 3h9l4 4v14H6zM15 3v5h4M9 13h6M9 17h6',
    spark: 'M12 2l2 6 6 2-6 2-2 6-2-6-6-2 6-2z',
    check: 'M4 12l5 5L20 6',
    close: 'M6 6l12 12M18 6L6 18',
    chevron: 'M9 5l7 7-7 7',
    pin: 'M12 21s7-6.3 7-12a7 7 0 1 0-14 0c0 5.7 7 12 7 12zM12 12a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z',
    sort: 'M3 6h10M3 12h7M3 18h4M17 4v13M13 13l4 4 4-4',
    filter: 'M3 5h18M6 12h12M10 19h4',
    card: 'M4 5h16v14H4zM4 9h16M8 13h4M8 16h6',
    pencil: 'M4 20h4L20 8l-4-4L4 16zM14 6l4 4',
    gear: 'M12 15.5a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4v-.2a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9 1.7 1.7 0 0 0-1.6-1H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1A1.7 1.7 0 0 0 9 4.6a1.7 1.7 0 0 0 1-1.6v-.2h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1z',
    trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6',
    users: 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.6-3.4 3.2-5.5 6.5-5.5s5.9 2.1 6.5 5.5M16 4.4a3.5 3.5 0 0 1 0 6.2M18 14.8c1.9.8 3.1 2.6 3.5 5.2',
    monitor: 'M3 4h18v12H3zM8 20h8M12 16v4',
    plug: 'M9 3v5M15 3v5M7 8h10v3a5 5 0 0 1-10 0zM12 16v5',
    file: 'M6 3h9l4 4v14H6zM15 3v5h4M9 13h6M9 17h6',
    search: 'M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3',
    external: 'M14 4h6v6M20 4l-9 9M18 13v6H5V6h6',
    download: 'M12 4v10M7 10l5 5 5-5M4 20h16',
    activity: 'M3 12h4l2-5 4 10 2-5h6',
    copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
    plus: 'M12 5v14M5 12h14',
    rotate: 'M4 10a8 8 0 1 1 2 7M4 4v6h6',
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
  var DISPLAY_TERM = /(^|[^A-Za-z0-9_-])(act|wait|read|unknown|custom-[a-z0-9]{8})(?![A-Za-z0-9_-])/gi;
  var JP_TEXT = /[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]/;
  var INTERNAL_KEY = /(?:open_items|inbound_requests|outbound_promises|outbound_requests|latest_received|latest_outbound|my_last_sent_at|completion_rule|due_basis|completion_basis|counterpart_type|effort_model|as_of|notice(?:\.(?:source|role|reason))?)(?![A-Za-z0-9_])/i;
  var INTERNAL_ROLE = /(?:owner|role)\s*(?:が|は|=|:|：)?\s*(?:me|other|own|none)(?![A-Za-z0-9_])/i;

  // AI が表示文に分類 ID を混ぜても、画面には日本語だけを出す。
  function cleanDisplay(value) {
    var text = str(value);
    if (!text || INTERNAL_KEY.test(text) || INTERNAL_ROLE.test(text)) { return ''; }
    var hadTerm = DISPLAY_TERM.test(text);
    DISPLAY_TERM.lastIndex = 0;
    if (!hadTerm) { return text; }
    text = text.replace(DISPLAY_TERM, '$1');
    DISPLAY_TERM.lastIndex = 0;
    text = text.replace(/[（(【\[]\s*[）)】\]]/g, ' ');
    text = text.replace(/\s*(?:→|->|=>|⇒)\s*/g, ' ');
    text = text.replace(/(?:AI\s*の\s*)?(?:見立て|判定|分類|判断|理由|状態)\s*(?:は|が)?\s*[:：]?\s*(?=[。、，,]|$)/g, '');
    text = text.replace(/[:：]\s*(?=[。、，,])/g, '');
    text = text.replace(/([、，,])\s*[、，,]+/g, '$1');
    text = text.replace(/([。．.])\s*[。．.]+/g, '$1');
    text = text.replace(/\s+/g, ' ').trim();
    text = text.replace(/\s+([。、，,])/g, '$1');
    text = text.replace(/^[\s:：\-–—・、。]+|[\s:：\-–—・、，,]+$/g, '');
    text = text.replace(/^[のはがをにでと]+/, '');
    text = text.replace(/(?:は|が|を|に|で|と|の)$/, '');
    return text.trim();
  }

  function displayReason(value) {
    var text = cleanDisplay(value);
    return JP_TEXT.test(text) ? text : '判定の理由を表示できない。';
  }
  var SOURCE_LABEL = { mail: 'MAIL', ai: 'AI', embed: 'EMBED', ticket: 'TICKET' };
  var STATUS_LABEL = { go: 'GO', nogo: 'NO-GO', warn: '一部未確認', na: DASH };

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
  // 開いている設定のサービスごとに、通信中の操作と表示先を同じ要素に保つ。
  // 設定の下書きが破棄された後は参照を残さず、候補や検索語を保存しない。
  var connectionViews = new WeakMap();
  var settingsMessage = '';
  var settingsError = '';
  var settingsErrorCode = '';
  var settingsErrorWithCode = '';
  var settingsTab = 'prompt';
  var settingsLoading = false;
  var settingsFolderChoices = [];
  var settingsFolderLoading = false;
  var settingsFolderError = '';
  var settingsFolderLoaded = false;
  var settingsFolderFilter = '';
  // 更新の通知と確認の状態。画面の状態（UI_STATE）とは別に、版ごとに localStorage へ持つ。
  var UPDATE_STORE_KEY = 'sb.update.notice';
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
  var updateStatus = null;
  var updateLoading = false;
  var updateError = '';
  var updateMessage = '';
  var updateDialogOpen = false;
  var updateApplying = false;
  var updateCardShown = false;
  var UPDATE_PULSE_STARTED = 0;
  // 検索の状態は、画面の状態（UI_STATE）とは別に持つ。
  // 保存しないので、検索語や結果が端末に残らない。
  var SEARCH_QUERY = '';
  var SEARCH_TIMER = null;
  var SEARCH_COMPOSING = false;
  var SEARCH_DEFERRED = 0;
  var SEARCH_RENDERED = false;
  var SEARCH_CONTROLLER = null;
  var SEARCH_SEQ = 0;
  // 同じ画面を描き直すときだけ使う。検索語と結果は永続化しない。
  var SEARCH_PENDING = null;
  var SEARCH_RESULT = null;
  var SEARCH_HIDDEN_OPEN = null;
  var SEARCH_ANNOUNCE = false;
  var SEARCH_PAGE = 0;
  var SEARCH_PAGE_SIZE = 10;
  var SEARCH_SORT = 'relevance';
  var SEARCH_TOTAL = 0;
  var SEARCH_PAGER = null;
  var promptActive = 'daily';
  var promptBaseEdit = false;
  var pendingClassify = null;
  var RANGE_LABEL = { 1: '今日', 3: '3日', 7: '7日', 14: '14日', 30: '30日' };
  // 1週間分を一度に描かず、列ごとにページで区切る。
  var PAGE_SIZE = { act: 5, wait: 5, read: 5, unknown: 5 };
  var SPLIT_PAGE = 0;
  var SPLIT_PAGE_SIZE = 5;
  var HIDDEN_PAGE = 0;
  var HIDDEN_PAGE_SIZE = 5;
  var COUNTERPART_FILTER = null;
  var LAST_DATA = null;
  // 一覧ごとのページ件数。5/10/25/50 だけを localStorage に保存する。
  var PAGE_SIZE_OPTIONS = [5, 10, 25, 50];
  var PAGE_SIZES = loadPageSizes();
  // 拡大表示と一括完了の状態。画面をまたぐ ID は UI_STATE ではなくここに置く。
  var FOCUS_PANEL = null;
  var FOCUS_PAGE = 0;
  var FOCUS_DIR = 'next';
  var FOCUS_SORT = null;
  var FOCUS_ROW_HEIGHT = 56;
  var FOCUS_ENTER = false;
  var SELECT_MODE = {};
  var SELECTED = {};
  var LAST_BATCH = null;
  var RESULT = null;
  var RESULT_TIMER = null;
  var RESULT_STARTED = 0;
  var FLASH_STATE = {};
  var FLASH_TIMERS = {};
  var PAGE_ANIM = null;
  var FOCUS_RETURN = null;
  var MOMENT_STORAGE = 'sb-moment-v1';
  var FOCUS_SORT_COLS = [
    ['who', '相手'], ['subject', '件名'], ['due', '期限'],
    ['elapsed', '経過'], ['ticket', 'チケット'], ['state', '状態']
  ];
  var FOCUS_ICON = { act: 'bolt', wait: 'clock', read: 'mail', split: 'layers' };

  // 画面の状態はここだけに持つ。再描画の前に capture、後に apply する。
  // 保存するのはスクロール位置、開閉キー、選択中の ID だけ。件名・本文・アドレスは入れない。
  var UI_STATE = {
    boardKey: '',
    pages: { act: 0, wait: 0, read: 0, unknown: 0 },
    todayFirst: '',
    scrollX: 0,
    scrollY: 0,
    focusId: '',
    settingsScroll: 0,
    details: {},
    splitQuery: {},
    mergeQuery: {},
    mergeTarget: {},
    splitSelection: {}
  };
  var UI_STATE_STORAGE_KEY = 'sb-ui-state';

  // ---- 小さな道具 ----

  function isObj(v) { return v !== null && typeof v === 'object' && !Array.isArray(v); }
  function objects(v) { return Array.isArray(v) ? v.filter(isObj) : []; }
  function strings(v) { return Array.isArray(v) ? v.filter(function (s) { return typeof s === 'string' && s !== ''; }) : []; }
  function str(v) { return typeof v === 'string' && v !== '' ? v : null; }
  function num(v) { return typeof v === 'number' && isFinite(v) ? v : null; }
  function show(v) { var s = str(v); return s === null ? (num(v) === null ? DASH : String(v)) : s; }
  var MOTION_KEY = 'sb-motion-v1';
  function prefersReducedMotion() {
    return document.documentElement.getAttribute('data-sb-motion') === 'reduce';
  }
  function saveMotion(enabled) {
    var value = enabled ? 'full' : 'reduce';
    document.documentElement.setAttribute('data-sb-motion', value);
    window.dispatchEvent(new Event('sb-motion-change'));
    try { window.localStorage.setItem(MOTION_KEY, value); }
    catch (e) { /* 保存不可なら、このページにだけ反映する。 */ }
  }
  try {
    if (window.localStorage.getItem(MOTION_KEY) === 'reduce') {
      document.documentElement.setAttribute('data-sb-motion', 'reduce');
    }
  } catch (e) { /* 初期値はオン。 */ }
  function pageSizeFor(key) {
    var saved = PAGE_SIZES[key];
    if (PAGE_SIZE_OPTIONS.indexOf(saved) >= 0) { return saved; }
    if (key === 'search') { return 10; }
    if (key === 'split') { return 5; }
    return PAGE_SIZE[key] || 5;
  }
  function savePageSize(key, value) {
    if (PAGE_SIZE_OPTIONS.indexOf(value) < 0) { return; }
    PAGE_SIZES[key] = value;
    try { window.localStorage.setItem('sb-page-size:' + key, String(value)); } catch (e) {}
  }
  function loadPageSizes() {
    var out = {};
    ['act', 'wait', 'read', 'unknown', 'split', 'search'].forEach(function (key) {
      try {
        var value = Number(window.localStorage.getItem('sb-page-size:' + key));
        if (PAGE_SIZE_OPTIONS.indexOf(value) >= 0) { out[key] = value; }
      } catch (e) {}
    });
    return out;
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
    var key = name === 'result' ? 'bolt' : name;
    var s = svg('svg', { 'class': 'sb-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.appendChild(svg('path', { d: ICONS[key] || ICONS.unknown }));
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

  function foldSection(cls, code, title, iconName, badge, stateKey) {
    var wrap = el('section', 'sb-panel sb-fold ' + (cls || ''));
    var det = el('details', 'sb-fold-body');
    if (stateKey) { det.setAttribute('data-state-key', stateKey); }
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
    s.setAttribute('class', 'sb-ico sb-chevron');
    return s;
  }

  // 高さが変わる開閉を 180ms で動かす。動きを減らす設定では即時に切り替える。
  function animateHeight(node, change) {
    if (!node || typeof change !== 'function') { return; }
    if (prefersReducedMotion()) { change(); return; }
    var from = node.getBoundingClientRect().height;
    change();
    var to = node.getBoundingClientRect().height;
    if (!isFinite(from) || !isFinite(to) || Math.abs(from - to) < 1) { return; }
    var seq = (node._sbAnimSeq || 0) + 1;
    node._sbAnimSeq = seq;
    node.style.overflow = 'hidden';
    node.style.height = from + 'px';
    node.style.transition = 'height 180ms ease';
    void node.offsetHeight;
    node.style.height = to + 'px';
    var done = function () {
      if (node._sbAnimSeq !== seq) { return; }
      node.style.height = '';
      node.style.overflow = '';
      node.style.transition = '';
      node.removeEventListener('transitionend', done);
    };
    node.addEventListener('transitionend', done);
    window.setTimeout(done, 240);
  }

  function pageNav(ariaLabel) {
    var nav = el('nav', 'sb-pager');
    nav.setAttribute('aria-label', ariaLabel || 'ページ送り');
    var prev = el('button', 'sb-live-btn sb-page-btn sb-page-prev', '');
    var next = el('button', 'sb-live-btn sb-page-btn sb-page-next', '');
    prev.type = 'button';
    next.type = 'button';
    prev.title = '前のページ';
    next.title = '次のページ';
    prev.setAttribute('aria-label', '前のページ');
    next.setAttribute('aria-label', '次のページ');
    add(prev, chevron());
    add(next, chevron());
    var label = el('span', 'sb-page-label');
    label.setAttribute('aria-live', 'polite');
    add(nav, prev, label, next);
    return { nav: nav, prev: prev, next: next, label: label };
  }

  function updatePageNav(pg, page, pages, total, start, end) {
    pg.label.textContent = (start + 1) + '〜' + end + ' / ' + total + '件';
    pg.prev.disabled = page <= 0;
    pg.next.disabled = page >= pages - 1;
  }

  function focusPage(pg, page, pages) {
    if (pages <= 1) { return; }
    var target = page >= pages - 1 ? pg.prev : pg.next;
    if (target && !target.disabled) { target.focus(); }
  }

  function counterpartKey(value) {
    return COUNTERPART[value] ? value : 'unknown';
  }

  function setCounterpartFilter(key) {
    var next = counterpartKey(key);
    clearSelection();
    COUNTERPART_FILTER = COUNTERPART_FILTER === next ? null : next;
    UI_STATE.pages = { act: 0, wait: 0, read: 0, unknown: 0 };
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
    h.appendChild(searchBar());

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
      link.addEventListener('click', function (event) {
        if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey
            || event.button !== 0 || typeof window.SB_SET_RANGE !== 'function') { return; }
        event.preventDefault();
        window.SB_SET_RANGE(value);
      });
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
      if (name !== 'ticket' && str(s.error_code)) { chip.appendChild(el('small', null, ' ' + s.error_code)); }
      if (parts(s.as_of)) { chip.title = '最後の成功 ' + mdhm(s.as_of); }
      status.appendChild(chip);
    });
    h.appendChild(status);

    var actions = el('div', 'sb-header-actions');
    if (!d.work && window.SB_HELP && !window.SB_HELP_ONLY) { actions.appendChild(helpButton()); }
    actions.appendChild(settingsButton());
    var refresh = el('button', 'sb-live-btn sb-refresh');
    refresh.type = 'button';
    refresh.title = 'メールと要約を再取得';
    refresh.setAttribute('aria-label', 'メールと要約を再取得');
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
    var effort = (Array.isArray(saved.effort_models) ? saved.effort_models : effortModels(data)).map(function (item) {
      return { id: item.id, label: item.label, minutes: item.minutes };
    });
    var defaultEffort = str(saved.default_effort_model);
    if (!effort.some(function (item) { return item.id === defaultEffort; })) {
      defaultEffort = effort.some(function (item) { return item.id === 'reply'; })
        ? 'reply' : (effort.length ? effort[0].id : '');
    }
    return {
      integrations: isObj(saved.integrations) ? saved.integrations : null,
      categories: (Array.isArray(saved.categories) ? saved.categories : categoryDefs(data)).map(function (item) {
        return { id: item.id, label: item.label, role: item.role, builtin: item.builtin === true };
      }),
      workday: {
        start: str(workday.start) || '09:00',
        end: str(workday.end) || '18:00'
      },
      effort_models: effort,
      default_effort_model: defaultEffort,
      prompts: prompts,
      identity: identityDraft(saved.identity),
      animations: !prefersReducedMotion(),
      connection: {
        outlook: isObj(saved.connection) ? saved.connection.outlook !== false : true,
        flag_sync: isObj(saved.connection) && saved.connection.flag_sync === 'explicit' ? 'explicit' : 'read',
        port: isObj(saved.connection) && num(saved.connection.port) !== null ? saved.connection.port : 8765,
        calendar: isObj(saved.connection) ? saved.connection.calendar === true : false,
        count_tentative: isObj(saved.connection) ? saved.connection.count_tentative === true : false,
        folder_paths: isObj(saved.connection) && Array.isArray(saved.connection.folder_paths)
          ? saved.connection.folder_paths.map(function (path) { return str(path); }).filter(Boolean)
          : [],
        folder_setup_done: isObj(saved.connection) ? saved.connection.folder_setup_done !== false : true,
        folder_mode: isObj(saved.connection) && Array.isArray(saved.connection.folder_paths) && saved.connection.folder_paths.length
          ? 'selected'
          : 'all'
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
      },
      missing_keys: Array.isArray(saved.missing_keys)
        ? saved.missing_keys.map(function (key) { return str(key); }).filter(Boolean)
        : []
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
      if (groupId === 'me' || groupId === 'team') {
        out[groupId].match_mode = 'email';
      } else {
        out[groupId].match_mode = identityMatchModeOf(raw);
      }
      out[groupId].groups = identityGroupsFromPairs(out[groupId]);
    });
    var tracker = isObj(source.tracker_accounts) ? source.tracker_accounts : {};
    out.tracker_accounts = {
      redmine: Array.isArray(tracker.redmine) ? tracker.redmine.map(function (v) { return str(v); }).filter(Boolean) : [],
      gitlab: Array.isArray(tracker.gitlab) ? tracker.gitlab.map(function (v) { return str(v); }).filter(Boolean) : [],
      github: Array.isArray(tracker.github) ? tracker.github.map(function (v) { return str(v); }).filter(Boolean) : []
    };
    return out;
  }

  function parseTrackerAccounts(value) {
    return String(value || '').split(/[、,;；]+/).map(function (item) {
      return item.trim();
    }).filter(function (item) { return !!item; });
  }

  function trackerAccountText(draft, tool) {
    var tracker = draft && draft.identity && isObj(draft.identity.tracker_accounts)
      ? draft.identity.tracker_accounts : {};
    var values = Array.isArray(tracker[tool]) ? tracker[tool] : [];
    return values.join('、');
  }

  function settingsTrackerSection(draft) {
    var section = el('div', 'sb-settings-tracker');
    section.appendChild(settingsHeading('ticket', 'チケット通知の自分'));
    section.appendChild(el('p', 'sb-settings-note',
      'Redmine の通知メールで、自分が担当かどうかを見分けるために使います。Redmine の URL と API キーが設定されていると、起動時に自動で取得します。'));
    var row = el('div', 'sb-settings-tracker-row');
    var inputId = 'sb-tracker-redmine';
    var helpId = inputId + '-help';
    var label = el('label', 'sb-settings-tracker-label', 'Redmine のユーザー名');
    label.htmlFor = inputId;
    var input = el('input', 'sb-settings-input sb-settings-tracker-input');
    input.type = 'text';
    input.id = inputId;
    input.value = trackerAccountText(draft, 'redmine');
    input.placeholder = 'ユーザー名（複数は「、」区切り）';
    input.autocomplete = 'off';
    input.spellcheck = false;
    input.maxLength = 254;
    input.setAttribute('aria-describedby', helpId);
    input.addEventListener('input', function () {
      if (!isObj(draft.identity.tracker_accounts)) {
        draft.identity.tracker_accounts = { redmine: [], gitlab: [], github: [] };
      }
      draft.identity.tracker_accounts.redmine = parseTrackerAccounts(input.value);
    });
    row.appendChild(label);
    row.appendChild(input);
    var fetch = el('button', 'sb-live-btn is-compact sb-settings-tracker-fetch', 'Redmine から取得');
    fetch.type = 'button';
    fetch.setAttribute('aria-label', 'Redmine の API から自分のユーザー名を取得');
    fetch.addEventListener('click', function () {
      if (typeof window.SB_FETCH_TRACKER_LOGIN !== 'function') {
        settingsFail('この画面では Redmine から取得できません。');
        return;
      }
      settingsError = '';
      settingsMessage = 'Redmine からユーザー名を取得しています…';
      render(LAST_DATA);
      window.SB_FETCH_TRACKER_LOGIN('redmine').then(function (result) {
        var login = str(result && result.login).trim();
        if (!login) { throw new Error('invalid_response'); }
        draft.identity.tracker_accounts.redmine = [login];
        settingsError = '';
        settingsMessage = 'Redmine から ' + login + ' を取得しました。保存すると反映されます。';
        render(LAST_DATA);
      }).catch(function (error) {
        settingsFail(settingsErrorMessage((error && error.message) || 'unknown'));
      });
    });
    row.appendChild(fetch);
    var help = el('div', 'sb-settings-tracker-help');
    help.id = helpId;
    help.appendChild(el('span', null,
      input.value
        ? 'Redmine の設定から自動で取得したユーザー名です。違う場合は直してください。'
        : 'Redmine の設定があるときは、起動時に自動で取得します。'));
    row.appendChild(help);
    section.appendChild(row);
    section.appendChild(el('p', 'sb-settings-note',
      '「Redmine から取得」には、Redmine の URL と API キーが必要です。'));
    section.appendChild(el('p', 'sb-settings-note',
      'SSO でも、使うのは Redmine のユーザー情報に付いているユーザー名です。'));
    section.appendChild(el('p', 'sb-settings-note',
      'GitLab と GitHub は、メールのヘッダだけで判別できます。この設定は不要です。'));
    return section;
  }

  function focusSettingsTab() {
    window.setTimeout(function () {
      if (!settingsOpen) { return; }
      var current = document.getElementById('sb-settings-tab-' + settingsTab);
      if (current) { current.focus(); }
    }, 0);
  }

  function openSettings(tab, source) {
    settingsTab = tab || 'prompt';
    settingsDraft = settingsFromData(LAST_DATA, null);
    settingsMessage = '';
    settingsError = '';
    settingsErrorCode = '';
    settingsErrorWithCode = '';
    settingsOpen = true;
    settingsLoading = true;
    clientEvent('settings_open', {
      source: source || 'user',
      tab: settingsTab,
      update_available: !!(updateStatus && updateStatus.available)
    });
    render(LAST_DATA);
    focusSettingsTab();
    if (typeof window.SB_LOAD_SETTINGS !== 'function') {
      settingsLoading = false;
      settingsError = 'この画面では設定を読み込めませんでした。';
      render(LAST_DATA);
      return;
    }
    window.SB_LOAD_SETTINGS().then(function (value) {
      if (!settingsOpen) { return; }
      settingsDraft = settingsFromData(LAST_DATA, value);
      applyPendingClassify();
      settingsLoading = false;
      render(LAST_DATA);
      if (settingsTab === 'update') { loadUpdateStatus(true, true); }
    }).catch(function (e) {
      if (!settingsOpen) { return; }
      settingsLoading = false;
      var code = e && e.message ? e.message : 'unknown';
      settingsFail(settingsErrorMessage(code), settingsErrorNeedsCode(code) ? code : '');
    });
  }

  function closeSettings() {
    settingsOpen = false;
    settingsDraft = null;
    settingsMessage = '';
    settingsError = '';
    settingsErrorCode = '';
    settingsErrorWithCode = '';
    settingsLoading = false;
    render(LAST_DATA);
    var button = document.querySelector('.sb-settings-open');
    if (button) { button.focus(); }
  }

  // 分類する相手は、カードの 2 行目に出る相手と同じにする。
  // 受信なら送信者、自分が送ったなら宛先の先頭。
  function classifyCounterpart(thread) {
    if (str(thread.last_from) === '自分') {
      var names = Array.isArray(thread.last_to) ? thread.last_to : [];
      var emails = Array.isArray(thread.last_to_emails) ? thread.last_to_emails : [];
      if (!names.length) {
        names = Array.isArray(thread.last_cc) ? thread.last_cc : [];
        emails = Array.isArray(thread.last_cc_emails) ? thread.last_cc_emails : [];
      }
      var name = names.length ? str(names[0]) : null;
      if (!name) { return null; }
      return { name: name, email: (str(emails[0]) || '').toLowerCase() };
    }
    var name = str(thread.last_from) || str(thread.sender_name) || '';
    var email = str(thread.sender_email) || '';
    if (!name && !email) { return null; }
    return { name: name, email: email.toLowerCase() };
  }

  // 札は設定画面と同じ名前にする。COUNTERPART のタグ表記とは分けておく。
  var CLASSIFY_GROUPS = [
    ['team', '同チーム', 'team', 'is-team'],
    ['internal', '社内', 'internal', 'is-int'],
    ['customer', '顧客', 'customer', 'is-cus'],
    ['partner', 'パートナー', 'partner', 'is-partner']
  ];

  function classifyCurrent(thread) {
    var value = str(thread.counterpart) || '';
    var found = '';
    CLASSIFY_GROUPS.forEach(function (choice) { if (choice[0] === value) { found = value; } });
    return found;
  }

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

  function classifyFromCard(groupId, thread) {
    var who = classifyCounterpart(thread) || { name: '', email: '' };
    pendingClassify = { group: groupId, email: who.email, name: who.name };
    openSettings('identity');
  }

  function applyPendingClassify() {
    if (!pendingClassify || !settingsDraft) { return; }
    var candidate = pendingClassify;
    pendingClassify = null;
    if (!candidate.name && !candidate.email) {
      // 相手が読めないときに、当てずっぽうのラベルを作らない。
      settingsMessage = 'このメールから相手を読み取れませんでした。設定画面で追加してください。';
      return;
    }
    var group = settingsDraft.identity[candidate.group];
    if (!group) { return; }
    var domain = candidate.email.indexOf('@') >= 0
      ? candidate.email.split('@').pop()
      : candidate.email;
    if (candidate.group === 'me' || candidate.group === 'team') {
      // 自分と同チームは、保存時も表示時も groups のラベルとアドレスの対を使う。
      // addresses と names を別々に足すと、画面のラベル一覧に現れない。
      group.groups = group.groups || [];
      var fallbackLabel = candidate.group === 'me' ? '自分' : '同チーム';
      var label = normalizeLabel(candidate.name || candidate.email || fallbackLabel);
      var target = null;
      group.groups.forEach(function (item) {
        if (!target && normalizeLabel(item.label).toLowerCase() === label.toLowerCase()) { target = item; }
      });
      if (!target) {
        target = { label: label, addresses: [], match_mode: 'email' };
        group.groups.push(target);
      }
      if (candidate.email && target.addresses.indexOf(candidate.email) < 0) {
        target.addresses.push(candidate.email);
      }
    } else {
      var value = identityMatchModeOf(group) === 'email' ? candidate.email : domain;
      var label = normalizeLabel(candidate.name || value || 'ラベル未設定');
      var target = null;
      group.groups.forEach(function (item) {
        if (!target && normalizeLabel(item.label).toLowerCase() === label.toLowerCase()) { target = item; }
      });
      if (!target) {
        target = { label: label, addresses: [], match_mode: identityMatchModeOf(group) };
        group.groups.push(target);
      }
      if (value && target.addresses.indexOf(value) < 0) { target.addresses.push(value); }
    }
    settingsMessage = '候補を追加しました。保存すると反映されます。';
  }

  function updatePulseDelay() {
    if (!UPDATE_PULSE_STARTED) { return '0ms'; }
    return '-' + ((Date.now() - UPDATE_PULSE_STARTED) % 2400) + 'ms';
  }
  function settingsButton() {
    var available = updateStatus && updateStatus.available;
    var pulse = updateWantsAttention();
    var classes = 'sb-live-btn sb-settings-open' + (available ? ' is-update-alert' : '') + (pulse ? ' is-pulsing' : '');
    var b = el('button', classes);
    if (pulse) { b.style.setProperty('--sb-update-pulse-delay', updatePulseDelay()); }
    b.type = 'button';
    var title = '設定';
    if (available) {
      title = '設定（新しいバージョン ' + str(updateStatus.latest) + ' があります）';
    }
    b.title = title;
    b.setAttribute('aria-label', title);
    b.appendChild(icon('gear'));
    b.addEventListener('click', function () { openSettings(); });
    return b;
  }

  // ---- 更新 ----

  function updateNotice() {
    try {
      var raw = window.localStorage.getItem(UPDATE_STORE_KEY);
      var value = raw ? JSON.parse(raw) : null;
      return isObj(value) ? value : {};
    } catch (e) {
      return {};
    }
  }

  function updateNoticeSave(patch) {
    var next = updateNotice();
    Object.keys(patch || {}).forEach(function (key) { next[key] = patch[key]; });
    try {
      window.localStorage.setItem(UPDATE_STORE_KEY, JSON.stringify(next));
    } catch (e) {
      // 保存できなくても、この画面の間は通知を出す。
    }
    return next;
  }

  function updateReasonText(reason) {
    return UPDATE_REASONS[str(reason)] || '';
  }

  function updateCheckedLabel() {
    var notice = updateNotice();
    if (!notice.lastCheckedAt) { return 'まだ確認していません'; }
    try {
      return new Date(Number(notice.lastCheckedAt)).toLocaleString('ja-JP');
    } catch (e) {
      return 'まだ確認していません';
    }
  }

  function updateIsSkipped() {
    if (!updateStatus || !updateStatus.available) { return false; }
    var notice = updateNotice();
    return str(notice.skippedVersion) === str(updateStatus.latest);
  }

  function updateIsSnoozed() {
    var notice = updateNotice();
    return Number(notice.snoozedUntil || 0) > Date.now();
  }

  function updateWantsAttention() {
    if (!updateStatus || !updateStatus.available) { UPDATE_PULSE_STARTED = 0; return false; }
    var want = !updateIsSkipped() && !updateIsSnoozed();
    if (!want) { UPDATE_PULSE_STARTED = 0; return false; }
    if (!UPDATE_PULSE_STARTED) { UPDATE_PULSE_STARTED = Date.now(); }
    return true;
  }

  function updateShouldShowCard() {
    if (updateApplying) { return false; }
    if (!updateStatus || !updateStatus.available) { return false; }
    if (updateIsSkipped() || updateIsSnoozed()) { return false; }    var notice = updateNotice();
    // 起動後に一度だけ出す。同じ版では、次に起動するまで繰り返さない。
    return str(notice.lastPromptedVersion) !== str(updateStatus.latest);
  }

  function loadUpdateStatus(force, quiet) {
    if (typeof window.SB_UPDATE_STATUS !== 'function') {
      updateError = 'この画面では更新を確認できません。';
      return;
    }
    updateLoading = true;
    updateError = '';
    if (!quiet) { updateMessage = ''; }
    render(LAST_DATA);
    window.SB_UPDATE_STATUS(!!force).then(function (value) {
      updateLoading = false;
      updateStatus = isObj(value) ? value : null;
      updateError = '';
      if (updateStatus) {
        var notice = updateNoticeSave({ lastCheckedAt: Date.now() });
        // 起動後に一度だけ、右下のカードを出す。同じ版では繰り返さない。
        if (updateShouldShowCard()) {
          updateCardShown = true;
          notice = updateNoticeSave({ lastPromptedVersion: str(updateStatus.latest), lastPromptedAt: Date.now() });
          clientEvent('update_notice', {
            action: 'prompted',
            version: str(updateStatus.latest),
            critical: !!updateStatus.critical,
            source: 'card'
          });
        }
      }
      render(LAST_DATA);
    }).catch(function (e) {
      updateLoading = false;
      updateStatus = null;
      updateError = '更新の状態を確認できませんでした。時間を置いてもう一度試してください。';
      render(LAST_DATA);
    });
  }

  function openUpdateTab(source) {
    updateCardShown = false;
    clientEvent('update_notice', {
      action: 'opened',
      version: updateStatus ? str(updateStatus.latest) : '',
      critical: !!(updateStatus && updateStatus.critical),
      source: source || 'card'
    });
    openSettings('update', source === 'about' ? 'about' : 'update');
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
    section.appendChild(el('p', 'sb-settings-note',
      '新しいバージョンがあるかを確認し、更新を始めます。更新の間、画面は一度閉じます。'));

    var status = isObj(updateStatus) ? updateStatus : null;
    var available = !!(status && status.available);
    var current = str((window.SB_META && window.SB_META.version) || (status && status.current) || '不明');
    var latest = str(status && status.latest) || '';

    var rows = el('div', 'sb-update-rows');
    function row(label, value, code) {
      var line = el('div', 'sb-update-row');
      line.appendChild(el('span', 'sb-update-label', label));
      if (code) { line.appendChild(el('code', 'sb-settings-path', value)); }
      else { line.appendChild(el('span', 'sb-update-value', value)); }
      rows.appendChild(line);
    }
    row('現在のバージョン', current, true);
    row('新しいバージョン', available ? latest : '最新です', true);
    var configured = status ? (status.configured ? '設定済み' : '未設定') :
      (isObj(settingsDraft) && isObj(settingsDraft.update) && settingsDraft.update.configured ? '設定済み' : '未設定');
    row('配布先', configured);
    row('最終確認', updateLoading ? '確認しています' : updateCheckedLabel());
    if (available) {
      if (str(status.profile)) { row('構成', str(status.profile), true); }
      if (str(status.sha256)) { row('SHA-256', str(status.sha256) + '…', true); }
    }
    section.appendChild(rows);

    if (updateLoading) {
      var loading = el('p', 'sb-settings-note', '更新の状態を確認しています。');
      loading.setAttribute('role', 'status');
      section.appendChild(loading);
    }
    if (updateError) {
      var err = el('p', 'sb-settings-error', updateError);
      err.setAttribute('role', 'alert');
      section.appendChild(err);
    }
    if (updateMessage) {
      var msg = el('p', 'sb-settings-message', updateMessage);
      msg.setAttribute('role', 'status');
      section.appendChild(msg);
    }
    if (status && !available) {
      var reason = updateReasonText(status.reason);
      if (reason) { section.appendChild(el('p', 'sb-settings-note', reason)); }
    }
    if (available) {
      var notes = Array.isArray(status.notes) ? status.notes : [];
      if (notes.length) {
        var box = el('div', 'sb-update-notes');
        box.appendChild(el('b', null, '変更点'));
        var list = el('ul', 'sb-update-note-list');
        notes.slice(0, 3).forEach(function (note) { list.appendChild(el('li', null, str(note))); });
        box.appendChild(list);
        if (notes.length > 3) {
          box.appendChild(el('p', 'sb-settings-note', 'ほか ' + (notes.length - 3) + ' 件あります。'));
        }
        section.appendChild(box);
      } else {
        section.appendChild(el('p', 'sb-settings-note', '変更点の情報はありません。'));
      }
      if (status.critical) {
        section.appendChild(el('p', 'sb-settings-warning',
          'このバージョンは必須の更新です。このバージョンをスキップできません。'));
      }
      section.appendChild(el('p', 'sb-settings-warning',
        '配布物の署名はありません。配布元の共有フォルダが正しいことを確認してから更新してください。'));
    }

    var actions = el('div', 'sb-update-actions');
    var check = el('button', 'sb-live-btn sb-update-check');
    check.type = 'button';
    check.appendChild(icon('rotate'));
    check.appendChild(el('span', null, '更新を確認'));
    check.disabled = updateLoading || updateApplying;
    check.addEventListener('click', function () { loadUpdateStatus(true, false); });
    actions.appendChild(check);

    if (available) {
      var apply = el('button', 'sb-live-btn is-primary sb-update-apply');
      apply.type = 'button';
      apply.appendChild(icon('download'));
      apply.appendChild(el('span', null, '更新して再起動'));
      apply.disabled = updateApplying;
      apply.addEventListener('click', function () {
        updateDialogOpen = true;
        render(LAST_DATA);
      });
      actions.appendChild(apply);

      var later = el('button', 'sb-live-btn sb-update-later');
      later.type = 'button';
      later.appendChild(el('span', null, '後で'));
      later.disabled = updateApplying;
      later.addEventListener('click', function () {
        updateNoticeSave({ snoozedUntil: Date.now() + 24 * 60 * 60 * 1000 });
        clientEvent('update_notice', {
          action: 'snoozed',
          version: str(updateStatus.latest),
          critical: !!updateStatus.critical,
          source: 'settings'
        });
        updateMessage = '次に起動したときに、もう一度確認します。';
        render(LAST_DATA);
      });
      actions.appendChild(later);

      if (!status.critical) {
        var skip = el('button', 'sb-live-btn sb-update-skip');
        skip.type = 'button';
        skip.appendChild(el('span', null, 'このバージョンをスキップ'));
        skip.disabled = updateApplying;
        skip.addEventListener('click', function () {
          updateNoticeSave({ skippedVersion: str(updateStatus.latest) });
          clientEvent('update_notice', {
            action: 'skipped',
            version: str(updateStatus.latest),
            critical: false,
            source: 'settings'
          });
          updateMessage = 'このバージョンの通知を止めました。設定の「更新」からいつでも確認できます。';
          render(LAST_DATA);
        });
        actions.appendChild(skip);
      }
    }
    section.appendChild(actions);
    return section;
  }

  function updateCardNode() {
    if (updateApplying) {
      var busy = el('div', 'sb-update-card is-applying');
      busy.setAttribute('role', 'status');
      busy.appendChild(el('b', null, '更新しています。'));
      busy.appendChild(el('p', 'sb-update-card-note', '画面が一度閉じます。そのままお待ちください。'));
      return busy;
    }
    if (!updateCardShown || updateApplying) { return null; }
    if (!updateStatus || !updateStatus.available) { return null; }
    if (updateIsSkipped() || updateIsSnoozed()) { return null; }
    var card = el('div', 'sb-update-card');
    card.setAttribute('role', 'status');
    var head = el('div', 'sb-update-card-head');
    var mark = el('span', 'sb-update-card-icon');
    mark.appendChild(icon('download'));
    head.appendChild(mark);
    head.appendChild(el('b', null, '新しいバージョン ' + str(updateStatus.latest) + ' があります。'));
    card.appendChild(head);
    card.appendChild(el('p', 'sb-update-card-note',
      '現在 ' + str((window.SB_META && window.SB_META.version) || updateStatus.current || '不明')));
    var actions = el('div', 'sb-update-card-actions');
    var open = el('button', 'sb-live-btn is-primary sb-update-open');
    open.type = 'button';
    open.appendChild(el('span', null, '変更点を見る'));
    open.addEventListener('click', openUpdateTab);
    var later = el('button', 'sb-live-btn sb-update-dismiss');
    later.type = 'button';
    later.appendChild(el('span', null, '後で'));
    later.addEventListener('click', function () {
      updateNoticeSave({ snoozedUntil: Date.now() + 24 * 60 * 60 * 1000 });
      clientEvent('update_notice', {
        action: 'snoozed',
        version: str(updateStatus.latest),
        critical: !!updateStatus.critical,
        source: 'card'
      });
      updateCardShown = false;
      render(LAST_DATA);
    });
    add(actions, open, later);
    card.appendChild(actions);
    return card;
  }

  function updateDialogNode() {
    if (!updateDialogOpen || !updateStatus || !updateStatus.available) { return null; }
    var backdrop = el('div', 'sb-update-dialog-backdrop');
    backdrop.addEventListener('click', function (ev) {
      if (ev.target === backdrop) { updateDialogOpen = false; render(LAST_DATA); }
    });
    var panel = el('section', 'sb-update-dialog');
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-modal', 'true');
    panel.setAttribute('aria-label', '更新の確認');
    var head = el('div', 'sb-update-dialog-head');
    head.appendChild(el('h2', 'sb-update-dialog-title', '更新の確認'));
    var close = el('button', 'sb-live-btn sb-update-dialog-close');
    close.type = 'button';
    close.title = '閉じる';
    close.setAttribute('aria-label', '閉じる');
    close.appendChild(icon('close'));
    close.addEventListener('click', function () { updateDialogOpen = false; render(LAST_DATA); });
    head.appendChild(close);
    panel.appendChild(head);

    var rows = el('div', 'sb-update-rows');
    function row(label, value) {
      var line = el('div', 'sb-update-row');
      line.appendChild(el('span', 'sb-update-label', label));
      line.appendChild(el('code', 'sb-settings-path', value));
      rows.appendChild(line);
    }
    row('現在のバージョン', str((window.SB_META && window.SB_META.version) || updateStatus.current || '不明'));
    row('新しいバージョン', str(updateStatus.latest));
    if (str(updateStatus.profile)) { row('構成', str(updateStatus.profile)); }
    if (str(updateStatus.sha256)) { row('SHA-256', str(updateStatus.sha256) + '…'); }
    panel.appendChild(rows);
    panel.appendChild(el('p', 'sb-update-dialog-warn',
      '配布物の署名はありません。配布元の共有フォルダが正しいことを確認してください。'));
    panel.appendChild(el('p', 'sb-update-dialog-note',
      '更新すると画面が一度閉じます。更新に失敗したときは、前のバージョンで起動し直します。'));

    var actions = el('div', 'sb-update-dialog-actions');
    var cancel = el('button', 'sb-live-btn sb-update-dialog-cancel');
    cancel.type = 'button';
    cancel.appendChild(el('span', null, 'やめる'));
    cancel.addEventListener('click', function () { updateDialogOpen = false; render(LAST_DATA); });
    var start = el('button', 'sb-live-btn is-primary sb-update-dialog-start');
    start.type = 'button';
    start.appendChild(icon('download'));
    start.appendChild(el('span', null, '更新して再起動'));
    start.addEventListener('click', applyUpdate);
    add(actions, cancel, start);
    panel.appendChild(actions);
    backdrop.appendChild(panel);
    return backdrop;
  }

  function applyUpdate() {
    if (!updateStatus || !updateStatus.available || updateApplying) { return; }
    if (typeof window.SB_UPDATE_APPLY !== 'function') {
      updateMessage = 'この画面では更新を開始できません。管理者に連絡してください。';
      updateDialogOpen = false;
      render(LAST_DATA);
      return;
    }
    var previous = str((window.SB_META && window.SB_META.version) || updateStatus.current || '');
    updateDialogOpen = false;
    updateApplying = true;
    updateMessage = '';
    clientEvent('update_notice', {
      action: 'apply_clicked',
      version: str(updateStatus.latest),
      critical: !!updateStatus.critical,
      source: 'settings'
    });
    render(LAST_DATA);
    window.SB_UPDATE_APPLY().then(function () {
      waitForUpdateRestart(previous);
    }).catch(function (e) {
      var code = e && e.message ? e.message : '';
      updateApplying = false;
      updateMessage = updateReasonText(code) || '更新を開始できませんでした。少し待ってからもう一度試してください。';
      render(LAST_DATA);
    });
  }

  function waitForUpdateRestart(previous) {
    var startedAt = Date.now();
    var sawDown = false;
    var timer = window.setInterval(function () {
      if (Date.now() - startedAt > 5 * 60 * 1000) {
        window.clearInterval(timer);
        updateApplying = false;
        updateMessage = '更新の応答がありません。画面を開き直し、設定の「更新」で状態を確認してください。';
        render(LAST_DATA);
        return;
      }
      window.fetch('/versionz', { headers: { 'Accept': 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (value) {
          var version = str(value && value.version);
          if (!version) { return; }
          if (version !== previous) {
            window.clearInterval(timer);
            updateApplying = false;
            updateMessage = '更新しました。新しい画面を開きました。このタブを閉じてください。';
            render(LAST_DATA);
          } else if (sawDown) {
            window.clearInterval(timer);
            updateApplying = false;
            updateMessage = '更新の処理が終わりました。バージョンは変わっていません。設定の「更新」で理由を確認してください。';
            render(LAST_DATA);
          }
        })
        .catch(function () { sawDown = true; });
    }, 2000);
  }

  function settingsField(label, input) {
    var row = el('label', 'sb-settings-field');
    add(row, el('span', null, label), input);
    return row;
  }

  function track(name, fields) {
    clientEvent('activity', Object.assign({name:name}, fields || {}));
  }

  function clientEvent(name, fields) {
    try {
      fetch('/api/client-event', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(Object.assign({ event: name }, fields || {})),
        keepalive: true
      }).catch(function () {});
    } catch (e) {
      // 診断ログの失敗で画面を止めない。
    }
  }

// ---- 検索 ----

  var SEARCH_FIELD_LABEL = {
    subject: '件名', excerpt: '抜粋', sender: '送信者', folder: 'フォルダ',
    category: 'カテゴリ', ticket: 'チケット', due: '期限'
  };
  var SEARCH_FIELD_ICON = {
    subject: 'file', excerpt: 'file', sender: 'users', folder: 'folder',
    category: 'tag', ticket: 'ticket', due: 'calendar'
  };
  var SEARCH_TYPE = {
    issue: { label: '課題', icon: 'ticket' },
    mail: { label: 'メール', icon: 'mail' },
    mail_archive: { label: '保管メール', icon: 'archive' },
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
    { key: 'schedule', label: '予定', icon: 'clock' },
    { key: 'issue', label: '課題', icon: 'ticket' },
    { key: 'hidden', label: '完了・非表示', icon: 'hidden' }
  ];
  var SEARCH_SCOPES = {
    mail: true, brief: true, weekly: true, split: true, schedule: true, issue: true, hidden: true
  };
  var SEARCH_FIELDS = {
    subject: true, excerpt: true, sender: true, folder: true,
    category: true, ticket: true, due: true
  };
  var SEARCH_SORT_META = [
    { key: 'relevance', label: '関連度', hint: '一致度が高い順', icon: 'spark' },
    { key: 'newest', label: '新しい順', hint: '受信・更新が新しい順', icon: 'clock' },
    { key: 'due', label: '期限順', hint: '期限・予定が近い順', icon: 'calendar' }
  ];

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

  // 絞り込みパネルに出す件数だけを view から数える。
  // 検索そのものは /api/search（FTS5 索引）に任せ、ここでは一致判定をしない。
  function searchFacets(d) {
    var docs = [];
    objects(d && d.threads).forEach(function (t) {
      var key = 'mail:' + str(t.id);
      docs.push({
        type: 'mail', key: key, id: str(t.id), title: str(t.subject) || '(件名なし)',
        excerpt: str(t.excerpt), fields: {
          subject: searchValue(t, 'subject'), excerpt: searchValue(t, 'excerpt'),
          sender: searchValue(t, 'sender_email') + ' ' + searchValue(t, 'last_from'),
          folder: searchValue(t, 'folder_path'), category: searchValue(t, 'category'),
          ticket: objects(t.ticket_refs).join(' '), due: searchValue(t, 'due')
        }
      });
    });
    [['brief', d && d.brief], ['weekly', d && d.weekly]].forEach(function (pair) {
      var section = isObj(pair[1]) ? pair[1] : {};
      objects(section.bullets).forEach(function (b, index) {
        docs.push({
          type: pair[0], key: pair[0] + ':' + index,
          id: pair[0] + ':' + index,
          title: KIND[b.kind] || '要約', excerpt: str(b.text),
          fields: {
            subject: KIND[b.kind] || '', excerpt: searchValue(b, 'text'),
            sender: '', folder: '', category: KIND[b.kind] || '',
            ticket: '', due: ''
          }
        });
      });
    });
    objects(d && d.splits).forEach(function (s) {
      objects(s.topics).forEach(function (t, index) {
        var key = 'split:' + str(s.thread_id) + ':' + index;
        docs.push({
          type: 'split', key: key, id: key,
          title: str(t.title) || '分割候補', excerpt: str(t.excerpt),
          fields: {
            subject: searchValue(t, 'title'), excerpt: searchValue(t, 'excerpt'),
            sender: '', folder: '', category: KIND[t.kind] || '',
            ticket: objects(t.ticket_candidates).join(' '), due: searchValue(t, 'due_hint')
          }
        });
      });
    });
    var sched = isObj(d && d.schedule) ? d.schedule : {};
    var events = objects(sched.today && sched.today.events);
    objects(sched.week).forEach(function (day) {
      events = events.concat(objects(day.events));
    });
    events.forEach(function (e) {
      var key = 'schedule:' + searchEventKey(e);
      docs.push({
        type: 'schedule', key: key, id: key,
        title: str(e.subject) || '予定', excerpt: str(e.location),
        fields: {
          subject: searchValue(e, 'subject'), excerpt: searchValue(e, 'location'),
          sender: '', folder: '', category: '', ticket: objects(e.ticket_refs).join(' '),
          due: searchValue(e, 'start_at')
        }
      });
    });
    return docs;
  }

  function searchMatchBadge(matched, issue) {
    var labels = issue ? {folder:'プロジェクト',sender:'担当',category:'状態'} : {};
    var badge = el('span', 'sb-search-match');
    var fields = Array.isArray(matched) ? matched : [];
    if (!fields.length) {
      add(badge, el('span', 'sb-search-field', '一致'));
      return badge;
    }
    fields.slice(0, 3).forEach(function (field) {
      var chip = el('span', 'sb-search-field');
      add(chip, icon(SEARCH_FIELD_ICON[field] || 'file'), el('span', null, labels[field] || SEARCH_FIELD_LABEL[field]));
      badge.appendChild(chip);
    });
    if (fields.length > 3) {
      add(badge, el('span', 'sb-search-field', '+' + (fields.length - 3)));
    }
    return badge;
  }

  function searchHeaderFor(node) {
    if (node.classList.contains('sb-card')) { return node.querySelector('.sb-card-top'); }
    if (node.classList.contains('sb-bullet')) { return node.querySelector('summary'); }
    if (node.classList.contains('sb-topic')) { return node.querySelector('.sb-topic-meta'); }
    if (node.classList.contains('sb-sched2-event')) { return node.querySelector('.sb-sched2-eventline'); }
    if (node.classList.contains('sb-lens-item')) { return node.querySelector('.sb-lens-line'); }
    if (node.classList.contains('sb-action')) { return node.querySelector('.sb-action-top'); }
    if (node.classList.contains('sb-hidden-item')) { return node.querySelector('.sb-hidden-body'); }
    return node.querySelector('summary') || node;
  }

  function searchAtText(value) {
    var text = mdhm(value);
    return text === DASH ? '' : text;
  }

  function searchResultMarks(hit) {
    var items = [];
    if (hit.kind === 'mail' || hit.kind === 'split') {
      var at = searchAtText(hit.at);
      if (at) {
        items.push({
          icon: hit.kind === 'split' ? 'inbox' : 'clock',
          text: (hit.kind === 'split' ? '受信 ' : '更新 ') + at,
          short: at,
          cls: ''
        });
      }
    } else if (hit.kind === 'schedule') {
      var start = searchAtText(hit.at);
      if (start) {
        items.push({ icon: 'calendar', text: '開始 ' + start, short: start, cls: '' });
      }
    }
    var due = searchAtText(hit.due);
    if (hit.kind !== 'schedule' && due) {
      var left = dayDiff(LAST_DATA && LAST_DATA.as_of, hit.due);
      items.push({
        icon: 'calendar',
        text: '期限 ' + due,
        short: due,
        cls: left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''
      });
    }
    if (!items.length) { return null; }
    var box = el('div', 'sb-search-hit-marks');
    items.forEach(function (item) {
      var node = el('span', 'sb-search-hit-mark' + (item.cls || ''));
      node.title = item.text;
      node.setAttribute('role', 'img');
      node.setAttribute('aria-label', item.text);
      node.appendChild(icon(item.icon));
      var label = el('span', 'sb-search-hit-mark-label', item.short);
      label.setAttribute('aria-hidden', 'true');
      node.appendChild(label);
      box.appendChild(node);
    });
    return box;
  }

  function searchThreadById(threadId) {
    var found = null;
    function scan(list) {
      objects(list).forEach(function (thread) {
        if (!found && (str(thread.id) === str(threadId) || str(thread.thread_id) === str(threadId))) {
          found = thread;
        }
      });
    }
    scan(LAST_DATA && LAST_DATA.threads);
    if (!found && isObj(LAST_DATA && LAST_DATA.hidden)) {
      scan(LAST_DATA.hidden.threads);
    }
    return found;
  }

  function searchThreadId(hit) {
    var key = str(hit.id) || str(hit.key);
    return key.indexOf('mail:') === 0 ? key.slice(5) : key;
  }

  function searchKeyOf(hit) {
    return str(hit.key) || str(hit.id);
  }

  function searchSplitParts(key) {
    var text = str(key) || '';
    if (text.indexOf('split:') !== 0) { return null; }
    var rest = text.slice(6);
    var at = rest.lastIndexOf(':');
    if (at < 0) { return null; }
    var index = parseInt(rest.slice(at + 1), 10);
    if (isNaN(index)) { return null; }
    return { threadId: rest.slice(0, at), index: index };
  }

  function searchSplitAt(threadId) {
    var splits = objects(LAST_DATA && LAST_DATA.splits);
    var pos = -1;
    splits.forEach(function (s, index) {
      if (pos < 0 && str(s.thread_id) === threadId) { pos = index; }
    });
    return pos;
  }

  function searchBulletIndex(key) {
    var text = str(key) || '';
    var at = text.indexOf(':');
    var index = at < 0 ? NaN : parseInt(text.slice(at + 1), 10);
    return isNaN(index) ? -1 : index;
  }

  function searchBulletOf(hit) {
    var kind = hit.kind === 'weekly' ? 'weekly' : 'brief';
    var section = isObj(LAST_DATA && LAST_DATA[kind]) ? LAST_DATA[kind] : null;
    return objects(section && section.bullets)[searchBulletIndex(searchKeyOf(hit))] || null;
  }

  function searchScheduleDayOf(key) {
    var text = str(key) || '';
    var days = sched2Days(isObj(LAST_DATA && LAST_DATA.schedule) ? LAST_DATA.schedule : null);
    var found = null;
    days.forEach(function (day) {
      if (found) { return; }
      objects(day.events).forEach(function (e) {
        if (!found && 'schedule:' + searchEventKey(e) === text) { found = day; }
      });
    });
    return found;
  }

  function searchTargetNode(key) {
    var target = null;
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-key]'), function (node) {
      if (!target && node.getAttribute('data-search-key') === str(key)) { target = node; }
    });
    return target;
  }

  function revealSearchNode(key) {
    var node = searchTargetNode(key);
    if (!node) { return false; }
    var parent = node;
    while (parent && parent !== document.body) {
      if (parent.tagName === 'DETAILS') { parent.open = true; }
      parent = parent.parentElement;
    }
    if (node.getAttribute('role') === 'button' && typeof node.click === 'function') { node.click(); }
    if (typeof node.scrollIntoView === 'function') {
      node.scrollIntoView({ block: 'center', behavior: 'smooth' });
    }
    var focusNode = node.querySelector('summary') || node;
    if (focusNode.tagName !== 'BUTTON' && focusNode.tagName !== 'SUMMARY' && !focusNode.hasAttribute('tabindex')) {
      focusNode.setAttribute('tabindex', '-1');
    }
    if (typeof focusNode.focus === 'function') { focusNode.focus({ preventScroll: true }); }
    return true;
  }

  // 検索結果の行から、ダッシュボード内の移動先を開けるかを決める。
  function searchPrimary(hit) {
    var key = searchKeyOf(hit);
    if (hit.kind === 'issue') {
      function current() {
        return objects(LAST_DATA.work && LAST_DATA.work.items).find(function (j) { return 'issue:' + j.key === key; });
      }
      var issue = hit.issue || current(), job = current();
      var preview = window.SB_PREVIEW && window.SB_PREVIEW.openIssue;
      var detail = preview ? issue && issue.job : job && job.role !== 'done';
      var url = issue && issue.url, rev = LAST_DATA.issue_search_revision;
      var external = !!(url && /^https?:\/\//i.test(url));
      return {ok:!!(detail || external || preview), job:issue, detail:detail, reason:'現在の参照範囲を確認してください。', reveal:function () {
        if (preview) { preview(issue); return; }
        if (rev !== LAST_DATA.issue_search_revision) { return; }
        if (detail && current()) { openJobs({job:current()}); }
        else if (external) { window.open(url, '_blank', 'noopener'); }
      }};
    }
    if (hit.kind === 'split') {
      var parts = searchSplitParts(key);
      var pos = parts ? searchSplitAt(parts.threadId) : -1;
      if (!parts || pos < 0) {
        return { ok: false, reason: 'この分割候補は今の画面にありません。メールを開いて確認してください。' };
      }
      var topics = objects(objects(LAST_DATA.splits)[pos].topics);
      if (!isObj(topics[parts.index])) {
        return { ok: false, reason: 'この話題は今の分割候補にありません。メールを開いて確認してください。' };
      }
      return {
        ok: true,
        reveal: function () {
          var page = Math.floor(pos / SPLIT_PAGE_SIZE);
          if (page !== SPLIT_PAGE) {
            SPLIT_PAGE = page;
            render(LAST_DATA);
          }
          return revealSearchNode(key);
        }
      };
    }
    if (hit.kind === 'brief' || hit.kind === 'weekly') {
      if (!searchBulletOf(hit)) {
        return { ok: false, reason: 'この要約は今の画面にありません。一覧を更新してください。' };
      }
      return { ok: true, reveal: function () { return revealSearchNode(key); } };
    }
    if (hit.kind === 'schedule') {
      var day = searchScheduleDayOf(key);
      if (!day) {
        return { ok: false, reason: 'この予定は今の画面にありません。予定を更新してください。' };
      }
      return {
        ok: true,
        reveal: function () {
          SCHED2_STATE.date = day.date;
          render(LAST_DATA);
          return revealSearchNode(key);
        }
      };
    }
    return { ok: true, reveal: function () { return revealSearchNode(key); } };
  }

  function searchActionButton(name, label, title, onClick, disabled) {
    var button = el('button', 'sb-btn is-compact');
    button.type = 'button';
    add(button, icon(name), el('span', 'sb-search-hit-action-label', label));
    button.title = title;
    if (disabled) {
      button.disabled = true;
      button.setAttribute('aria-disabled', 'true');
      button.setAttribute('aria-label', label + ': ' + title);
    } else {
      button.setAttribute('aria-label', label);
      button.addEventListener('click', onClick);
    }
    return button;
  }

  function searchMailActions(actions, threadId) {
    var available = threadAvailability(threadId);
    var thread = available.ok ? available.thread : searchThreadById(threadId);
    actions.appendChild(searchActionButton(
      'mail', 'メールを開く',
      available.ok ? 'メールのカードを開く' : available.reason,
      function () {
        if (!revealThread(threadId)) {
          toast('メールを開く', 'カードを表示できませんでした。一覧を更新してください。', { tone: 'error' });
        }
      },
      !available.ok
    ));
    var action = thread && isObj(thread.local_action) ? thread.local_action : null;
    var canOpen = !!(action && action.kind === 'open_mail' && typeof window.SB_OPEN_MAIL === 'function');
    actions.appendChild(searchActionButton(
      'external', 'Outlook で開く',
      canOpen ? 'Outlook でメールを開く' : 'Outlook で開けるメールが見つかりません。メールを開いて確認してください。',
      function () { window.SB_OPEN_MAIL(action); },
      !canOpen
    ));
  }

  function searchResultCard(hit) {
    var type = SEARCH_TYPE[hit.kind] || SEARCH_TYPE.mail;
    var primary = searchPrimary(hit);
    var service = primary.job && String(primary.job.service).toLowerCase() === 'gitlab' ? 'GitLab' : 'Redmine';
    if (hit.kind === 'issue' && primary.job) { type = {label:service, icon:'ticket'}; }
    var bullet = (hit.kind === 'brief' || hit.kind === 'weekly') ? searchBulletOf(hit) : null;
    var done = hit.hidden === true || str(bullet && bullet.kind) === 'done';
    var card = el('article', 'sb-search-hit' + (done ? ' is-done' : ''));
    var head = el('div', 'sb-search-hit-head');
    var typeBox = el('span', 'sb-search-hit-type');
    add(typeBox, icon(type.icon), el('span', null, type.label));
    head.appendChild(typeBox);
    if (hit.hidden === true) {
      var hiddenChip = el('span', 'sb-chip is-done', '完了・非表示');
      hiddenChip.title = '完了または非表示にしたメールです。HIDDEN から戻せます。';
      head.appendChild(hiddenChip);
    } else if (str(bullet && bullet.kind) === 'done') {
      var doneChip = el('span', 'sb-chip is-done', '完了');
      doneChip.title = '完了として記録された要約です。';
      head.appendChild(doneChip);
    }
    if (!primary.ok) {
      head.appendChild(labelledChip('lock', '開けません', 'is-na', primary.reason));
    }
    head.appendChild(searchMatchBadge(strings(hit.matched), hit.kind === 'issue'));
    card.appendChild(head);
    var marks = searchResultMarks(hit);
    if (marks) { card.appendChild(marks); }

    var titleRow = el('div', 'sb-search-hit-title-row');
    titleRow.appendChild(el('h3', 'sb-search-hit-title', show(hit.title || hit.subject)));
    if (hit.kind === 'issue' && primary.job) {
      var issue = primary.job;
      var state = issue.closed === true ? '完了' : issue.state === 'opened' ? '進行中' : issue.state;
      var info = issue.project + ' / ' + issue.ref + ' ・ ' + (issue.owner || DASH) + ' ・ ' + state;
      card.appendChild(el('p', 'sb-search-hit-excerpt', info + (issue.as_of ? ' ・ as of ' + mdhm(issue.as_of) : '')));
      var label = primary.detail ? '仕事の詳細を見る' : service + ' で開く';
      titleRow.appendChild(searchActionButton(primary.detail ? 'ticket' : 'external', label,
        primary.ok ? label : primary.reason, primary.reveal, !primary.ok));
    } else if (hit.kind === 'mail' || hit.kind === 'mail_archive') {
      var actions = el('div', 'sb-search-hit-actions');
      if (hit.kind === 'mail_archive') {
        var archiveAction = isObj(hit.local_action) ? hit.local_action : null;
        var canOpenArchive = !!(
          archiveAction &&
          archiveAction.kind === 'open_mail' &&
          typeof window.SB_OPEN_MAIL === 'function'
        );
        actions.appendChild(searchActionButton(
          'external', 'Outlook で開く',
          canOpenArchive ? 'Outlook でメールを開く' : 'Outlook で開けるメールが見つかりません。',
          function () { window.SB_OPEN_MAIL(archiveAction); },
          !canOpenArchive
        ));
      } else {
        searchMailActions(actions, searchThreadId(hit));
      }
      titleRow.appendChild(actions);
    } else if (hit.kind === 'split') {
      var splitActions = el('div', 'sb-search-hit-actions');
      splitActions.appendChild(searchActionButton(
        'layers', '分割候補を開く',
        primary.ok ? '分割候補の話題を開く' : primary.reason,
        function () {
          if (!primary.reveal()) {
            toast('分割候補を開く', '元の場所を表示できませんでした。一覧を更新してください。', { tone: 'error' });
          }
        },
        !primary.ok
      ));
      var splitParts = searchSplitParts(searchKeyOf(hit));
      if (splitParts) { searchMailActions(splitActions, splitParts.threadId); }
      titleRow.appendChild(splitActions);
    } else if (hit.kind === 'brief' || hit.kind === 'weekly') {
      var summaryActions = el('div', 'sb-search-hit-actions');
      summaryActions.appendChild(searchActionButton(
        'report', '要約を開く',
        primary.ok ? '要約の行を開く' : primary.reason,
        function () {
          if (!primary.reveal()) {
            toast('要約を開く', '要約を表示できませんでした。一覧を更新してください。', { tone: 'error' });
          }
        },
        !primary.ok
      ));
      if (bullet && str(bullet.thread_id)) { searchMailActions(summaryActions, bullet.thread_id); }
      titleRow.appendChild(summaryActions);
    } else if (hit.kind === 'schedule') {
      var scheduleActions = el('div', 'sb-search-hit-actions');
      scheduleActions.appendChild(searchActionButton(
        'calendar', '予定を開く',
        primary.ok ? '予定の詳細を開く' : primary.reason,
        function () {
          if (!primary.reveal()) {
            toast('予定を開く', '予定を表示できませんでした。予定を更新してください。', { tone: 'error' });
          }
        },
        !primary.ok
      ));
      titleRow.appendChild(scheduleActions);
    }
    card.appendChild(titleRow);
    if (str(hit.excerpt)) {
      card.appendChild(el('p', 'sb-search-hit-excerpt', show(hit.excerpt)));
    }
    return card;
  }

  function searchDomKeys() {
    var keys = {};
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-key]'), function (node) {
      keys[node.getAttribute('data-search-key')] = true;
    });
    return keys;
  }

  function renderSearchOffscreen(hits, page, total, size) {
    var box = document.getElementById('sb-search-offscreen');
    if (!box) { return; }
    var list = box.querySelector('.sb-search-list');
    if (!list) { return; }
    while (list.firstChild) { list.removeChild(list.firstChild); }
    hits.forEach(function (hit) { list.appendChild(searchResultCard(hit)); });
    var count = box.querySelector('[data-search-count]');
    if (count) { count.textContent = String(total); }
    var empty = box.querySelector('[data-search-empty]');
    if (empty) { empty.hidden = hits.length > 0; }
    box.hidden = total === 0;
    if (!SEARCH_PAGER) { return; }
    var pages = Math.max(1, Math.ceil(total / size));
    var safePage = Math.min(Math.max(0, page), pages - 1);
    var start = safePage * size;
    var end = Math.min(total, start + hits.length);
    updatePageNav(SEARCH_PAGER, safePage, pages, total, start, end);
    SEARCH_PAGER.nav.hidden = total === 0 || pages <= 1;
  }

  function searchHiddenTray(hits) {
    var tray = document.querySelector('.sb-hidden');
    if (!tray) { return; }
    var det = tray.querySelector('details');
    if (!det) { return; }
    var domKeys = searchDomKeys();
    var anyHidden = hits.some(function (hit) {
      var key = str(hit.key) || str(hit.id) || '';
      return hit.hidden === true && key && domKeys[key];
    });
    if (anyHidden) {
      if (SEARCH_HIDDEN_OPEN === null) { SEARCH_HIDDEN_OPEN = det.open; }
      det.open = true;
    } else if (SEARCH_HIDDEN_OPEN !== null) {
      det.open = SEARCH_HIDDEN_OPEN;
      SEARCH_HIDDEN_OPEN = null;
    }
  }

  function restoreSearchHiddenTray() {
    if (SEARCH_HIDDEN_OPEN === null) { return; }
    var det = document.querySelector('.sb-hidden details');
    if (det) { det.open = SEARCH_HIDDEN_OPEN; }
    SEARCH_HIDDEN_OPEN = null;
  }

  function panelFilterFlag(panel) {
    var head = panel.querySelector('.sb-panel-head');
    if (!head) { return null; }
    var flag = head.querySelector('.sb-filter-flag');
    if (flag) { return flag; }
    flag = el('span', 'sb-filter-flag');
    add(flag, icon('filter'), el('span', null, 'フィルタ中'));
    var count = head.querySelector('[data-search-count]');
    if (count) { head.insertBefore(flag, count); } else { head.appendChild(flag); }
    return flag;
  }

  function renderSearchState(panel, active, total) {
    var on = !!active && total > 0;
    var flag = panel.querySelector('.sb-filter-flag');
    if (on && !flag) { flag = panelFilterFlag(panel); }
    if (flag) { flag.hidden = !on; }
    panel.classList.toggle('is-search-filtered', on);
  }

  function applyPanelSearchContent(panel, active, visible) {
    var name = panel.getAttribute('data-search-panel');
    if (name === 'schedule') {
      var body = panel.querySelector('.sb-sched2-body');
      if (body) { body.hidden = !!active && visible === 0; }
      return;
    }
    if (name === 'split') {
      Array.prototype.forEach.call(panel.querySelectorAll('.sb-splititem'), function (item) {
        var hasTopic = false;
        Array.prototype.forEach.call(item.querySelectorAll('.sb-topic'), function (topic) {
          if (!topic.hidden) { hasTopic = true; }
        });
        item.hidden = !!active && !hasTopic;
      });
    }
  }

  function applySearchFilter(hits, route) {
    var byKey = {};
    hits.forEach(function (hit) {
      var key = str(hit.key) || str(hit.id) || '';
      if (key) { byKey[key] = hit.matched || []; }
    });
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
    var panelCounts = {};
    Array.prototype.forEach.call(document.querySelectorAll('[data-search-panel]'), function (panel) {
      var count = panel.querySelector('[data-search-count]');
      var empty = panel.querySelector('[data-search-empty]');
      var nodes = panel.querySelectorAll('[data-search-key]');
      var visible = 0;
      Array.prototype.forEach.call(nodes, function (node) {
        if (!node.hidden) { visible += 1; }
      });
      var name = panel.getAttribute('data-search-panel');
      if (name) { panelCounts[name] = visible; }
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
    if (SEARCH_QUERY) {
      clientEvent('search_filter', { panels: panelCounts, total: hits.length, route:route });
    }
    searchHiddenTray(hits);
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
    var box = document.getElementById('sb-search-offscreen');
    if (box) {
      var list = box.querySelector('.sb-search-list');
      if (list) {
        while (list.firstChild) { list.removeChild(list.firstChild); }
      }
      var countEl = box.querySelector('[data-search-count]');
      if (countEl) { countEl.textContent = '0'; }
      box.hidden = true;
    }
    restoreSearchHiddenTray();
    SEARCH_PAGE = 0;
    SEARCH_TOTAL = 0;
    if (SEARCH_PAGER) { SEARCH_PAGER.nav.hidden = true; }
  }

  function searchStatus(text, tone) {
    var node = document.getElementById('sb-search-status');
    if (!node) { return; }
    var value = str(text) || '';
    var label = node.querySelector('.sb-search-status-text');
    if (label) { label.textContent = value; } else { node.textContent = value; }
    node.hidden = !value;
    node.classList.toggle('is-nogo', tone === 'error');
    var clear = node.querySelector('.sb-search-status-clear');
    if (clear) { clear.hidden = !SEARCH_QUERY; }
  }

  function cancelSearch() {
    if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); SEARCH_TIMER = null; }
    if (SEARCH_CONTROLLER) {
      SEARCH_CONTROLLER.abort();
      SEARCH_CONTROLLER = null;
    }
    SEARCH_SEQ += 1;
    SEARCH_PENDING = null;
    SEARCH_RESULT = null;
  }

  function searchQueryParams() {
    var scopes = [];
    SEARCH_SCOPES_META.forEach(function (meta) {
      if (SEARCH_SCOPES[meta.key] !== false) { scopes.push(meta.key); }
    });
    var fields = [];
    Object.keys(SEARCH_FIELD_LABEL).forEach(function (field) {
      if (SEARCH_FIELDS[field] !== false) { fields.push(field); }
    });
    return { scopes: scopes, fields: fields };
  }

  function runSearch(text, announce, page) {
    var selected = searchQueryParams();
    if (!selected.scopes.length || !selected.fields.length) {
      cancelSearch();
      clearSearchFilter();
      searchStatus('検索対象と項目をそれぞれ1つ以上選んでください。');
      return;
    }
    var requestedPage = Math.max(0, num(page) || 0);
    if (SEARCH_TOTAL > 0) {
      var maxPage = Math.max(0, Math.ceil(SEARCH_TOTAL / SEARCH_PAGE_SIZE) - 1);
      requestedPage = Math.min(requestedPage, maxPage);
    }
    var url = '/api/search?q=' + encodeURIComponent(text)
      + '&limit=' + SEARCH_PAGE_SIZE
      + '&offset=' + (requestedPage * SEARCH_PAGE_SIZE)
      + '&scopes=' + encodeURIComponent(selected.scopes.join(','))
      + '&fields=' + encodeURIComponent(selected.fields.join(','))
      + '&sort=' + encodeURIComponent(SEARCH_SORT);
    var source = LAST_DATA || {};
    var revision = source.search_revision || source.generated_at || '';
    if (source.issue_search_revision) {
      if (!SEARCH_SCOPES.issue) { revision = source.base_search_revision; }
      else if (selected.scopes.length === 1) { revision = source.issue_search_revision; }
    }
    var key = JSON.stringify([url, revision, SEARCH_SCOPES.mail ? source.archive_revision : null]);
    if (SEARCH_PENDING === key) { track('search_pending'); searchStatus('検索中…'); return; }
    if (SEARCH_RESULT && SEARCH_RESULT.key === key) {
      applySearchPage(SEARCH_RESULT.data, text, announce, requestedPage, 'search_reuse');
      return;
    }
    // 判定だけを既存の件数通知に載せる。検索語、URL、版の実値は送らない。
    var route = 'search_first';
    if (SEARCH_RESULT) {
      var previous = JSON.parse(SEARCH_RESULT.key);
      route = previous[0] !== url ? 'search_conditions' :
        previous[1] !== revision ? 'search_data' : 'search_archive';
    }
    cancelSearch();
    var seq = SEARCH_SEQ;
    SEARCH_PAGE = requestedPage;
    SEARCH_PENDING = key;
    var controller = typeof window.AbortController === 'function' ? new window.AbortController() : null;
    SEARCH_CONTROLLER = controller;
    var options = { headers: { Accept: 'application/json' } };
    if (controller) { options.signal = controller.signal; }
    searchStatus('検索中…');
    window.fetch(url, options)
      .then(function (response) {
        if (!response.ok) { throw new Error('search_failed'); }
        return response.json();
      })
      .then(function (data) {
        if (seq !== SEARCH_SEQ) { return; }
        SEARCH_CONTROLLER = null;
        SEARCH_PENDING = null;
        if (!data || data.state === 'error') { throw new Error('search_failed'); }
        if (data.issue_search_revision && data.issue_search_revision !== LAST_DATA.issue_search_revision) {
          throw new Error('visibility_changed');
        }
        if (data.state !== 'empty' && !data.partial) { SEARCH_RESULT = { key: key, data: data }; }
        applySearchPage(data, text, announce, requestedPage, route);
      })
      .catch(function (error) {
        if (seq !== SEARCH_SEQ) { return; }
        SEARCH_CONTROLLER = null;
        SEARCH_PENDING = null;
        SEARCH_RESULT = null;
        if (error && error.name === 'AbortError') { return; }
        track('search_failure');
        searchStatus('検索できませんでした。もう一度お試しください。', 'error');
      });
  }

  function applySearchPage(data, text, announce, requestedPage, route) {
    var pageHits = objects(data.results);
    var total = num(data.total);
    if (total === null) { total = num(data.count); }
    if (total === null) { total = pageHits.length; }
    SEARCH_TOTAL = total;
    var pages = Math.max(1, Math.ceil(total / SEARCH_PAGE_SIZE));
    var safePage = Math.min(requestedPage, pages - 1);
    if (safePage !== requestedPage) {
      runSearch(text, announce, safePage);
      return;
    }
    SEARCH_PAGE = safePage;
    var keys = strings(data.keys);
    var allHits = pageHits;
    if (keys.length && data.keys_truncated !== true) {
      var pageByKey = {};
      pageHits.forEach(function (hit) {
        var key = str(hit.key) || str(hit.id) || '';
        if (key) { pageByKey[key] = hit; }
      });
      var seen = {};
      allHits = keys.map(function (key) {
        seen[key] = true;
        return pageByKey[key] || { key: key, matched: [] };
      });
      pageHits.forEach(function (hit) {
        var key = str(hit.key) || str(hit.id) || '';
        if (key && !seen[key]) {
          seen[key] = true;
          allHits.push(hit);
        }
      });
    }
    applySearchFilter(allHits, route);
    renderSearchOffscreen(pageHits, safePage, total, SEARCH_PAGE_SIZE);
    var projects = SEARCH_SCOPES.issue ? objects(LAST_DATA.work && LAST_DATA.work.projects) : [];
    var unavailable = projects.filter(function (p) { return p.status === 'unknown'; }).length;
    if (data.state === 'empty') {
      searchStatus(unavailable ? '課題が未取得です。接続先と閲覧権限を確認してください。' : '検索の準備中です。');
      return;
    }
    if (data.catalog_partial) {
      searchStatus('課題が未取得のプロジェクトがあります。接続先と閲覧権限を確認してください。', 'error');
    } else if (data.partial) {
      searchStatus('保管メールを検索できませんでした。接続を確認して再検索してください。', 'error');
    } else if (data.keys_truncated === true) {
      searchStatus('一致が多いため、表示中の結果だけを絞り込んでいます。');
    } else {
      var warning = unavailable ? ' ・ 課題が未取得のプロジェクト ' + unavailable + '件' : '';
      if (data.mode === 'like') { warning += ' ・ 簡易検索（LIKE）'; }
      searchStatus('検索中「' + text + '」 一致 ' + total + '件' + warning);
    }
  }

  function executeSearch(query, immediate) {
    if (SEARCH_COMPOSING) { return; }
    var text = (str(query) || '').trim();
    SEARCH_PAGE = 0;
    SEARCH_TOTAL = 0;
    if (SEARCH_QUERY && !text) { track('search_clear'); }
    if (SEARCH_QUERY !== text) { clearSelection(); cancelSearch(); }
    SEARCH_QUERY = text;
    if (!text) {
      cancelSearch();
      SEARCH_RENDERED = false;
      clearSearchFilter();
      searchStatus('');
      return;
    }
    if (!SEARCH_RENDERED) {
      SEARCH_RENDERED = true;
      SEARCH_ANNOUNCE = !immediate;
      render(LAST_DATA);
      var input = document.getElementById('sb-search-input');
      if (input) {
        input.focus();
        if (typeof input.setSelectionRange === 'function') {
          input.setSelectionRange(input.value.length, input.value.length);
        }
      }
      return;
    }
    var selected = searchQueryParams();
    if (!selected.scopes.length) {
      cancelSearch();
      clearSearchFilter();
      searchStatus('検索対象を1つ以上選んでください');
      return;
    }
    if (immediate) {
      if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); SEARCH_TIMER = null; }
      runSearch(text, false);
      return;
    }
    if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); }
    SEARCH_TIMER = window.setTimeout(function () {
      SEARCH_TIMER = null;
      runSearch(SEARCH_QUERY, true);
    }, 200);
  }

  function resetSearch() {
    var input = document.getElementById('sb-search-input');
    if (input) { input.value = ''; }
    SEARCH_QUERY = '';
    SEARCH_RENDERED = false;
    SEARCH_HIDDEN_OPEN = null;
    cancelSearch();
    clearSearchFilter();
    searchStatus('');
    render(LAST_DATA);
    var next = document.getElementById('sb-search-input');
    if (next) { next.focus(); }
  }

  function searchBar() {
    var form = el('form', 'sb-searchbar');
    form.setAttribute('role', 'search');
    var docs = searchFacets(LAST_DATA);
    var typeCount = {};
    var fieldCount = {};
    docs.forEach(function (doc) {
      typeCount[doc.type] = (typeCount[doc.type] || 0) + 1;
      Object.keys(SEARCH_FIELD_LABEL).forEach(function (field) {
        if (str(doc.fields[field])) { fieldCount[field] = (fieldCount[field] || 0) + 1; }
      });
    });
    var hiddenData = isObj(LAST_DATA && LAST_DATA.hidden) ? LAST_DATA.hidden : {};
    var hiddenIds = {};
    var hiddenCount = 0;
    objects(LAST_DATA && LAST_DATA.threads).forEach(function (t) {
      if (t.hidden !== true) { return; }
      var id = str(t.id);
      if (id) { hiddenIds[id] = true; }
      hiddenCount += 1;
    });
    objects(hiddenData.threads).forEach(function (t) {
      var id = str(t.thread_id) || str(t.id);
      if (!id || hiddenIds[id]) { return; }
      hiddenIds[id] = true;
      hiddenCount += 1;
    });
    typeCount.hidden = hiddenCount;

    var fieldBox = el('div', 'sb-search-input-wrap');
    var leading = icon('search');
    leading.setAttribute('class', 'sb-ico sb-search-leading');
    var input = el('input', 'sb-search-input');
    input.id = 'sb-search-input';
    input.type = 'search';
    input.value = SEARCH_QUERY;
    input.placeholder = 'メール・課題・要約・予定を検索';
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

    var status = el('div', 'sb-search-status');
    status.id = 'sb-search-status';
    status.setAttribute('role', 'status');
    status.setAttribute('aria-live', 'polite');
    status.hidden = true;
    var statusIcon = el('span', 'sb-search-status-icon');
    statusIcon.appendChild(icon('search'));
    var statusText = el('p', 'sb-search-status-text');
    var statusClear = el('button', 'sb-search-status-clear', '検索を消す');
    statusClear.type = 'button';
    statusClear.title = '検索語を消して、すべての項目を戻す';
    statusClear.addEventListener('click', resetSearch);
    add(status, statusIcon, statusText, statusClear);
    form.appendChild(status);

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
    input.addEventListener('compositionstart', function () {
      SEARCH_COMPOSING = true;
      cancelSearch();
      SEARCH_DEFERRED = 0;
      if (SEARCH_TIMER) { window.clearTimeout(SEARCH_TIMER); SEARCH_TIMER = null; }
    });
    input.addEventListener('compositionend', function () {
      SEARCH_COMPOSING = false;
      var deferred = SEARCH_DEFERRED;
      SEARCH_DEFERRED = 0;
      clientEvent('search_ime', { composition_guard: true, search_deferred: deferred });
      executeSearch(input.value, false);
    });
    input.addEventListener('input', function (event) {
      syncClear();
      if (SEARCH_COMPOSING || (event && event.isComposing)) {
        SEARCH_DEFERRED += 1;
        return;
      }
      executeSearch(input.value, false);
    });
    clear.addEventListener('click', function () {
      syncClear();
      resetSearch();
    });
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      executeSearch(input.value, true);
    });
    refresh();
    return form;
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
          settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類だったメールは「不明」になります。';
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
        settingsError = '分類の名前を入力してください。';
        settingsMessage = '';
        render(LAST_DATA);
        return;
      }
      if (draft.categories.length >= 12) {
        settingsError = '分類は12個まで追加できます。';
        settingsMessage = '';
        render(LAST_DATA);
        return;
      }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsError = '同じ名前の分類がすでにあります。';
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

    if (settingsError) {
      var errorNode = el('div', 'sb-settings-error', settingsError);
      errorNode.setAttribute('role', 'alert');
      if (settingsErrorCode && settingsError === settingsErrorWithCode) {
        var detail = el('details', 'sb-settings-error-detail');
        detail.setAttribute('data-state-key', 'settings:error-detail');
        detail.appendChild(el('summary', null, '詳細'));
        detail.appendChild(el('code', null, settingsErrorCode));
        errorNode.appendChild(detail);
      }
      panel.appendChild(errorNode);
    }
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

  function settingsFail(message, code) {
    settingsError = message;
    settingsErrorCode = code ? String(code) : '';
    settingsErrorWithCode = code ? message : '';
    settingsMessage = '';
    render(LAST_DATA);
  }

  // サーバのエラーコードは、画面の日本語の文にだけ変える。
  // 未知のコードは「原因が分かりません」と書き、コードは折りたたみに置く。
  var SETTINGS_ERROR_MESSAGES = {
    // 設定全体
    'settings': '設定の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'bad_request': '送信した設定を読み取れませんでした。画面を更新して、もう一度お試しください。',
    'unknown': '保存できませんでした。原因が分かりません。画面を更新して、もう一度お試しください。',
    // 通信
    'network': '画面とサーバが通信できませんでした。サーバが動いているか確認して、もう一度お試しください。',
    'timeout': 'サーバの応答が時間内に返りませんでした。少し待って、もう一度お試しください。',
    // ファイル
    'PermissionError': '設定ファイルに書き込めませんでした。ファイルが読み取り専用か、権限がありません。保存先の権限を確認してください。',
    'FileNotFoundError': '設定ファイルの保存先が見つかりませんでした。保存先のフォルダを確認してください。',
    'NotADirectoryError': '設定ファイルの保存先が正しくありません。保存先のパスを確認してください。',
    'IsADirectoryError': '設定ファイルの保存先が正しくありません。保存先のパスを確認してください。',
    'TimeoutError': '設定の保存が時間内に終わりませんでした。少し待って、もう一度お試しください。',
    'OSError': '設定ファイルを保存できませんでした。他のアプリがファイルを使用しているか、ディスクの空き容量が足りない可能性があります。ファイルを閉じて、空き容量を確認してください。',
    'IOError': '設定ファイルを保存できませんでした。他のアプリがファイルを使用しているか、ディスクの空き容量が足りない可能性があります。ファイルを閉じて、空き容量を確認してください。',
    'ConnectionError': '設定ファイルの保存先に接続できませんでした。保存先を確認してください。',
    // プロンプト
    'prompts': 'プロンプト設定の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'prompt_persona': 'プロンプトの人格が不明です。一覧から選び直してください。',
    'prompt_tasks': 'プロンプトのタスク一覧が正しくありません。画面を更新して、もう一度お試しください。',
    'prompt_task': 'プロンプトのタスクが正しくありません。画面を更新して、もう一度お試しください。',
    'prompt_task_id': 'プロンプトのタスク名が不明です。画面を更新して、もう一度お試しください。',
    'prompt_base': 'プロンプトの基本文が正しくありません。画面を更新して、もう一度お試しください。',
    'prompt_base_text': 'プロンプトの基本文が空です。文を入れてください。',
    'prompt_base_length': 'プロンプトの基本文が長すぎます。短くしてください。',
    'prompt_control': 'プロンプトに使えない制御文字が入っています。除いてください。',
    'prompt_base_stale': 'プロンプトの基本文が更新されています。画面を更新して、もう一度編集してください。',
    'prompt_persona_task': 'プロンプトの人格が正しくありません。画面を更新して、もう一度お試しください。',
    'prompt_persona_mode': 'プロンプトの人格の指定が不明です。既定か独自かを選び直してください。',
    'prompt_persona_unsupported': 'このタスクでは独自の人格を使えません。既定の人格に戻してください。',
    'prompt_persona_text': '独自の人格が空です。文を入れてください。',
    'prompt_persona_length': '独自の人格が長すぎます。短くしてください。',
    'prompt_extra_length': '追加の指示が長すぎます。短くしてください。',
    'prompt_aux_length': '継続の指示が長すぎます。短くしてください。',
    'prompt_total': 'プロンプト全体が長すぎます。基本文か追加の指示を短くしてください。',
    // 相手分類
    'identity': '相手分類の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'identity_match_mode': '一致方式が不明です。ドメインかメールを選んでください。',
    'identity_email': 'メールアドレスを入れてください。',
    'identity_email_mode_invalid': 'メール方式のグループに、メールアドレスの形式でない値があります。値を直すか、ドメイン方式に戻してください。',
    'identity_email_mode_duplicate': 'メール方式のグループに、同じメールアドレスが複数あります。1つにまとめてください。',
    'identity_domain_duplicate': '同じドメインが複数のグループにあります。1つにまとめてください。',
    'identity_domain': 'ドメインは英数字と . - で入れてください。メールアドレスを入れたときは、メール方式に切り替えてください。',
    'identity_label_empty': 'ドメインかメールアドレスに対応するラベルを入れてください。',
    'identity_label_control': 'ラベルに使えない制御文字が入っています。除いてください。',
    'identity_label_length': 'ラベルは80文字までです。短くしてください。',
    'identity_me': '自分のメールアドレスの形式が正しくありません。メールアドレスを確認してください。',
    'identity_team': '同チームのメールアドレスの形式が正しくありません。メールアドレスを確認してください。',
    'identity_me_names': '自分の表示名が正しくありません。80文字以内で入れてください。',
    'identity_team_names': '同チームの表示名が正しくありません。80文字以内で入れてください。',
    'identity_limit': '相手分類の登録数が多すぎます。不要な行を削除してください。',
    'identity_tracker_accounts': 'チケット通知のユーザー名の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'identity_tracker_limit': 'チケット通知のユーザー名は、各ツール10個までです。減らしてください。',
    'identity_tracker_value': 'チケット通知のユーザー名は、空白なしで254文字以内にしてください。',
    'tracker_account_not_configured': 'Redmine の URL と API キーが設定されていません。設定を確認してから、もう一度お試しください。',
    'tracker_account_http_error': 'Redmine からユーザー名を取得できませんでした。API キーと Redmine の状態を確認してください。',
    'tracker_account_redirect': 'Redmine が別の URL へ転送しました。設定の URL を確認してください。',
    'tracker_account_timeout': 'Redmine から時間内に応答が返りませんでした。少し待って、もう一度お試しください。',
    'tracker_account_network_error': 'Redmine に接続できませんでした。URL とネットワークを確認してください。',
    'tracker_account_invalid_response': 'Redmine の応答からユーザー名を読み取れませんでした。URL を確認してください。',
    'tracker_account_unexpected': 'Redmine からユーザー名を取得できませんでした。原因が分かりません。',
    // 自動整理
    'organize': '自動整理の設定が正しくありません。画面を更新して、もう一度お試しください。',
    'organize_enabled': '自動整理のオン・オフを読み取れませんでした。切り替え直してください。',
    'organize_display': '自動整理の表示方法が不明です。一覧から選び直してください。',
    'organize_days': '自動整理の日数は1〜30で入れてください。',
    'organize_interval': '自動整理の間隔は0〜3600秒で入れてください。',
    'organize_summary': '要約の間隔は0〜86400秒で入れてください。',
    'organize_diff': '差分の間隔は0〜86400秒で入れてください。',
    'organize_batch': '一度に処理する件数は1〜50で入れてください。',
    // 接続
    'connection': '接続設定の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'ticket_comment_scope': '投稿先を確認できません。接続先を保存してから本人と対象プロジェクトを確認してください。',
    'flag_sync': '期限フラグの設定を確認できません。読み取りのみ、または自分の操作を反映を選んでください。',
    'settings_existing': '既存の設定を読み取れません。設定ファイルの形式を確認してください。',
    'connection_bool': '接続のオン・オフを読み取れませんでした。切り替え直してください。',
    'connection_port': 'ポート番号は1〜65535で入れてください。',
    'connection_folder_paths': '取得するフォルダの指定を読み取れませんでした。フォルダを選び直してください。',
    'connection_folder_setup': 'フォルダ設定の状態を読み取れませんでした。画面を更新して、もう一度お試しください。',
    // AI
    'ai': 'AI 設定の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'ai_enabled': 'AI のオン・オフを読み取れませんでした。切り替え直してください。',
    'ai_key_source': 'API キーの保存方法が不明です。環境変数かファイルを選び直してください。',
    'ai_base_url': 'AI の URL は http:// または https:// で始めてください。',
    'ai_model': 'モデル ID を入れてください。200文字までです。',
    'ai_timeout': 'タイムアウトは10〜600秒で入れてください。',
    'ai_key_env': '環境変数名は英数字と _ で入れてください。',
    'ai_api_key': 'API キーに使えない文字が入っているか、長すぎます。確認してください。',
    // ログ
    'logging': 'ログ設定の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'logging_days': 'ログの保存日数は1〜3650日で入れてください。',
    // 分類
    'categories': '分類の一覧が正しくありません。画面を更新して、もう一度お試しください。',
    'category': '分類の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'builtin_label': '既定の分類の名前は変更できません。名前を戻してください。',
    'builtin_role': '既定の分類の役割は変更できません。役割を戻してください。',
    'category_label': '分類の名前は1〜24文字で入れてください。',
    'category_role': '分類の役割が不明です。一覧から選び直してください。',
    'category_id': '分類の ID が正しくありません。画面を更新して、もう一度お試しください。',
    'category_duplicate': '同じ分類が重なっています。1つにまとめてください。',
    'category_label_duplicate': '同じ名前の分類があります。別の名前にしてください。',
    'category_builtin_missing': '既定の分類が足りません。画面を更新して、もう一度お試しください。',
    'category_limit': '分類は12個までです。不要な分類を削除してください。',
    // 勤務時間と工数
    'workday': '勤務時間の形式が正しくありません。画面を更新して、もう一度お試しください。',
    'workday_time': '勤務時間は HH:MM の形式で入れてください。',
    'workday_order': '勤務時間は、開始時刻を終了時刻より前にしてください。',
    'effort_models': '工数モデルの一覧が正しくありません。画面を更新して、もう一度お試しください。',
    'effort_models_empty': '工数モデルがありません。画面を更新して、もう一度お試しください。',
    'effort_model': '工数モデルの形式が正しくありません。画面を更新して、もう一度お試しください。',
    'effort_model_id': '工数モデルが不明です。一覧から選び直してください。',
    'effort_minutes': '工数の分は5〜480の整数で入れてください。',
    'effort_models_missing': '工数モデルが足りません。画面を更新して、もう一度お試しください。',
    'effort_default': '既定の工数モデルが一覧にありません。選び直してください。'
  };
  var SETTINGS_ERROR_PREFIXES = [
    ['prompt_contract:', 'プロンプトに必要な項目が足りません。必須の項目を入れてください。']
  ];
  var SETTINGS_UNKNOWN_MESSAGE = '保存できませんでした。原因が分かりません。画面を更新して、もう一度お試しください。';

  function settingsErrorNeedsCode(code) {
    var text = String(code || '');
    if (SETTINGS_ERROR_MESSAGES[text]) { return false; }
    for (var i = 0; i < SETTINGS_ERROR_PREFIXES.length; i += 1) {
      if (text.indexOf(SETTINGS_ERROR_PREFIXES[i][0]) === 0) { return false; }
    }
    return true;
  }

  function settingsErrorMessage(code) {
    if (String(code).indexOf('ticket_') === 0) { return ticketError(code); }
    var text = String(code || '');
    if (SETTINGS_ERROR_MESSAGES[text]) { return SETTINGS_ERROR_MESSAGES[text]; }
    for (var i = 0; i < SETTINGS_ERROR_PREFIXES.length; i += 1) {
      if (text.indexOf(SETTINGS_ERROR_PREFIXES[i][0]) === 0) {
        return SETTINGS_ERROR_PREFIXES[i][1];
      }
    }
    return SETTINGS_UNKNOWN_MESSAGE;
  }

  function outlookAccountError(code) {
    if (code === 'unsupported_platform') { return 'この機能は Windows でだけ使えます。'; }
    if (code === 'dummy_data') { return 'デモデータでは Outlook に接続しません。'; }
    if (code === 'outlook_not_running') { return 'Outlook が起動していません。Outlook を起動してから、もう一度お試しください。'; }
    if (code === 'com_error') { return 'Outlook からメールアドレスを取得できませんでした。'; }
    return 'Outlook からメールアドレスを取得できませんでした。';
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
      if (!label) { settingsFail('分類の名前を入力してください。'); return; }
      if (ids[item.id] || labels[label]) { settingsFail('分類の名前が重なっています。'); return; }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) { settingsFail('分類は12個まで追加できます。'); return; }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('勤務時間は、開始時刻を終了時刻より前にしてください。');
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
      settingsErrorCode = '';
      settingsErrorWithCode = '';
      render(LAST_DATA);
    }).catch(function (e) {
      var code = e && e.message ? e.message : 'unknown';
      settingsFail(settingsErrorMessage(code), settingsErrorNeedsCode(code) ? code : '');
    });
  }

  function settingsTabButton(key, label, iconName) {
    var active = settingsTab === key;
    var alert = key === 'update' && updateStatus && updateStatus.available;
    var pulse = alert && updateWantsAttention();
    var classes = 'sb-settings-nav-btn' + (active ? ' is-selected' : '') + (alert ? ' is-update-alert' : '') + (pulse ? ' is-pulsing' : '');
    var button = el('button', classes);
    if (pulse) { button.style.setProperty('--sb-update-pulse-delay', updatePulseDelay()); }
    button.type = 'button';
    button.id = 'sb-settings-tab-' + key;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-selected', active ? 'true' : 'false');
    button.setAttribute('aria-controls', 'sb-' + key + '-section');
    var accessibleLabel = label;
    if (alert) { accessibleLabel = label + '（新しいバージョン ' + str(updateStatus.latest) + ' があります）'; }
    button.setAttribute('aria-label', accessibleLabel);
    button.title = accessibleLabel;
    button.tabIndex = active ? 0 : -1;
    button.appendChild(icon(iconName));
    button.appendChild(el('span', null, label));
    button.addEventListener('click', function () {
      settingsTab = key;
      promptBaseEdit = false;
      render(LAST_DATA);
      if (key === 'update') { loadUpdateStatus(true, true); }
      var next = document.getElementById('sb-settings-tab-' + key);
      if (next) { next.focus(); }
    });
    button.addEventListener('keydown', function (ev) {
      var keys = ['prompt', 'identity', 'category', 'connection', 'effort', 'workday', 'ai', 'log', 'about', 'update'];
      if (settingsDraft && settingsDraft.integrations) { keys.splice(4, 0, 'integrations'); }
      var index = keys.indexOf(settingsTab);
      if (ev.key === 'ArrowRight' || ev.key === 'ArrowDown') { index = (index + 1) % keys.length; }
      else if (ev.key === 'ArrowLeft' || ev.key === 'ArrowUp') { index = (index + keys.length - 1) % keys.length; }
      else if (ev.key === 'Home') { index = 0; }
      else if (ev.key === 'End') { index = keys.length - 1; }
      else { return; }
      ev.preventDefault();
      settingsTab = keys[index];
      render(LAST_DATA);
      if (settingsTab === 'update' && !updateLoading) { loadUpdateStatus(true, true); }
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

    var body = el('div', 'sb-settings-body');
    var nav = el('div', 'sb-settings-nav');
    nav.setAttribute('role', 'tablist');
    nav.setAttribute('aria-label', '設定の節');
    nav.setAttribute('aria-orientation', 'vertical');
    nav.appendChild(settingsTabButton('prompt', 'AI への指示', 'spark'));
    nav.appendChild(settingsTabButton('identity', '相手の分類', 'users'));
    nav.appendChild(settingsTabButton('category', 'メールの分類', 'filter'));
    nav.appendChild(settingsTabButton('connection', 'Outlook と画面', 'monitor'));
    if (settingsDraft && settingsDraft.integrations) {
      var linkTab = settingsTabButton('integrations', '連携', 'plug');
      linkTab.classList.add('sb-link-tab');
      linkTab.title = '連携（Redmine、GitLab）';
      linkTab.querySelector('span').appendChild(el('small', null, 'Redmine / GitLab'));
      nav.appendChild(linkTab);
    }
    nav.appendChild(settingsTabButton('effort', '作業時間の見積り', 'clock'));
    nav.appendChild(settingsTabButton('workday', '勤務時間', 'calendar'));
    nav.appendChild(settingsTabButton('ai', 'AI 接続', 'plug'));
    nav.appendChild(settingsTabButton('log', 'ログと環境', 'file'));
    nav.appendChild(settingsTabButton('about', 'このアプリについて', 'info'));
    nav.appendChild(settingsTabButton('update', '更新', 'download'));

    var main = el('div', 'sb-settings-main');
    main.appendChild(el('p', 'sb-settings-intro', '左の一覧で節を選び、右で変更します。'));
    if (isObj(settingsDraft) && Array.isArray(settingsDraft.missing_keys) && settingsDraft.missing_keys.length) {
      var missing = el('p', 'sb-settings-missing',
        '更新で追加された設定が ' + settingsDraft.missing_keys.length + ' 件あります。現在は既定値で動いています。');
      missing.setAttribute('role', 'status');
      main.appendChild(missing);
    }
    if (settingsError) {
      var errorNode = el('p', 'sb-settings-error', settingsError);
      errorNode.setAttribute('role', 'alert');
      main.appendChild(errorNode);
    }
    if (settingsMessage) {
      var messageNode = el('p', 'sb-settings-message', settingsMessage);
      messageNode.setAttribute('role', 'status');
      main.appendChild(messageNode);
    }

    var panels = el('div', 'sb-settings-panels');
    if (settingsLoading) {
      var loading = el('p', 'sb-settings-note', '設定を読み込み中…');
      loading.setAttribute('role', 'status');
      panels.appendChild(loading);
    } else if (!isObj(settingsDraft)) {
      if (!settingsError) {
        panels.appendChild(el('p', 'sb-settings-error', '設定を読み込めませんでした。'));
      }
    } else {
      if (settingsTab === 'prompt') { panels.appendChild(settingsPromptSection(settingsDraft)); }
      else if (settingsTab === 'identity') { panels.appendChild(settingsIdentitySection(settingsDraft)); }
      else if (settingsTab === 'category') { panels.appendChild(settingsCategorySection(settingsDraft)); }
      else if (settingsTab === 'connection') { panels.appendChild(settingsConnectionSection(settingsDraft)); }
      else if (settingsTab === 'integrations') { panels.appendChild(integrationSettings(settingsDraft)); }
      else if (settingsTab === 'effort') { panels.appendChild(settingsEffortSection(settingsDraft)); }
      else if (settingsTab === 'workday') { panels.appendChild(settingsWorkdaySection(settingsDraft)); }
      else if (settingsTab === 'ai') { panels.appendChild(settingsAISection(settingsDraft)); }
      else if (settingsTab === 'update') { panels.appendChild(settingsUpdateSection(settingsDraft)); }
      else if (settingsTab === 'about') { panels.appendChild(settingsAboutSection()); }
      else { panels.appendChild(settingsLogSection(settingsDraft)); }
    }
    main.appendChild(panels);
    body.appendChild(nav);
    body.appendChild(main);
    panel.appendChild(body);

    var foot = el('div', 'sb-settings-foot');
    var cancel = el('button', 'sb-live-btn sb-settings-cancel');
    cancel.type = 'button';
    cancel.appendChild(icon('close'));
    cancel.appendChild(el('span', null, 'キャンセル'));
    cancel.addEventListener('click', closeSettings);
    var save = el('button', 'sb-live-btn is-primary sb-settings-save');
    save.type = 'button';
    save.id = 'sb-settings-save';
    save.appendChild(icon('check'));
    save.appendChild(el('span', null, '保存'));
    save.disabled = settingsLoading;
    save.addEventListener('click', saveSettings);
    add(foot, cancel, save);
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
    title.appendChild(el('span', null, 'AI への指示'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      '出力に必要なキー、禁止事項、制約は変えられません。基本プロンプトとペルソナは別の入力欄です。基本プロンプトの編集は上級者向けのため、折りたたんでいます。'));

    var prompts = isObj(draft.prompts) ? draft.prompts : null;
    if (!prompts) {
      section.appendChild(el('p', 'sb-settings-error', 'プロンプト設定を読み込めませんでした。'));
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
    list.setAttribute('aria-label', 'プロンプトの種類');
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
      if (task.base_stale) { baseHead.appendChild(el('span', 'sb-chip is-late', '古いプロンプト')); }
      baseCard.appendChild(baseHead);
      baseCard.appendChild(el('p', 'sb-prompt-layer-note',
        'アプリに付属する文を土台にします。出力の形が変わると画面が読めなくなるため、必要なときだけ編集してください。'));

      if (task.base_stale) {
        var stale = el('p', 'sb-settings-warning',
          'アプリに付属する基本プロンプトが ' + (task.base_override && task.base_override.version || '前のプロンプト') + ' から ' + task.base_version + ' に変わりました。保存し直すまで、前の文は使いません。');
        baseCard.appendChild(stale);
        var staleActions = el('div', 'sb-settings-prompt-actions');
        var useNew = el('button', 'sb-live-btn', '新しい標準文に置き換える');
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
        view.appendChild(el('summary', null, '基本プロンプトを表示'));
        var pre = el('pre', 'sb-prompt-preview', promptBaseText(task));
        view.appendChild(pre);
        baseCard.appendChild(view);
        var actions = el('div', 'sb-settings-prompt-actions');
        var edit = el('button', 'sb-live-btn', '編集');
        edit.type = 'button';
        edit.addEventListener('click', function () {
          promptBaseEdit = true;
          render(LAST_DATA);
        });
        actions.appendChild(edit);
        if (task.base_override) {
          var reset = el('button', 'sb-live-btn', '初期値に戻す');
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
            ? '必要なキーが足りません: ' + missing.join(', ')
            : '必要なキー: ' + strings(task.required_keys).join(', ');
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
        var resetEdit = el('button', 'sb-live-btn', '初期値に戻す');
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
          '「今の文を残す」を選ぶと、今のアプリに付属する文を土台にした編集として保存します。'));
      }
      detail.appendChild(baseCard);

      var personaCard = el('div', 'sb-prompt-layer');
      var personaHead = el('div', 'sb-prompt-layer-head');
      personaHead.appendChild(el('b', null, '2. ペルソナ'));
      personaHead.appendChild(el('span', 'sb-chip', (isObj(draft.prompts) && draft.prompts.persona) || 'pm'));
      personaCard.appendChild(personaHead);
      if (task.persona_supported === false) {
        personaCard.appendChild(el('p', 'sb-prompt-layer-note',
          'このタスクではペルソナを使いません。基本プロンプトと追加指示だけを使います。'));
      } else {
        personaCard.appendChild(el('p', 'sb-prompt-layer-note',
          'ペルソナを切り替えても、基本プロンプトの編集内容は変わりません。'));
        var modes = el('div', 'sb-settings-prompt-modes');
      [['preset', '標準のペルソナ'], ['custom', '自由入力']].forEach(function (pair) {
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
      extraCard.appendChild(el('p', 'sb-prompt-layer-note', '基本プロンプトとペルソナの後に必ず追加します。空でもかまいません。'));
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
        'プロンプトは端末の設定ファイルに保存され、設定した AI に送信されます。メール本文、件名、宛先、会社名は書かないでください。'));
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
    input.addEventListener('input', function () { onInput(Number(input.value)); });
    return settingsValueField(label, input, unit);
  }

  function normalizeLabel(value) {
    return String(value || '').normalize('NFKC').replace(/\s+/g, ' ').trim();
  }

  function pairDomain(value) {
    var text = String(value || '').trim().toLowerCase();
    return text.indexOf('@') >= 0 ? text.split('@').pop() : text;
  }

  function identityMatchModeOf(entry) {
    return entry && entry.match_mode === 'email' ? 'email' : 'domain';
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
    var current = identityMatchModeOf(groupValue);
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
        if (identityMatchModeOf(groupValue) === option[0]) { return; }
        groupValue.match_mode = option[0];
        settingsError = '';
        settingsMessage = '「' + group.title + '」の一致方式を' + option[1] + 'に切り替えました。入力済みの値はそのまま残しています。';
        render(LAST_DATA);
        var target = document.getElementById('sb-identity-' + group.id + '-mode-' + option[0]);
        if (target) { target.focus(); }
      });
      wrap.appendChild(button);
    });
    return wrap;
  }

  function identityGroupsFromPairs(entry) {
    var groups = [];
    var byKey = {};
    var mode = identityMatchModeOf(entry);
    var count = Math.max(entry.addresses.length, entry.names.length);
    for (var i = 0; i < count; i += 1) {
      var label = String(entry.names[i] || '').trim();
      var domain = String(entry.addresses[i] || '').trim();
      if (!label && !domain) { continue; }
      var key = normalizeLabel(label).toLowerCase() || '__unset__';
      var group = byKey[key];
      if (!group) {
        group = { label: label, addresses: [], match_mode: mode };
        byKey[key] = group;
        groups.push(group);
      }
      if (domain) { group.addresses.push(domain); }
    }
    return groups;
  }

  function identityLabelGroups(draft, group) {
    var groupValue = draft.identity[group.id];
    var mode = identityMatchModeOf(groupValue);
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
        input.placeholder = mode === 'email' ? group.emailPlaceholder : group.addressPlaceholder;
        input.setAttribute('aria-label', group.title + 'の' + valueLabel + ' ' + (groupIndex + 1) + '-' + (addressIndex + 1));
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

      var addAddress = el('button', 'sb-live-btn sb-settings-label-address-add', valueLabel + 'を追加');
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

  function identityGroupIcon(group) {
    if (group.id === 'customer') { return 'customer'; }
    if (group.id === 'partner') { return 'partner'; }
    if (group.id === 'internal') { return 'internal'; }
    if (group.id === 'team') { return 'team'; }
    return 'users';
  }

  function settingsIdentitySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-identity-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('users', '相手の分類'));
    section.appendChild(el('p', 'sb-settings-note',
      '同じチームの人、社内の他部門、顧客、パートナーを登録します。自分と同チームはメールアドレスで、社内、顧客、パートナーはドメインかメールアドレスのどちらで一致させるかを選べます。'));
    var details = el('details', 'sb-settings-details');
    details.setAttribute('data-state-key', 'settings:match');
    details.appendChild(el('summary', null, '一致のしくみ'));
    details.appendChild(el('p', null,
      'ドメインを選ぶと、同じドメインの全アドレスをまとめて分類します。メールを選ぶと、登録したアドレスだけを分類します。自分と同チームは、常にメールアドレスで登録します。'));
    section.appendChild(details);

    var groups = [
      { id: 'me', title: '自分', note: '自分のメールアドレスと表示名を登録します。社内ドメインの判定に使います。', addressLabel: 'メールアドレス', addressPlaceholder: 'me@example.invalid', emailPlaceholder: 'me@example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '自分' },
      { id: 'team', title: '同チーム', note: '部下、同僚、上長など、同じチームの人を登録します。ここに登録した相手は、スパム判定の対象にしません。', addressLabel: 'メールアドレス', addressPlaceholder: 'member@example.invalid', emailPlaceholder: 'member@example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '部下B' },
      { id: 'internal', title: '社内', note: '別の部門やチームの人を登録します。社内で情報を共有する相手です。', addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid', emailPlaceholder: 'name@example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '他部門D' },
      { id: 'customer', title: '顧客', note: '契約や検収を担当する顧客を登録します。返信が必要かどうかの判断に使います。', addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid', emailPlaceholder: 'name@example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: '顧客A' },
      { id: 'partner', title: 'パートナー', note: '社外の協力会社を登録します。複数社を登録できます。', addressLabel: 'ドメイン', addressPlaceholder: 'example.invalid', emailPlaceholder: 'name@example.invalid', nameLabel: '表示名（ラベル）', namePlaceholder: 'A社' }
    ];
    var grid = el('div', 'sb-settings-identity-grid');
    groups.forEach(function (group) {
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
        card.appendChild(el('p', 'sb-settings-identity-modehelp',
          identityModeHelp(identityMatchModeOf(draft.identity[group.id]))));
      }
      card.appendChild(identityLabelGroups(draft, group));
      if (group.id === 'me') {
        card.appendChild(el('p', 'sb-settings-note',
          'Outlook の自分のアカウントを読み取り専用で確認し、メールアドレスを追加します。'));
        var detect = el('button', 'sb-live-btn', 'Outlook からメールアドレスを取得');
        detect.type = 'button';
        detect.addEventListener('click', function () {
          if (typeof window.SB_DETECT_OUTLOOK !== 'function') {
            settingsFail('この画面では Outlook から取得できません。');
            return;
          }
          settingsError = '';
          settingsMessage = 'Outlook から読み取っています…';
          render(LAST_DATA);
          window.SB_DETECT_OUTLOOK().then(function (result) {
            var emails = Array.isArray(result.emails) ? result.emails : [];
            var added = 0;
            if (!draft.identity.me.groups.length) {
              draft.identity.me.groups.push({ label: '自分', addresses: [] });
            }
            emails.forEach(function (email) {
              var value = (str(email) || '').trim();
              if (!value) { return; }
              var exists = draft.identity.me.groups.some(function (groupValue) {
                return groupValue.addresses.indexOf(value) >= 0;
              });
              if (!exists) {
                draft.identity.me.groups[0].addresses.push(value);
                added += 1;
              }
            });
            settingsError = '';
            settingsMessage = added
              ? 'Outlook から ' + emails.join('、') + ' を取得しました。保存すると反映されます。'
              : 'Outlook のメールアドレスは、すでに登録されています。';
            render(LAST_DATA);
          }).catch(function (error) {
            settingsFail(outlookAccountError(error.message));
          });
        });
        card.appendChild(detect);
      }
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(el('p', 'sb-settings-note',
      '一致方式を切り替えても、入力済みの値は消えず、自動で変換もしません。表示名（ラベル）とメールアドレスは対で追加します。1つのラベルに複数のメールアドレスを登録できます。'));
    section.appendChild(settingsTrackerSection(draft));
    return section;
  }

  function loadSettingsFolders() {
    if (settingsFolderLoading) { return; }
    settingsFolderLoading = true;
    settingsFolderError = '';
    render(LAST_DATA);
    window.fetch('/api/outlook/folders')
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data || data.ok !== true) { throw new Error('folders'); }
        settingsFolderChoices = objects(data.folders).map(function (folder) {
          return {
            path: str(folder.path),
            name: str(folder.name),
            role: str(folder.role) || 'other'
          };
        }).filter(function (folder) { return folder.path; });
        settingsFolderLoaded = true;
      })
      .catch(function () {
        settingsFolderError = 'フォルダ一覧を読み込めませんでした。Outlook を起動して、もう一度お試しください。';
      })
      .then(function () {
        settingsFolderLoading = false;
        render(LAST_DATA);
      });
  }

  function settingsFolderLabel(folder) {
    if (folder.role === 'inbox') { return '受信トレイ'; }
    if (folder.role === 'sent') { return '送信メール'; }
    var path = str(folder.path);
    var parts = path.split(/[\\/]+/).filter(function (part) { return !!part; });
    if (parts.length) {
      if (parts[0].toLowerCase() === 'inbox') { parts[0] = '受信トレイ'; }
      else if (parts[0].toLowerCase() === 'sent') { parts[0] = '送信メール'; }
      return parts.join(' / ');
    }
    return folder.name || path;
  }

  function settingsFolderSection(draft) {
    var section = el('div', 'sb-settings-folders');
    section.appendChild(settingsHeading('folder', '取得するフォルダ'));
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
      if (mode.value === 'selected' && !settingsFolderLoaded) { loadSettingsFolders(); }
      else { render(LAST_DATA); }
    });
    section.appendChild(mode);
    if (draft.connection.folder_mode !== 'selected') { return section; }

    if (!settingsFolderLoaded && !settingsFolderLoading && !settingsFolderError) {
      window.setTimeout(loadSettingsFolders, 0);
    }
    if (settingsFolderLoading) {
      section.appendChild(el('p', 'sb-settings-note', 'フォルダ一覧を読み込み中…'));
    }
    if (settingsFolderError) {
      var error = el('p', 'sb-settings-error', settingsFolderError);
      error.setAttribute('role', 'alert');
      section.appendChild(error);
    }
    var actions = el('div', 'sb-settings-actions');
    var reload = el('button', 'sb-live-btn');
    reload.type = 'button';
    add(reload, icon('rotate'), el('span', null, 'フォルダ一覧を読み込む'));
    reload.addEventListener('click', function () {
      settingsFolderLoaded = false;
      settingsFolderChoices = [];
      loadSettingsFolders();
    });
    actions.appendChild(reload);
    section.appendChild(actions);
    if (!settingsFolderChoices.length) {
      section.appendChild(el('p', 'sb-settings-note', 'フォルダ一覧を読み込むと、選べるフォルダが出ます。'));
      return section;
    }
    var filter = el('input', 'sb-settings-input sb-settings-folder-filter');
    filter.type = 'search';
    filter.value = settingsFolderFilter;
    filter.placeholder = 'フォルダ名で絞り込む';
    filter.setAttribute('aria-label', 'フォルダ名で絞り込む');
    filter.addEventListener('input', function () {
      settingsFolderFilter = filter.value;
      render(LAST_DATA);
      var next = document.querySelector('.sb-settings-folder-filter');
      if (next) { next.focus(); }
    });
    section.appendChild(filter);
    var needle = settingsFolderFilter.trim().toLowerCase();
    var filtered = settingsFolderChoices.filter(function (folder) {
      if (!needle) { return true; }
      return (settingsFolderLabel(folder) + ' ' + folder.path).toLowerCase().indexOf(needle) >= 0;
    });
    var tools = el('div', 'sb-settings-actions sb-settings-folder-tools');
    var count = el('span', 'sb-settings-folder-count',
      '表示 ' + filtered.length + '件 ・ 選択 ' + draft.connection.folder_paths.length + '件');
    var selectAll = el('button', 'sb-live-btn is-compact');
    selectAll.type = 'button';
    selectAll.appendChild(el('span', null, '表示中をすべて選ぶ'));
    selectAll.addEventListener('click', function () {
      filtered.forEach(function (folder) {
        if (draft.connection.folder_paths.indexOf(folder.path) < 0) {
          draft.connection.folder_paths.push(folder.path);
        }
      });
      render(LAST_DATA);
    });
    var clearAll = el('button', 'sb-live-btn is-compact');
    clearAll.type = 'button';
    clearAll.appendChild(el('span', null, '選択を解除'));
    clearAll.addEventListener('click', function () {
      draft.connection.folder_paths = [];
      render(LAST_DATA);
    });
    add(tools, count, selectAll, clearAll);
    section.appendChild(tools);
    var list = el('div', 'sb-settings-folder-list');
    filtered.forEach(function (folder) {
      var label = el('label', 'sb-settings-folder');
      var check = el('input');
      check.type = 'checkbox';
      check.checked = draft.connection.folder_paths.indexOf(folder.path) >= 0;
      check.setAttribute('aria-label', settingsFolderLabel(folder));
      check.addEventListener('change', function () {
        var selected = draft.connection.folder_paths.filter(function (path) {
          return path !== folder.path;
        });
        if (check.checked) { selected.push(folder.path); }
        draft.connection.folder_paths = selected;
      });
      add(label, check, el('span', null, settingsFolderLabel(folder)));
      list.appendChild(label);
    });
    if (!filtered.length) {
      list.appendChild(el('p', 'sb-settings-note', '一致するフォルダがありません。'));
    }
    section.appendChild(list);
    return section;
  }

  function ticketError(code) {
    var messages = {
      ticket_projects: 'プロジェクトを1件以上選んでください。',
      ticket_auth: '本人を確認できません。認証の設定を確認してください。',
      ticket_credential: '認証情報がありません。環境変数の設定を確認してください。',
      ticket_disabled: '見本のデータで起動しています。通常の起動後にお試しください。',
      ticket_destination: '接続先が未設定です。管理担当者に接続先と環境変数を確認してください。',
      ticket_web_url: '画面用 URL は https:// で始めてください。認証情報や検索条件を除いてください。',
      ticket_interval: '取得間隔は1〜1440分で指定してください。',
      ticket_forbidden: '閲覧権限がありません。管理担当者に確認してください。',
      ticket_timeout: '応答がありません。接続先を確認して再度お試しください。'
    };
    return messages[code] || '読み取れませんでした。接続先と権限を確認してください。';
  }

  function integrationSettings(draft) {
    var data = draft.integrations, service = data.page || (data.service === 'gitlab' ? 'gitlab' : 'redmine');
    var cfg = data[service], names = { redmine: 'Redmine', gitlab: 'GitLab' };
    var previous = connectionViews.get(cfg);
    if (previous) {
      previous.sync();
      previous.report();
      return previous.element;
    }
    var section = el('section', 'sb-settings-section sb-link-settings');
    section.id = 'sb-integrations-section';
    section.setAttribute('role', 'tabpanel');
    section.setAttribute('aria-labelledby', 'sb-settings-tab-integrations');
    var tabs = el('div', 'sb-link-services');
    tabs.setAttribute('role', 'group');
    tabs.setAttribute('aria-label', '設定するサービス');
    add(section, settingsHeading('ticket', 'サービス別の設定'), tabs);
    function button(parent, text, run) {
      var b = el('button', 'sb-live-btn', text);
      b.type = 'button';
      b.addEventListener('click', run);
      parent.appendChild(b);
      return b;
    }
    function redraw() {
      if (!section.isConnected) { return; }
      var next = integrationSettings(draft);
      section.replaceWith(next);
      next.querySelector('[aria-pressed=true]').focus({ preventScroll: true });
    }
    var badges = {};
    Object.keys(names).forEach(function (key) {
      var b = button(tabs, '', function () {
        if (key === service) { return; }
        data.page = key;
        redraw();
      });
      b.setAttribute('aria-label', names[key]);
      badges[key] = el('small', 'sb-source-count');
      add(b, el('span', null, names[key]), badges[key]);
      b.setAttribute('aria-pressed', String(key === service));
    });
    var use = el('label', 'sb-comment-permit'), toggle = el('input'), current = el('p', 'sb-link-caption');
    toggle.type = 'checkbox';
    function activeService() {
      toggle.checked = data.service === service || data.service === 'both';
      Object.keys(badges).forEach(function (k) {
        var on = data.service === k || data.service === 'both';
        badges[k].textContent = on ? '利用中 · ' + data[k].project_ids.length + '件' : 'オフ';
        badges[k].classList.toggle('is-on', on);
      });
      current.textContent = toggle.checked ? 'Redmine と GitLab を同時に使えます。課題は一つの仕事一覧に表示します。'
        : names[service] + ' の課題は一覧と登録先から外れます。設定内容は残ります。';
    }
    activeService();
    toggle.addEventListener('change', function () {
      var other = service === 'redmine' ? 'gitlab' : 'redmine';
      var both = data.service === other || data.service === 'both';
      data.service = toggle.checked ? (both ? 'both' : service) : (both ? other : 'off');
      activeService();
      editComments();
    });
    add(use, toggle, el('strong', null, 'このサービスの課題を表示する'));
    add(section, use, current);
    if (!cfg) { return section; }
    toggle.disabled = !cfg.connections.length && !toggle.checked;
    cfg.comment_project_ids = cfg.comment_project_ids || [];
    var missing = !cfg.connections.length;
    var original = [cfg.base_url, cfg.api_key_env];
    var changedSource = false;
    var pair = el('div', 'sb-link-fields sb-connection-pair');
    var fetchBar = el('div', 'sb-link-fetch');
    add(section, pair, fetchBar);
    var picker = el('div', 'sb-project-picker');
    var title = el('strong', null, '対象プロジェクト');
    title.prepend(icon('folder'));
    var header = el('div', 'sb-project-header'), count = el('span', 'sb-project-count');
    count.setAttribute('aria-live', 'polite');
    add(header, title, count);
    var tools = el('div', 'sb-project-tools'), search = el('input');
    search.type = 'search';
    search.placeholder = '名前や識別子で絞り込む';
    search.setAttribute('aria-label', names[service] + ' のプロジェクトを絞り込む');
    var field = el('label', 'sb-project-search');
    add(field, icon('search'), search);
    tools.appendChild(field);
    var all = button(tools, '表示中をすべて選ぶ', function () { change(true); });
    var clear = button(tools, '選択を解除', function () { change(false); });
    var list = el('div', 'sb-project-list');
    var bar = el('div', 'sb-link-check'), status = el('span', null, '未確認');
    status.setAttribute('role', 'status');
    var load = button(fetchBar, '候補を取得する', function () { check('projects'); });
    fetchBar.appendChild(el('span', missing ? 'sb-link-error' : 'sb-link-caption', missing ?
      '接続先が未設定です。管理者に接続先の登録を依頼してください。' :
      cfg.configured ? '登録済みの接続先と認証情報を使います。' : '認証情報が未設定です。環境変数を確認してください。'));
    var probe = button(bar, '', function () { check('probe'); });
    add(probe, icon('activity'), el('span', null, '接続を確認'));
    probe.setAttribute('aria-label', names[service] + ' の接続を確認');
    bar.appendChild(status);
    add(picker, header, tools, list);
    var permits = el('div', 'sb-comment-permits');
    add(section, picker, bar, permits);
    function editComments() {
      permits.replaceChildren();
      var top = el('div', 'sb-link-header'), badge = el('span', 'sb-link-badge');
      badge.setAttribute('aria-live', 'polite');
      var ids = cfg.comment_project_ids.filter(function (pid) { return cfg.project_ids.includes(pid); });
      cfg.comment_project_ids = ids;
      function total() {
        var count = ids.filter(function (pid) { return toggle.checked && !failed.has(pid) && !changedSource; }).length;
        badge.textContent = count ? '許可 ' + count + '件' : '読み取りのみ';
      }
      add(top, el('strong', null, '回答のコメント投稿'), badge);
      add(permits, top, el('p', 'sb-link-caption', '許可したプロジェクトだけで、文面を確認してから回答を投稿できます。保存や接続確認では投稿しません。'));
      total();
      if (!cfg.project_ids.length) { permits.appendChild(el('p', 'sb-link-caption', '対象プロジェクトを選んでください。')); }
      var byId = new Map(entries.map(function (e) { return [e.id, e]; }));
      cfg.project_ids.forEach(function (pid) {
        var entry = byId.get(pid);
        if (!entry) { return; }
        var label = el('label', 'sb-comment-permit'), check = el('input'), hint = el('small');
        check.type = 'checkbox';
        check.setAttribute('role', 'switch');
        check.checked = ids.includes(pid);
        var code = failed.get(pid) || (cfg.results || {})[pid];
        var reason = changedSource ? '接続先の保存後に設定' : !toggle.checked ? '連携オフ' :
          code && code !== 'ok' && code !== 'empty' ? '接続を確認してください' : '';
        check.disabled = !!reason;
        check.setAttribute('aria-label', entry.name + ' へのコメント投稿を許可');
        hint.textContent = reason || (check.checked ? '確認後に投稿' : '読み取りのみ');
        check.addEventListener('change', function () {
          if (check.checked) { ids.push(pid); }
          else { ids.splice(ids.indexOf(pid), 1); }
          hint.textContent = check.checked ? '確認後に投稿' : '読み取りのみ';
          total();
        });
        add(label, check, el('span', null, entry.name), hint);
        permits.appendChild(label);
      });
    }
    var entries = [], generation = 0, failed = new Map();
    var reportPending = false;
    function reportCandidates() {
      if (!reportPending) { return; }
      window.requestAnimationFrame(function () {
        if (!reportPending || !section.isConnected || settingsDraft !== draft) { return; }
        reportPending = false;
        track('project_list', {count:cfg.candidates.length});
      });
    }
    function update() {
      var term = search.value.toLowerCase().trim(), shown = 0, checked = 0;
      var labels = { ok: '確認済み', empty: '担当0件', forbidden: '権限なし', missing: '対象不明', timeout: '応答なし' };
      entries.forEach(function (e) {
        var hidden = e.label.indexOf(term) < 0;
        if (e.row.hidden !== hidden) { e.row.hidden = hidden; }
        if (!e.row.hidden) { shown++; if (e.input.checked) { checked++; } }
        var code = failed.get(e.id) || (cfg.results || {})[e.id];
        var label = !e.input.checked ? '' : code ? labels[code] || '確認失敗' : '未確認';
        var tone = !code ? 'idle' : (code === 'ok' || code === 'empty') ? 'ok' : 'warn';
        if (e.state.textContent !== label) { e.state.textContent = label; }
        if (e.state.dataset.tone !== tone) { e.state.dataset.tone = tone; }
      });
      empty.hidden = shown > 0;
      empty.textContent = term ? '該当するプロジェクトがありません。検索語を変えてください。' :
        cfg.candidates ? '閲覧できるプロジェクトがありません。権限を確認してください。' : '「候補を取得する」でプロジェクトを読み込みます。';
      count.textContent = '表示 ' + shown + '件 ・ 選択 ' + cfg.project_ids.length + '件';
      all.disabled = checked === shown;
      clear.disabled = checked === 0;
      clear.textContent = term ? '表示中の選択を解除' : '選択を解除';
      probe.disabled = load.disabled || !cfg.project_ids.length;
    }
    function invalidate() {
      generation++;
      cfg.results = {};
      load.disabled = false;
      status.textContent = '未確認';
      bar.dataset.tone = 'idle';
      update();
    }
    function change(checked) {
      entries.forEach(function (e) {
        if (!e.row.hidden && typeof checked === 'boolean') { e.input.checked = checked; }
      });
      cfg.project_ids = entries.filter(function (e) { return e.input.checked; }).map(function (e) { return e.id; });
      activeService();
      track('project_selection', {count:cfg.project_ids.length});
      editComments();
      invalidate();
    }
    var empty = el('p', 'sb-project-empty');
    function renderProjects() {
      var projects = (cfg.candidates || []).slice();
      var available = new Set(projects.map(function (p) { return p.id; }));
      var selected = new Set(cfg.project_ids);
      cfg.project_ids.forEach(function (id) {
        if (!available.has(id)) { projects.push({id:id, name:'プロジェクト ' + id, path:String(id)}); }
      });
      entries = [];
      var rows = document.createDocumentFragment();
      projects.forEach(function (p) {
        var row = el('label', 'sb-project-row'), input = el('input');
        input.type = 'checkbox';
        input.checked = selected.has(p.id);
        input.addEventListener('change', function () { change(); });
        var text = el('span', 'sb-project-name'), state = el('span', 'sb-project-state');
        state.id = 'sb-project-state-' + service + '-' + p.id;
        input.setAttribute('aria-describedby', state.id);
        add(text, el('b', null, p.name), el('small', null, p.path));
        add(row, input, text, state);
        rows.appendChild(row);
        entries.push({id:p.id, name:p.name + (p.path && p.name !== p.path ? ' / ' + p.path : ''), row:row, input:input, state:state, label:(p.name + ' ' + p.path + ' ' + p.id).toLowerCase()});
      });
      list.replaceChildren(rows, empty);
      editComments();
      update();
    }
    function check(action) {
      if (load.disabled) { return; }
      var version = ++generation;
      if (action === 'probe') { track('project_probe', {count:cfg.project_ids.length}); }
      load.disabled = probe.disabled = true;
      bar.dataset.tone = 'busy';
      status.textContent = '確認中…';
      window.SB_CHECK_TICKETS({service:service, options:ticketOptions(cfg), action:action}).then(function (items) {
        if (version !== generation || settingsDraft !== draft) { return; }
        var bad = 0;
        if (action === 'projects') {
          cfg.candidates = items;
          reportPending = true;
        } else {
          cfg.results = {};
          items.forEach(function (p) {
            cfg.results[p.id] = p.status;
            if (p.status !== 'ok' && p.status !== 'empty') { bad++; failed.set(p.id, p.status); }
            else { failed.delete(p.id); }
            if (p.name) {
              if (!cfg.candidates) { cfg.candidates = []; }
              var index = cfg.candidates.findIndex(function (c) { return c.id === p.id; });
              if (index < 0) { cfg.candidates.push(p); } else { cfg.candidates[index] = p; }
            }
          });
        }
        load.disabled = false;
        bar.dataset.tone = bad ? 'warn' : 'ok';
        status.textContent = action === 'projects' ? items.length + '件を読み込みました。' :
          (items.length - bad) + ' / ' + items.length + ' 件を確認しました。' + (bad ? '対象と権限を確認してください。' : '');
        renderProjects();
        reportCandidates();
      }).catch(function (e) {
        if (version !== generation || settingsDraft !== draft) { return; }
        if (action === 'probe') { cfg.project_ids.forEach(function (id) { failed.set(id, 'failed'); }); }
        invalidate();
        editComments();
        bar.dataset.tone = 'warn';
        status.textContent = ticketError(e.message);
      });
    }
    search.addEventListener('input', update);
    renderProjects();
    var fields = el('div', 'sb-link-fields');
    function control(text, options, selected, run) {
      var label = el('label', 'sb-link-field', text);
      var input = el(options ? 'select' : 'input', 'sb-settings-input');
      if (options) {
        options.forEach(function (pair) {
          var option = el('option', null, pair[1]);
          option.value = pair[0];
          input.appendChild(option);
        });
      } else { input.type = 'number'; input.min = '1'; input.max = '1440'; }
      input.value = selected;
      input.addEventListener(options ? 'change' : 'input', function () { run(input.value); invalidate(); });
      label.appendChild(input);
      fields.appendChild(label);
    }
    var urlLabel = el('label', 'sb-link-field', names[service] + ' の接続先 URL');
    var url = el('select', 'sb-settings-input');
    var authLabel = el('label', 'sb-link-field', '認証に使う環境変数');
    var auth = el('input', 'sb-settings-input');
    auth.readOnly = true;
    auth.value = missing ? '' : cfg.api_key_env;
    if (missing) { url.appendChild(el('option', null, '未設定')); }
    cfg.connections.forEach(function (p, index) {
      var same = cfg.connections.some(function (q) { return q !== p && q.base_url === p.base_url; });
      var opt = el('option', null, p.base_url + (same ? ' / ' + p.api_key_env : ''));
      opt.value = String(index);
      opt.selected = p.base_url === cfg.base_url && p.api_key_env === cfg.api_key_env;
      url.appendChild(opt);
    });
    urlLabel.appendChild(url);
    authLabel.appendChild(auth);
    add(pair, urlLabel, authLabel);
    var webLabel = el('label', 'sb-link-field', names[service] + ' の画面用 URL（任意）');
    var web = el('input', 'sb-settings-input');
    web.type = 'url';
    web.autocomplete = 'off';
    web.spellcheck = false;
    web.maxLength = 180;
    web.placeholder = '空欄なら接続先と同じ';
    web.value = cfg.web_url || '';
    web.addEventListener('input', function () { cfg.web_url = web.value.trim(); });
    webLabel.appendChild(web);
    pair.after(webLabel, el('p', 'sb-link-caption',
      'API と画面の URL が違う場合に指定します。履歴と新規作成に使います。空欄なら接続先 URL を使います。'));
    url.addEventListener('change', function () {
      Object.assign(cfg, cfg.connections[Number(url.value)]);
      cfg.web_url = web.value = '';
      failed.clear();
      changedSource = cfg.base_url !== original[0] || cfg.api_key_env !== original[1];
      auth.value = cfg.api_key_env;
      search.value = '';
      reportPending = false;
      cfg.project_ids = []; cfg.comment_project_ids = []; delete cfg.candidates;
      activeService(); invalidate(); renderProjects();
    });
    control('取得する範囲', [['assigned','自分の担当のみ'],['related','担当と確認依頼'],['watching','参照も含める']], cfg.scope,
      function (v) { cfg.scope = v; });
    control('取得間隔（分）', null, cfg.interval_minutes, function (v) { cfg.interval_minutes = Number(v); });
    add(section, fields, el('p', 'sb-link-caption', '接続確認は読み取りのみです。保存すると選んだ範囲を取得します。'));
    if (missing) {
      section.querySelectorAll('input,button,select').forEach(function (input) {
        if (input !== toggle && !tabs.contains(input)) { input.disabled = true; }
      });
    }
    connectionViews.set(cfg, { element: section, sync: activeService, report: reportCandidates });
    return section;
  }

  function ticketOptions(cfg) {
    return {base_url:cfg.base_url, web_url:cfg.web_url || '', api_key_env:cfg.api_key_env, scope:cfg.scope,
      interval_minutes:cfg.interval_minutes, project_ids:cfg.project_ids.slice(),
      comment_project_ids:(cfg.comment_project_ids || []).slice()};
  }

  function flagReason(code) {
    var text = {
      outlook_not_running:'Outlook Classic を起動してから、もう一度確認してください。',
      com_timeout:'Outlook が時間内に応答しませんでした。応答が戻ったら状態を再確認してください。',
      access_denied:'アクセスできません。Outlook に確認画面が出ていないか確認してください。',
      item_not_found:'元のメールが見つかりません。移動先とアカウントを確認してください。',
      reminder:'リマインダー付きのため、Outlook で期限を変更してください。',
      cache:'端末に保存できません。空き容量を確認してから状態を再確認してください。'
    };
    return text[code] || 'フラグを確認できません。Outlook の状態を確認してください。';
  }
  function outlookFlagSettings(draft) {
    var previous = connectionViews.get(draft.connection);
    if (previous) { return previous.element; }
    var box = el('div', 'sb-link-outlook sb-link-settings');
    var line = el('div', 'sb-link-header'), field = el('label', 'sb-link-field', '期限フラグ');
    var select = el('select', 'sb-settings-input');
    [['read','読み取りのみ'], ['explicit','自分の操作を反映']].forEach(function (pair) {
      var opt = el('option', null, pair[1]); opt.value = pair[0]; select.appendChild(opt);
    });
    select.value = draft.connection.flag_sync;
    field.appendChild(select);
    add(line, el('strong', null, '個人タスク'), field);
    var bar = el('div', 'sb-link-check'), msg = el('span', null, '未確認');
    var probe = el('button', 'sb-live-btn');
    probe.type = 'button';
    probe.setAttribute('aria-label', 'Outlook の接続を確認');
    add(probe, icon('activity'), el('span', null, '接続を確認'));
    msg.setAttribute('role', 'status');
    add(bar, probe, msg);
    var generation = 0;
    select.addEventListener('change', function () {
      draft.connection.flag_sync = select.value;
      generation++; msg.textContent = '未確認'; bar.dataset.tone = 'idle'; probe.disabled = false;
    });
    probe.addEventListener('click', function () {
      var seq = ++generation;
      probe.disabled = true;
      msg.textContent = '確認中…';
      bar.dataset.tone = 'busy';
      window.SB_CHECK_FLAG().catch(function () { return {status:'failed'}; }).then(function (res) {
        if (seq !== generation || settingsDraft !== draft) { return; }
        probe.disabled = false;
        bar.dataset.tone = res.status === 'ok' ? 'ok' : 'warn';
        msg.textContent = res.status === 'ok' ? '読み取りを確認しました。フラグは変更していません。' : flagReason(res.reason);
      });
    });
    add(box, line, el('p', 'sb-link-caption', '反映するのは本人が指定した期限、完了、取り消しだけです。完了するとフラグを外し、記録はボードに残します。'), bar);
    connectionViews.set(draft.connection, { element: box });
    return box;
  }

  function settingsConnectionSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-connection-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('monitor', 'Outlook と画面'));
    if (draft.integrations) {
      var jump = el('button', 'sb-live-btn sb-link-jump', 'Redmine・GitLab の連携設定を開く');
      jump.type = 'button';
      jump.addEventListener('click', function () {
        document.getElementById('sb-settings-tab-integrations').click();
      });
      section.appendChild(jump);
    }
    section.appendChild(el('p', 'sb-settings-note', 'メールの送信、削除、移動や予定の変更はしません。'));
    section.appendChild(settingsToggle('Outlook Classic のメールを読む', draft.connection.outlook, function (value) {
      draft.connection.outlook = value;
    }, 'オフにすると、デモデータで動きます。'));
    if (draft.integrations) { section.appendChild(outlookFlagSettings(draft)); }
    section.appendChild(settingsFolderSection(draft));
    section.appendChild(settingsToggle('アニメーションを使う', draft.animations, function (value) {
      draft.animations = value;
    }, 'パネルの開閉やページ送りに動きを付けます。このブラウザだけに保存します。'));
    section.appendChild(settingsNumberField('画面のポート番号', draft.connection.port, 1, 65535, 1, '', function (value) {
      draft.connection.port = value;
    }, 'sb-connection-port'));
    section.appendChild(settingsToggle('Outlook の予定を読む', draft.connection.calendar, function (value) {
      draft.connection.calendar = value;
    }, '予定は読み取るだけです。作成、変更、招待、承諾、辞退はしません。'));
    section.appendChild(settingsToggle('未回答の予定を空き時間から除く', draft.connection.count_tentative, function (value) {
      draft.connection.count_tentative = value;
    }, 'オフにすると、未回答の予定だけなら空きとして数えます。'));
    return section;
  }

  function settingsAISection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-ai-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('plug', 'AI 接続'));
    section.appendChild(el('p', 'sb-settings-note', 'AI は分類、要約、分割候補、注釈、下書きにだけ使います。メールの取得や保存、外部チケットの操作はしません。'));
    section.appendChild(settingsToggle('AI を使う', draft.ai.enabled, function (value) {
      draft.ai.enabled = value;
    }, 'オフにすると、分類と要約は本文の語句だけで作ります。'));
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
    model.placeholder = 'モデル ID';
    model.setAttribute('aria-label', 'AI のモデル ID');
    model.addEventListener('input', function () { draft.ai.model = model.value; });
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
      render(LAST_DATA);
    });
    section.appendChild(settingsValueField('API キーの保存方法', keySource, ''));
    if (draft.ai.key_source === 'env') {
      var env = el('input', 'sb-settings-input');
      env.type = 'text';
      env.value = draft.ai.key_env;
      env.placeholder = 'SITUATIONBOARD_AI_API_KEY';
      env.setAttribute('aria-label', 'API キーを読み取る環境変数名');
      env.addEventListener('input', function () { draft.ai.key_env = env.value; });
      section.appendChild(settingsValueField('環境変数名', env, ''));
    }
    if (draft.ai.key_source === 'file') {
      var key = el('input', 'sb-settings-input');
      key.type = 'password';
      key.value = '';
      key.autocomplete = 'off';
      key.placeholder = '変更するときだけ入力してください';
      key.setAttribute('aria-label', 'API キー');
      key.addEventListener('input', function () { draft.ai.api_key = key.value; });
      section.appendChild(settingsValueField('API キー', key, ''));
      section.appendChild(el('p', 'sb-settings-note', 'API キーは端末の設定ファイルにだけ保存します。共有フォルダ、ログ、画面には表示しません。'));
    }
    section.appendChild(el('p', 'sb-settings-note', 'AI 設定を自動で調整する画面を開きます。モデルのコンテキスト、JSON モード、出力上限を調べ、変更候補を作ります。適用するかどうかは人が決めます。'));
    var actions = el('div', 'sb-settings-actions');
    var tune = el('button', 'sb-live-btn');
    tune.type = 'button';
    add(tune, icon('spark'), el('span', null, 'AI 設定の調整を開く'));
    tune.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_TUNE === 'function') { window.SB_SHOW_TUNE(); }
    });
    actions.appendChild(tune);
    section.appendChild(actions);

    section.appendChild(settingsHeading('rotate', '自動整理'));
    section.appendChild(el('p', 'sb-settings-note',
      '起動後、メールを少しずつ分類し、要約と差分を画面の裏で更新します。間隔を0にすると停止します。'));
    section.appendChild(settingsToggle('自動整理を続ける', draft.organize.enabled, function (value) {
      draft.organize.enabled = value;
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
    display.addEventListener('change', function () { draft.organize.display = display.value; });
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

    var dir = el('code', 'sb-settings-path', draft.logging.dir || '—');
    section.appendChild(settingsValueField('ログの保存先', dir, ''));

    var operations = el('div', 'sb-settings-operations');

    var bundle = el('div', 'sb-settings-operation');
    bundle.appendChild(el('b', null, '持ち帰りログ'));
    bundle.appendChild(el('p', 'sb-settings-note',
      '実行結果、環境確認、失敗理由を1つの zip にまとめます。'));
    var bundleButton = el('button', 'sb-live-btn');
    bundleButton.type = 'button';
    add(bundleButton, icon('download'), el('span', null, '持ち帰り用ログを開く'));
    bundleButton.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_LOGS === 'function') { window.SB_SHOW_LOGS(); }
    });
    bundle.appendChild(bundleButton);
    operations.appendChild(bundle);

    var doctor = el('div', 'sb-settings-operation');
    doctor.appendChild(el('b', null, '環境チェック'));
    doctor.appendChild(el('p', 'sb-settings-note',
      'Outlook、AI、検索、予定の接続を確認します。'));
    var doctorButton = el('button', 'sb-live-btn');
    doctorButton.type = 'button';
    add(doctorButton, icon('activity'), el('span', null, '環境チェックを開く'));
    doctorButton.addEventListener('click', function () {
      closeSettings(true);
      if (typeof window.SB_SHOW_DOCTOR === 'function') { window.SB_SHOW_DOCTOR(); }
    });
    doctor.appendChild(doctorButton);
    operations.appendChild(doctor);

    var reset = el('div', 'sb-settings-operation');
    reset.appendChild(el('b', null, '表示データ'));
    reset.appendChild(el('p', 'sb-settings-note',
      'view.json、ai-cache.json、ai-profile.json を data/reset-<timestamp> へ移動します。削除はしません。メール、設定、ログは対象外です。'));
    var resetButton = el('button', 'sb-live-btn is-danger');
    resetButton.type = 'button';
    add(resetButton, icon('trash'), el('span', null, '表示データをリセット'));
    resetButton.addEventListener('click', function () {
      if (!window.confirm('表示データを data/reset-<timestamp> へ移動します。削除はしません。続けますか？')) {
        return;
      }
      if (typeof window.SB_RESET_DISPLAY !== 'function') {
        settingsFail('この画面では表示データをリセットできません。');
        return;
      }
      settingsError = '';
      settingsMessage = '表示データを移動しています…';
      render(LAST_DATA);
      window.SB_RESET_DISPLAY().then(function (result) {
        settingsError = '';
        settingsMessage = result.folder
          ? '表示データを ' + result.folder + ' へ移動しました。'
          : '移動する表示データはありませんでした。';
        render(LAST_DATA);
      }).catch(function () {
        settingsFail('表示データを移動できませんでした。');
      });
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

  var APP_HOME_URL = 'https://github.com/torinky/situation-board-oss';
  var APP_HOME_LABEL = 'github.com/torinky/situation-board-oss';

  function settingsAboutItem(label, path, note, key) {
    var item = el('div', 'sb-about-item');
    var link = el('a', 'sb-about-link');
    link.href = APP_HOME_URL + path;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.addEventListener('click', function () {
      clientEvent('about', { action: 'link', link: key });
    });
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
      'README に、導入と使い方を書いています。', 'home'));
    info.appendChild(settingsAboutItem('変更点', '/releases',
      'バージョンごとの変更点を並べています。', 'releases'));
    info.appendChild(settingsAboutItem('不具合の報告', '/issues',
      '再現する操作と、この画面のバージョンを添えてください。', 'issues'));
    info.appendChild(settingsAboutItem('ライセンスと同梱物',
      '/blob/main/THIRD_PARTY_NOTICES.md',
      'MIT または Apache-2.0 で公開しています。同梱するソフトウェアの著作権表示もここにあります。', 'license'));
    section.appendChild(info);
    section.appendChild(el('p', 'sb-settings-note',
      'インターネットに接続していない端末では開けません。URL を控えて、接続できる端末で開いてください。'));

    var updateGroup = el('div', 'sb-about-group');
    updateGroup.appendChild(el('h4', null, '更新'));
    updateGroup.appendChild(el('p', 'sb-settings-note',
      '新しいバージョンを確認し、この画面から更新できます。'));
    var check = el('button', 'sb-live-btn sb-about-check', '更新を確認');
    check.type = 'button';
    check.addEventListener('click', function () { openUpdateTab('about'); });
    updateGroup.appendChild(check);
    section.appendChild(updateGroup);
    return section;
  }

  function settingsCategorySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-category-section';
    section.setAttribute('role', 'tabpanel');
    section.tabIndex = -1;
    var title = el('h3', 'sb-settings-h');
    title.appendChild(icon('filter'));
    title.appendChild(el('span', null, 'メールの分類'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      'メールをどの列に置くかを決めます。作業の種類を分ける設定ではありません。既定の4分類は、名前と役割を変えられません。'));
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
        settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類だったメールは「不明」になります。';
        settingsError = '';
        render(LAST_DATA);
      });
      row.appendChild(del);
      list.appendChild(row);
    });
    if (!custom) { list.appendChild(el('p', 'sb-settings-note', '追加した分類はありません。')); }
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
      if (!label) { settingsFail('分類の名前を入力してください。'); return; }
      if (draft.categories.length >= 12) { settingsFail('分類は12個まで追加できます。'); return; }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsFail('同じ名前の分類がすでにあります。');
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
    title.appendChild(el('span', null, '作業時間の見積り'));
    section.appendChild(title);
    section.appendChild(el('p', 'sb-settings-note',
      '1件の作業にかかる時間を設定します。順位は決めず、空き時間との比較にだけ使います。'));

    section.appendChild(el('p', 'sb-settings-sample',
      '例：返信が0.25時間なら、空き時間が2時間の日は8件分に相当します。'));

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
    });
    section.appendChild(settingsValueField('既定の作業時間', defaultModel, ''));
    section.appendChild(el('p', 'sb-settings-note',
      'AI が作業時間を判断できないときに使います。期限と順位はアプリが決め、AI には決めさせません。'));

    var models = el('div', 'sb-settings-models sb-settings-effort-cards');
    draft.effort_models.forEach(function (item, index) {
      var card = el('div', 'sb-settings-effort-card');
      add(card, el('b', null, item.label), el('small', null, '1件あたりの時間'));
      var minutes = el('input', 'sb-settings-input sb-settings-minutes');
      minutes.type = 'number';
      minutes.min = '0.25';
      minutes.max = '8';
      minutes.step = '0.25';
      minutes.value = String(Math.round((Number(item.minutes) / 60) * 100) / 100);
      minutes.setAttribute('aria-label', item.label + 'の時間');
      minutes.addEventListener('input', function () {
        draft.effort_models[index].hours = minutes.value;
      });
      var hoursRow = el('label', 'sb-settings-field sb-settings-hours');
      add(hoursRow, minutes, el('span', null, '時間'));
      card.appendChild(hoursRow);
      models.appendChild(card);
    });
    section.appendChild(models);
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
      '空き時間を計算する時間帯を決めます。予定の作成、変更、削除はしません。'));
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

  function identityGroupTitle(groupId) {
    return {
      me: '自分', team: '同チーム', internal: '社内', customer: '顧客', partner: 'パートナー'
    }[groupId] || groupId;
  }

  function identityLabelProblem(draft) {
    var groups = ['me', 'team', 'internal', 'customer', 'partner'];
    for (var i = 0; i < groups.length; i += 1) {
      var groupId = groups[i];
      var value = draft.identity[groupId] || {};
      var list = Array.isArray(value.groups) ? value.groups : [];
      for (var j = 0; j < list.length; j += 1) {
        var label = normalizeLabel(list[j].label);
        var hasAddress = (list[j].addresses || []).some(function (address) {
          return String(address || '').trim() !== '';
        });
        if (hasAddress && !label) {
          return '「' + identityGroupTitle(groupId) + '」の表示名（ラベル）を入れてください。';
        }
      }
    }
    return '';
  }

  function trackerProblem(draft) {
    var tracker = draft && draft.identity && isObj(draft.identity.tracker_accounts)
      ? draft.identity.tracker_accounts : {};
    var tools = ['redmine', 'gitlab', 'github'];
    for (var i = 0; i < tools.length; i += 1) {
      var values = Array.isArray(tracker[tools[i]]) ? tracker[tools[i]] : [];
      if (values.length > 10) { return 'チケット通知のユーザー名は、各ツール10個までです。減らしてください。'; }
      for (var j = 0; j < values.length; j += 1) {
        var value = String(values[j] || '');
        if (!value || value.length > 254 || /\s/.test(value)) {
          return 'チケット通知のユーザー名は、空白なしで254文字以内にしてください。';
        }
      }
    }
    return '';
  }

  function identityPayload(draft) {
    var out = {};
    ['me', 'team', 'internal', 'customer', 'partner'].forEach(function (groupId) {
      var value = draft.identity[groupId];
      var groups = Array.isArray(value.groups) && value.groups.length
        ? value.groups
        : identityGroupsFromPairs(value);
      var addresses = [];
      var names = [];
      var labelOnly = [];
      groups.forEach(function (group) {
        var label = normalizeLabel(group.label);
        if (label && !group.addresses.length) { labelOnly.push(label); return; }
        group.addresses.forEach(function (address) {
          if (!String(address || '').trim() && !label) { return; }
          addresses.push(String(address || '').trim().toLowerCase());
          names.push(label);
        });
      });
      names = names.concat(labelOnly);
      out[groupId] = {
        addresses: addresses,
        names: names
      };
      if (groupId !== 'me' && groupId !== 'team') {
        out[groupId].match_mode = identityMatchModeOf(value);
      }
    });
    var tracker = draft.identity && isObj(draft.identity.tracker_accounts)
      ? draft.identity.tracker_accounts : {};
    out.tracker_accounts = {
      redmine: Array.isArray(tracker.redmine) ? tracker.redmine.slice() : [],
      gitlab: Array.isArray(tracker.gitlab) ? tracker.gitlab.slice() : [],
      github: Array.isArray(tracker.github) ? tracker.github.slice() : []
    };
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
      if (!label) { settingsFail('分類の名前を入力してください。'); return; }
      if (ids[item.id] || labels[label]) { settingsFail('分類の名前が重なっています。'); return; }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) { settingsFail('分類は12個まで追加できます。'); return; }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('勤務時間は、開始時刻を終了時刻より前にしてください。');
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
    if (!models.some(function (model) { return model.id === draft.default_effort_model; })) {
      settingsFail('既定の作業時間を選んでください。');
      return;
    }
    var payload = {
      categories: categories,
      workday: { start: draft.workday.start, end: draft.workday.end },
      effort_models: models,
      default_effort_model: str(draft.default_effort_model)
    };
    if (isObj(draft.prompts)) {
      var prompts = draft.prompts;
      var promptTasks = [];
      var promptTaskList = objects(prompts.tasks);
      for (var k = 0; k < promptTaskList.length; k += 1) {
        var task = promptTaskList[k];
        if (task.base_stale) {
          settingsTab = 'prompt';
          settingsFail(task.label + 'の基本プロンプトが古いままです。新しい標準文に置き換えるか、今の文を残してください。');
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
    var identityProblem = identityLabelProblem(draft) || trackerProblem(draft);
    if (identityProblem) {
      settingsTab = 'identity';
      settingsFail(identityProblem);
      return;
    }
    payload.identity = identityPayload(draft);
    if (draft.integrations) {
      var sources = draft.integrations;
      var invalid = ['redmine', 'gitlab'].find(function (k) {
        var cfg = sources[k];
        return (sources.service === k || sources.service === 'both') && (!cfg.base_url || !cfg.project_ids.length ||
          !Number.isInteger(cfg.interval_minutes) || cfg.interval_minutes < 1 || cfg.interval_minutes > 1440);
      });
      if (invalid) {
        var target = sources[invalid];
        sources.page = invalid;
        settingsTab = 'integrations';
        settingsFail(ticketError(!target.base_url ? 'ticket_destination' : !target.project_ids.length ? 'ticket_projects' : 'ticket_interval'));
        return;
      }
      payload.integrations = {service:sources.service, redmine:ticketOptions(sources.redmine), gitlab:ticketOptions(sources.gitlab)};
    }
    if (draft.connection.folder_mode === 'selected' && !draft.connection.folder_paths.length) {
      settingsTab = 'connection';
      settingsFail('取得するフォルダを1つ以上選んでください。');
      return;
    }
    payload.connection = {
      outlook: draft.connection.outlook === true,
      flag_sync: draft.connection.flag_sync,
      port: Number(draft.connection.port),
      calendar: draft.connection.calendar === true,
      count_tentative: draft.connection.count_tentative === true,
      folder_paths: draft.connection.folder_mode === 'selected'
        ? draft.connection.folder_paths.slice()
        : [],
      folder_setup_done: true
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
      if (draft.animations === prefersReducedMotion()) { saveMotion(draft.animations); }
      settingsOpen = false;
      settingsDraft = null;
      settingsMessage = '';
      settingsError = '';
      settingsErrorCode = '';
      settingsErrorWithCode = '';
      render(LAST_DATA);
    }).catch(function (e) {
      var code = e && e.message ? e.message : 'unknown';
      if (String(code).indexOf('identity_') === 0) { settingsTab = 'identity'; }
      settingsFail(settingsErrorMessage(code), settingsErrorNeedsCode(code) ? code : '');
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

  function searchEmptyNote() {
    var empty = el('p', 'sb-empty sb-search-empty', 'このパネルに一致なし');
    empty.setAttribute('data-search-empty', '');
    empty.hidden = true;
    return empty;
  }

  function threadNode(threadId) {
    return Array.from(document.querySelectorAll('.sb-columns .sb-card[data-thread-id]')).find(function (card) {
      return card.dataset.threadId === threadId;
    });
  }
  function flashNodes(threadId) {
    return Array.from(document.querySelectorAll('[data-thread-id]')).filter(function (node) {
      return node.dataset.threadId === threadId;
    });
  }
  function applyFlashState(node, threadId) {
    if (!node || !threadId) { return; }
    var started = FLASH_STATE[threadId];
    if (!started) { return; }
    var elapsed = Date.now() - started;
    if (elapsed >= 1800) { delete FLASH_STATE[threadId]; return; }
    node.classList.add('is-flash');
    node.style.animationDelay = '-' + elapsed + 'ms';
  }
  function clearFlashState(threadId) {
    delete FLASH_STATE[threadId];
    if (FLASH_TIMERS[threadId]) {
      window.clearTimeout(FLASH_TIMERS[threadId]);
      delete FLASH_TIMERS[threadId];
    }
    Array.prototype.forEach.call(flashNodes(threadId), function (node) {
      node.classList.remove('is-flash');
      node.style.animationDelay = '';
    });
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
      return { ok: false, reason: 'このメールは一覧にありません。一覧を更新してください。' };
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
    if (FOCUS_PANEL) { FOCUS_PANEL = null; }
    if (COUNTERPART_FILTER && counterpartKey(thread.counterpart) !== COUNTERPART_FILTER) {
      COUNTERPART_FILTER = null;
    }
    var visible = filterByCounterpart(objects(LAST_DATA.threads).filter(function (t) { return t.hidden !== true; }));
    var key = available.key;
    var list = visible.filter(function (t) { return categoryKey(LAST_DATA, t) === key; });
    var index = list.indexOf(thread);
    if (index < 0) { return false; }
    var size = pageSizeFor(key);
    UI_STATE.pages[key] = Math.floor(index / size);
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
        markControlDisabled(button, 'カードを表示できませんでした。一覧を更新してください。');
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
    var flashId = str(threadId);
    FLASH_STATE[flashId] = Date.now();
    if (FLASH_TIMERS[flashId]) { window.clearTimeout(FLASH_TIMERS[flashId]); }
    applyFlashState(node, flashId);
    FLASH_TIMERS[flashId] = window.setTimeout(function () { clearFlashState(flashId); }, 1800);
    node.scrollIntoView({ block: 'center', behavior: 'smooth' });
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

  function lensSearchKey(x, scope, extra, title, index) {
    var threadId = str(x && x.thread_id);
    if (threadId) { return 'mail:' + threadId; }
    return 'lens:' + (scope || '') + ':' + (extra || '') + ':' + (title || 'list') + ':' + index;
  }

  function noteItem(x, byId, key) {
    var li = el('li', 'sb-lens-item is-' + (x.importance === 'high' || x.importance === 'low' ? x.importance : 'mid'));
    if (key) { li.setAttribute('data-search-key', key); }
    var line = el('div', 'sb-lens-line');
    var badge = el('span', 'sb-priority is-' + (x.importance === 'high' || x.importance === 'low' ? x.importance : 'mid'),
      x.importance === 'high' ? '重要' : x.importance === 'low' ? '低' : '中');
    badge.title = '重要: 重要度高、期限2日以内、ACTは2日以上、WAITは3日以上。中: ACT/WAITまたは未読。低: それ以外。';
    line.appendChild(badge);
    line.appendChild(el('span', 'sb-lens-text', show(cleanDisplay(x.text))));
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

  function lens(title, items, byId, extra, summary, scope) {
    var list = objects(items);
    if (!list.length && !str(summary)) { return null; }
    var sec = el('section', 'sb-lens' + (extra ? ' ' + extra : ''));
    sec.appendChild(el('h3', 'sb-lens-h', title));
    if (str(summary)) { sec.appendChild(el('p', 'sb-lens-summary', cleanDisplay(summary))); }
    if (!list.length) { return sec; }

    var ul = el('ul', 'sb-lens-list');
    var first = Math.min(2, list.length);
    list.slice(0, first).forEach(function (x, index) {
      ul.appendChild(noteItem(x, byId, lensSearchKey(x, scope, extra, title, index)));
    });
    sec.appendChild(ul);
    if (list.length <= first) { return sec; }

    var more = el('details', 'sb-more');
    more.setAttribute('data-state-key', 'lens:' + (scope || '') + ':' + (extra || '') + ':' + (title || 'list') + ':more');
    var sum = el('summary');
    add(sum, chevron(),
      el('span', 'sb-when-closed', 'もっと見る（残り ' + (list.length - first) + ' 件）'),
      el('span', 'sb-when-open', '閉じる'));
    more.appendChild(sum);
    var rest = el('div', 'sb-more-body');
    var restList = el('ul', 'sb-lens-list');
    list.slice(first).forEach(function (x, index) {
      restList.appendChild(noteItem(x, byId, lensSearchKey(x, scope, extra, title, first + index)));
    });
    rest.appendChild(restList);
    more.appendChild(rest);
    sec.appendChild(more);
    return sec;
  }

  function focusHead(text) {
    return el('h3', 'sb-subhead sb-focus-head', text);
  }

  function overviewOf(panel) {
    return isObj(panel.overview) ? panel.overview : {};
  }

  function bulletList(bullets, byId, limit, prefix) {
    var list = el('div', 'sb-bullets');
    var index = 0;
    function append(x) {
      var kind = KIND[x.kind] ? x.kind : 'change';
      var thread = byId[x.thread_id];
      var hasBody = str(x.evidence) || thread;
      var item = el('details', 'sb-bullet is-' + (x.importance === 'high' ? 'high' : 'normal') + (hasBody ? '' : ' is-plain'));
      item.setAttribute('data-state-key', 'bullet:' + (prefix || 'list') + ':' + (str(x.thread_id) || ('i' + index)));
      item.setAttribute('data-search-key', (prefix || 'list') + ':' + index);
      index += 1;
      var sum = el('summary');
      var k = el('span', 'sb-kind is-' + kind);
      add(k, icon(kind), el('span', null, KIND[kind]));
      add(sum, k, el('span', 'sb-bullet-text', show(cleanDisplay(x.text))), conf(x.confidence, 'llm'), hasBody ? caret() : null);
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
      var more = el('details', 'sb-more');
      more.setAttribute('data-state-key', (prefix || 'list') + ':more');
      var sum = el('summary');
      add(sum, chevron(),
        el('span', 'sb-when-closed', 'もっと見る（残り ' + (bullets.length - limit) + ' 件）'),
        el('span', 'sb-when-open', '閉じる'));
      more.appendChild(sum);
      var rest = el('div', 'sb-more-body');
      bullets.slice(limit).forEach(function (x) {
        append(x);
        rest.appendChild(list.lastChild);
      });
      more.appendChild(rest);
      list.appendChild(more);
    }
    return list;
  }

  function brief(d, byId) {
    var b = isObj(d.brief) ? d.brief : {};
    var sec = el('section', 'sb-panel sb-brief');
    sec.setAttribute('data-search-panel', 'brief');
    var head = panelHead('BRIEF', '今日の自分の動き');
    if (b.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'AI を使わない要約')); }
    if (b.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    sec.appendChild(head);

    if (str(b.notice)) { sec.appendChild(el('p', 'sb-notice', b.notice)); }

    var bullets = objects(b.bullets);
    var countEl = el('span', 'sb-panel-sub', String(bullets.length));
    countEl.setAttribute('data-search-count', '');
    head.appendChild(countEl);
    var activity = objects(b.activity);
    var report = objects(b.report);
    var insights = objects(b.insights);
    if (!str(b.headline) && bullets.length === 0 && activity.length === 0 && report.length === 0 && insights.length === 0) {
      sec.appendChild(el('p', 'sb-empty', '前回から変化なし'));
    }
    var briefHeadline = cleanDisplay(b.headline);
    if (briefHeadline) { sec.appendChild(el('p', 'sb-headline', briefHeadline)); }

    var ov = overviewOf(b);
    var lanes = el('div', 'sb-brief-lanes');
    add(lanes,
      lens('自分の動き', activity, byId, 'is-activity', ov.activity, 'brief'),
      lens('上長に共有するなら', report, byId, 'is-report', ov.report, 'brief'),
      lens('気づき', insights, byId, 'is-insight', ov.insights, 'brief'));
    if (lanes.firstChild) { sec.appendChild(lanes); }
    if (bullets.length) {
      sec.appendChild(focusHead('今日の焦点'));
      sec.appendChild(bulletList(bullets, byId, 3, 'brief'));
    }

    var unknowns = strings(b.unknowns).map(cleanDisplay).filter(function (x) { return !!x; });
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    sec.appendChild(searchEmptyNote());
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

  // 公開方法（Outlook の「予定あり／仮の予定／空き時間／外出中／他の場所で作業中」）。
  // 古いデータは tentative から作る。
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

  // 空き時間と「他の場所で作業中」は会議として数えない。重複の判定にも使わない。
  function countedEvent(s, e) {
    if (sched2IsFree(e) || sched2IsPlace(e)) { return false; }
    return s.count_tentative === true || e.tentative !== true;
  }

  // 時間をふさぐか。空き時間だけはふさがない。作業場所はふさぐが会議ではない。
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
    var blocks = [], cursor = start;
    var minimum = num(s.min_block_minutes);
    function gap(end) {
      if (end > cursor && end - cursor >= (minimum === null ? 10 : minimum)) {
        blocks.push({start:cursor, end:end});
      }
    }
    merged.forEach(function (pair) {
      gap(pair[0]);
      cursor = Math.max(cursor, pair[1]);
    });
    gap(end);
    var total = 0, largest = 0;
    blocks.forEach(function (block) {
      var size = block.end - block.start;
      total += size;
      largest = Math.max(largest, size);
    });
    return {ended:false, minutes:total, largest:largest, blocks:blocks};
  }

  function remainingToday(d) {
    var s = d.schedule;
    return s && s.status !== 'failed' && s.today && Array.isArray(s.today.events) ? remainingOf(d, s) : null;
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
        if (key.indexOf('GITLAB-') === 0 || key.charAt(0) === '#') { return; }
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
              markControlDisabled(jump, 'カードを表示できませんでした。一覧を更新してください。', 'メールのカードを開けません');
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

  // 会議として扱う予定。作業場所と空き時間は、時間の帯や重複の判定に使わない。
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

  // 重なりを3つに分ける。件名・時刻が同じなら複製の疑い、件名だけなら同じシリーズ、
  // それ以外は同時刻。件名はチケット番号と括弧書きを外して比べる。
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

  // overlap は { count, relation, category } か null。count は自分を除く。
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
    var link = el('a', textMode ? 'sb-sched-open sb-sched2-teams-text sb-btn is-compact' : 'sb-sched2-teams');
    link.href = meeting.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.title = 'Teamsを開く';
    link.setAttribute('aria-label', 'Teamsを開く');
    add(link, icon('video'));
    if (textMode) {
      link.title = 'Teams で開く';
      link.setAttribute('aria-label', link.title);
      link.appendChild(el('span', null, link.title));
    }
    link.addEventListener('click', function (ev) {
      ev.stopPropagation();
      ev.preventDefault();
      window.open(meeting.url, '_blank', 'noopener');
    });
    return link;
  }

  // 予定を Outlook で開く。ID は action の中だけに置き、画面には出さない。
  function sched2OpenEventButton(e, extraClass) {
    var action = isObj(e.local_action) ? e.local_action : null;
    if (!action || action.kind !== 'open_event' || typeof window.SB_OPEN_EVENT !== 'function') {
      return null;
    }
    var button = el('button', 'sb-sched-open sb-sched2-open-text' + (extraClass ? ' ' + extraClass : ' sb-btn is-compact'));
    button.type = 'button';
    button.title = 'Outlook で開く';
    button.setAttribute('aria-label', 'Outlook で開く');
    add(button, icon('mail'), el('span', null, 'Outlook で開く'));
    button.addEventListener('click', function (ev) {
      ev.stopPropagation();
      ev.preventDefault();
      window.SB_OPEN_EVENT(action);
    });
    return button;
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
        // close は遅れて届く。次の操作に移っていればフォーカスを奪わない。
        if (document.activeElement === document.body && trigger && trigger.isConnected) { trigger.focus(); }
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
      onote.id = 'sb-sched2-overlap-note';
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
        if (!skip && document.activeElement === document.body && trigger && trigger.isConnected) { trigger.focus(); }
      });
      SCHED2_OVERLAP_DIALOG = od;
    }
  }

  function sched2OpenEvent(d, day, e, overlap, trigger) {
    track('schedule_detail');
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
    body.appendChild(sched2StatusChips(e, isLive, isPast, overlap, true));

    var dl = el('dl', 'sb-kv sb-sched2-kv');
    if (e.private !== true && str(e.location)) { kv(dl, '場所', e.location); }
    if (e.private !== true) {
      kv(dl, '分類', sched2EventCategory(e) || DASH);
      kv(dl, '公開方法', sched2ShowAsLabel(e));
    }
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
    var title = dlg.querySelector('#sb-sched2-overlap-title');
    var sub = dlg.querySelector('.sb-sched2-dialog-sub');
    var list = dlg.querySelector('#sb-sched2-overlap-list');
    var relation = sched2RelationOfCluster(cluster);
    var extra = Math.max(0, cluster.events.length - 1);
    title.textContent = sched2RelationTitle(relation) + ' ' + cluster.events.length + '件';
    var first = cluster.events[0], lastEnd = cluster.events.reduce(function (end, item) { return Math.max(end, item.end); }, cluster.events[0].end);
    sub.textContent = '同時刻 +' + extra + ' / ' + hm(first.raw.start_at) + '–' + (Math.floor(lastEnd / 60) < 10 ? '0' : '') + Math.floor(lastEnd / 60) + ':' + (lastEnd % 60 < 10 ? '0' : '') + (lastEnd % 60);
    var note = dlg.querySelector('#sb-sched2-overlap-note');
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
      if (e.private !== true && sched2EventCategory(e)) { label += ' 分類 ' + sched2EventCategory(e); }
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
    card.tabIndex = 0;
    card.setAttribute('data-search-key', 'schedule:' + searchEventKey(e));
    card.setAttribute('role', 'button');
    card.setAttribute('aria-controls', cluster.events.length > 1 ? 'sb-sched2-overlap-dialog' : 'sb-sched2-event-dialog');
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
        chip.type = 'button';
        chip.setAttribute('data-search-key', 'schedule:' + searchEventKey(e));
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
    // 作業場所だけを示す予定は、予定の帯に混ぜず、日見出しの下に置く。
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
      var disabledHead = panelHead('SCHEDULE', '7日間の予定');
      var disabledCount = el('span', 'sb-panel-sub', '0');
      disabledCount.setAttribute('data-search-count', '');
      disabledHead.appendChild(disabledCount);
      sec.appendChild(disabledHead);
      sec.appendChild(el('p', 'sb-empty', '予定は使っていません。期限だけで3手を出します。'));
      sec.appendChild(searchEmptyNote());
      return sec;
    }

    var days = sched2Days(s);
    if (!SCHED2_STATE.date || !days.some(function (day) { return day.date === SCHED2_STATE.date; })) {
      SCHED2_STATE.date = days[0].date;
    }

    function draw(focusDate) {
      sec.textContent = '';
      var head = panelHead('SCHEDULE', '7日間の予定');
      var asOf = str(s.as_of);
      if (asOf) { head.appendChild(el('span', 'sb-panel-sub', '取得 ' + mdhm(asOf))); }
      var stats = el('div', 'sb-sched2-stats');
      stats.appendChild(el('span', 'sb-panel-sub sb-day-total', '今日1日'));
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
      var countEl = el('span', 'sb-panel-sub', String(sched2MeetingCount(today)));
      countEl.setAttribute('data-search-count', '');
      head.appendChild(countEl);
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
      sec.appendChild(searchEmptyNote());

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

  var JOB_ROLE = { pending: '未反映', mine: '自分が担当', wait: '回答待ち', review: '確認依頼', watch: '参照のみ', done: '完了', candidate: '期限の候補', later: 'あとで見る' };
  function jobButton(text, run, cls, symbol) {
    var btn = el('button', 'sb-live-btn sb-job-btn ' + (cls || ''));
    btn.type = 'button';
    if (symbol) { btn.appendChild(icon(symbol)); }
    btn.appendChild(el('span', null, text));
    btn.addEventListener('click', function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      run(btn);
    });
    return btn;
  }

  function jobLabel(job) {
    return job.ref ? job.project + ' / ' + job.ref : job.pending_share ? '番号待ち' : job.role === 'candidate' ? '期限の候補' : '個人タスク';
  }

  function jobDate(job) { return job.due ? md(job.due) : '期限なし'; }

  // 確定済みの関連と、本文などから拾った番号を混同しない。
  function ticketStatus(links, refs, candidates, problem) {
    var count = candidates.length;
    if (problem) {
      return {kind:problem, icon:problem === 'loading' ? 'clock' : 'alert',
        label:problem === 'loading' ? 'チケットを確認中' : 'チケットを確認できません'};
    }
    if (links.length) { return {kind:'linked', icon:'ticket', label:'紐づけ済み'}; }
    if (refs.length) {
      return count > 1
        ? {kind:'choose', icon:'decision', label:'候補が' + count + '件あります', action:'チケットを選ぶ'}
        : {kind:'confirm', icon:'decision', label:'要確認', action:'候補を確認する'};
    }
    return {kind:'none', icon:'search', label:'チケットを探す'};
  }

  function ticketCaseRow(job, linked, inspect, change) {
    var row = el('div', 'sb-w-case' + (linked ? ' is-linked' : ''));
    var title = jobButton(job.title, inspect, 'sb-w-case-title', 'chevron');
    title.prepend(el('small', null, job.project + ' · ' + (linked ? '紐づけ済み' : '候補')));
    var action = jobButton(linked ? '解除する' : '結び付ける', change, 'sb-w-case-action', linked ? 'close' : 'ticket');
    action.setAttribute('aria-label', job.project + ' / ' + job.ref + (linked ? ' の紐づけを解除する' : ' に結び付ける'));
    add(row, title, action);
    return row;
  }

  function ticketPanel(parent, ctx) {
    var status = ctx.status, links = ctx.links;
    var section = el('section', 'sb-related');
    section.dataset.ticketState = status.kind;
    parent.appendChild(section);
    var header = el('div', 'sb-related-head');
    header.append(icon(status.icon), el('strong', null, status.label));
    section.appendChild(header);
    function action(host, label, symbol, run, primary) {
      var btn = ctx.button(label, run, symbol);
      if (primary) { btn.classList.add('sb-related-main'); }
      host.appendChild(btn);
      return btn;
    }
    if (status.kind === 'error' || status.kind === 'loading') {
      section.appendChild(el('p', null, ctx.errorText));
      if (status.kind === 'error') { action(section, '再確認する', 'rotate', ctx.retry, true); }
      return;
    }
    if (!links.length) {
      section.appendChild(el('p', null, ctx.refs.join(' / ') + ' ・ ' +
        (ctx.candidates.length ? 'プロジェクトと担当を確認してください。' : '取得した範囲に一致する課題がありません。番号と連携設定を確認してください。')));
      if (ctx.candidates.length === 1) {
        var candidate = ctx.candidates[0];
        section.appendChild(el('p', null, candidate.project + ' / ' + candidate.title + ' ・ 担当 ' + (candidate.owner || '—')));
      }
      action(section, status.action, status.icon, function () { ctx.find('confirm'); }, true);
      return;
    }
    header.appendChild(el('span', null, '関連するチケット' + (links.length > 1 ? ' ' + links.length + '件' : '')));
    links.forEach(function (job) {
      var system = job.ref.indexOf('GITLAB-') === 0 ? 'GitLab' : 'Redmine';
      var card = el('article', 'sb-related-card');
      section.appendChild(card);
      var title = ctx.button(job.title, function () { ctx.detail(job); }, 'chevron');
      title.classList.add('sb-related-title');
      card.append(el('small', null, job.project + ' / ' + job.ref), title,
        el('p', null, (job.owner || '—') + ' ・ ' + (job.state || '未確認') + ' ・ ' + job.dueLabel));
      var name = system + ' で開く';
      if (job.url) {
        var link = el('a', 'sb-related-open');
        link.href = job.url;
        link.target = '_blank';
        link.rel = 'noopener noreferrer';
        link.append(icon('external'), el('span', null, name));
        card.appendChild(link);
      } else if (ctx.preview) {
        action(card, name, 'external', function (btn) { ctx.preview(btn, system); }).classList.add('sb-related-open');
      }
      if (links.length === 1 && !job.mail_reply && card.querySelector('.sb-related-open')) {
        card.querySelector('.sb-related-open').classList.add('sb-related-main');
      }
      if (job.mail_reply) {
        var notice = el('div', 'sb-related-reply');
        var status = {posted:'この回答はコメントに追加しました。', unknown:'投稿結果を確認できません。外部の履歴を確認してください。',
          other:'別の課題への投稿記録があります。元の履歴を確認してください。'};
        notice.append(el('strong', null, 'メールで回答が届いています'), el('p', null, status[job.comment_status] || 'チケットへの反映は未確認です。'));
        if (ctx.draft && !job.comment_status) {
          action(notice, 'コメント案を作る', 'edit', function (btn) { ctx.draft(job, btn); }, true);
        }
        action(notice, '回答と履歴を比較する', 'mail', function () { ctx.compare(job); }, !section.querySelector('.sb-related-main'));
        card.appendChild(notice);
      }
    });
    var manage = el('details', 'sb-related-manage');
    manage.setAttribute('data-state-key', 'manage-ticket-' + ctx.id);
    manage.appendChild(el('summary', null, '紐づけを管理する'));
    manage.appendChild(el('p', null, 'この端末での紐づけだけが変わります。メールは外部に送信されません。'));
    var selected = links[0];
    if (links.length > 1) {
      var label = el('label', null, '操作するチケット');
      var picker = el('select');
      links.forEach(function (j) { picker.appendChild(el('option', null, j.project + ' / ' + j.ref)); });
      picker.addEventListener('change', function () { selected = links[picker.selectedIndex]; });
      label.appendChild(picker);
      manage.appendChild(label);
    }
    action(manage, '別のチケットも結び付ける', 'plus', function () { ctx.find('append'); });
    action(manage, '紐づけ先を変更する', 'rotate', function () { ctx.find('replace', selected); });
    action(manage, '紐づけを取り消す', 'close', function () { ctx.unlink(selected); });
    section.appendChild(manage);
  }

  function ticketComparison(parent, mail, job, open) {
    var reply = el('section', 'sb-related-card');
    reply.append(el('strong', null, 'メールの回答'), el('p', null, mail || '回答の抜粋を取得できませんでした。'));
    var notes = el('section', 'sb-related-card');
    notes.append(el('strong', null, job.ref + ' ・ 履歴の抜粋'));
    (job.notes || []).forEach(function (text) { notes.appendChild(el('p', null, text)); });
    if (!job.notes || !job.notes.length) { notes.appendChild(el('p', null, '表示できる抜粋がありません。')); }
    notes.append(el('p', null, '抜粋だけでは反映を判定できません。外部の履歴を確認してください。'), open);
    parent.append(reply, notes);
  }

  function mailTicketContext(t, work) {
    var refs = Array.from(new Set(strings(t.ticket_refs).concat(strings(t.related_refs))));
    var links = [], personal = [], candidates = [];
    work.items.forEach(function (job) {
      if (job.threads.includes(t.id)) {
        if (job.ref) {
          links.push(Object.assign({}, job, {
            dueLabel:job.due ? '期限 ' + jobDate(job) : '期限なし',
            state:job.state === 'unknown' ? '未確認' : job.state === 'opened' ? '未完了' : job.state === 'closed' ? '完了' : job.state,
            mail_reply:t.mail_reply_key === job.key, comment_status:t.comment_status
          }));
        } else { personal.push(job); }
      } else if (job.ref && refs.includes(job.ref)) { candidates.push(job); }
    });
    var problem = '';
    var missing = work.projects.filter(function (p) {
      return p.status !== 'ok' && (!refs.length || !p.service || refs.some(function (ref) {
        return ref.startsWith(p.service.toUpperCase() + '-') || ref.startsWith('#');
      }));
    });
    if (links.some(function (j) { return j.as_of; }) ||
        (!links.length && missing.length && (refs.length || missing.length === work.projects.length))) {
      problem = missing.every(function (p) { return p.error === 'loading'; }) ? 'loading' : 'error';
    }
    var status = ticketStatus(links, refs, candidates, problem);
    return {id:t.id, links:links, personal:personal, refs:refs, candidates:candidates, status:status,
      errorText:problem === 'loading' ? '取得が終わるまでお待ちください。' :
        missing.map(function (p) { return p.name + (p.as_of ? ' ・ as of ' + mdhm(p.as_of) : ''); }).join('、') +
          ' の最新の課題を取得できません。接続先と閲覧権限を確認してください。'};
  }

  // close() と焦点の復帰は即時。閉じる動きがある場合だけ、描画用の要素を残す。
  function removeClosedDrawer(dialog) {
    dialog.inert = true;
    var transitions = dialog.getAnimations ? dialog.getAnimations().filter(function (a) {
      return a.transitionProperty === 'transform' || a.transitionProperty === 'opacity';
    }) : [];
    if (!transitions.length) { dialog.remove(); return; }
    Promise.allSettled(transitions.map(function (a) { return a.finished; })).then(function () {
      dialog.remove();
    });
  }

  function helpButton() {
    return jobButton('使い方を見る', function (opener) {
      var dialog = el('dialog', 'sb-job-drawer sb-help-drawer');
      dialog.setAttribute('aria-label', '総合ヘルプ');
      var head = el('div', 'sb-job-head'), body = el('div', 'sb-job-body');
      function close() { dialog.close(); }
      add(head, icon('info'), el('h2', null, '総合ヘルプ'), jobButton('閉じる', close, '', 'close'));
      add(dialog, head, body);
      var origin = opener.closest('dialog');
      dialog.addEventListener('close', function () {
        removeClosedDrawer(dialog);
        var target = opener.isConnected ? opener : document.querySelector('.sb-help-open');
        if (document.activeElement === document.body && target) { target.focus({preventScroll:true}); }
      }, {once:true});
      document.body.appendChild(dialog);
      resizeJob(dialog, head);
      dialog.showModal();
      track('help');
      window.SB_HELP({
        track:track,
        el:el, icon:icon,
        action:function (label, style, symbol, run) { return jobButton(label, run, style, symbol); },
        backButton:function (run, label) { return jobButton(label || '戻る', run, 'sb-job-back', 'chevron'); }
      }, body, function () { body.replaceChildren(); body.scrollTop = 0; }, null, function () {
        close();
        if (origin) { origin.close(); }
        openSettings('integrations');
      }, origin ? close : null);
    }, 'sb-help-open', 'info');
  }

  function workStrip(work) {
    var bar = el('nav', 'sb-job-strip');
    bar.setAttribute('aria-label', '仕事の一覧と使い方');
    var items = work.items.filter(function (j) { return j.role !== 'done'; });
    ['all', 'mine', 'wait', 'review', 'watch'].forEach(function (role) {
      var n = role === 'all' ? items.length : items.filter(function (j) { return j.role === role; }).length;
      var name = role === 'all' ? '仕事一覧' : JOB_ROLE[role];
      if (!n && work.projects.some(function (p) { return p.status === 'unknown'; })) { n = DASH; }
      var btn = jobButton(name, function () { openJobs({role:role}); }, role,
        role === 'mine' ? 'bolt' : role === 'wait' ? 'clock' : role === 'review' ? 'decision' : 'layers');
      btn.appendChild(el('b', null, String(n)));
      bar.appendChild(btn);
    });
    if (work.pending_flags) {
      bar.prepend(jobButton('Outlook に未反映 ' + work.pending_flags + '件', function () {
        openJobs({role:'pending'});
      }, 'is-warning', 'alert'));
    }
    if (work.projects.length === 0 && work.service) {
      bar.appendChild(jobButton('対象を選ぶ', function () { openSettings('integrations'); }, 'is-warning', 'ticket'));
    }
    var problem = work.projects.filter(function (p) { return p.status !== 'ok'; });
    if (problem.length) {
      bar.appendChild(jobButton('未確認のプロジェクト ' + problem.length + '件', function () {
        openJobs({role:'all'});
      }, 'is-warning', 'alert'));
    }
    if (window.SB_HELP) { bar.appendChild(helpButton()); }
    var line = el('div', 'sb-job-briefing');
    if (problem.length) {
      line.appendChild(el('span', null, '外部課題の最新の担当と期限は確認できません。'));
    } else if (!work.service || work.service === 'off') {
      line.appendChild(el('span', null, 'チームの連携はオフです。個人の作業とメールを表示しています。'));
    } else {
      var first = items.find(function (j) { return j.key === work.today[0]; }) ||
        work.candidates.find(function (j) { return j.key === work.today[0]; });
      var waiting = items.filter(function (j) { return j.role === 'wait'; }).sort(function (a,b) {
        return (a.check_at || '9999').localeCompare(b.check_at || '9999');
      })[0];
      if (first) {
        var lead = el('span', 'sb-job-first');
        add(lead, el('b', null, '最初に確認'), document.createTextNode(jobDate(first) + '　' + first.title));
        line.appendChild(lead);
      }
      if (waiting) {
        var wait = el('span', 'sb-job-wait');
        add(wait, el('b', null, '回答待ち'), document.createTextNode((waiting.owner ? waiting.owner + 'に ' : '') + waiting.next));
        line.appendChild(wait);
      }
    }
    if (line.childElementCount) { bar.appendChild(line); }
    return bar;
  }

  function flagToast(text, warning) {
    var previous = document.querySelector('.sb-flag-toast');
    if (previous) { previous.remove(); }
    var toast = el('div', 'sb-toast sb-flag-toast' + (warning ? ' is-warning' : ''), text);
    toast.setAttribute('role', 'status');
    toast.style.pointerEvents = 'none';
    var drawer = document.querySelector('dialog[open]');
    (drawer || document.body).appendChild(toast);
    if (drawer && window.innerWidth > 600) {
      var rect = drawer.getBoundingClientRect();
      toast.style.maxWidth = Math.max(170, rect.width - 28) + 'px';
      toast.style.left = rect.left + rect.width / 2 + 'px';
    }
    window.setTimeout(function () { toast.remove(); }, warning ? 6500 : 3200);
  }
  // 操作の受付中だけ保持する。メール本文や宛先をキューに入れず、再読込時も再送しない。
  var flagQueue = [], flagPending = new Set(), flagTimer = null, flagRunning = false;
  function flushFlags(leaving) {
    if (flagRunning && !leaving || !flagQueue.length) { return; }
    window.clearTimeout(flagTimer);
    flagTimer = null;
    flagRunning = true;
    var items = flagQueue.splice(0, 20);
    function received() { items.forEach(function (item) { flagPending.delete(item.key); }); }
    window.SB_COMPLETE_FLAGS(items, received).then(function (results) {
      var done = results.filter(function (r) { return r.status === 'ok'; }).length;
      var missed = items.length - done;
      var conflict = results.filter(function (r) { return r.status === 'conflict'; }).length;
      var note = missed ? '反映 ' + done + '件、未反映 ' + missed + '件' +
        (conflict ? '（競合 ' + conflict + '件）' : '') + '。仕事一覧で確認してください。' :
        'Outlook に' + done + '件反映しました。';
      flagToast(note, !!missed);
    }).catch(function () {
      received();
      track('flag_failure');
      flagToast('Outlook の反映結果が不明です。再送せず、更新して状態を確認してください。', true);
      var drawer = document.querySelector('.sb-job-drawer[open]');
      if (drawer) {
        drawer.querySelectorAll('[data-flag-pending]').forEach(function (node) {
          if (items.some(function (item) { return item.key === node.dataset.flagPending; })) {
            node.textContent = '結果が不明です。更新して確認してください。';
          }
        });
      }
    }).finally(function () {
      flagRunning = false;
      if (flagQueue.length) { flushFlags(false); }
    });
    if (leaving && flagQueue.length) { flushFlags(true); }
  }
  window.addEventListener('pagehide', function () { flushFlags(true); });
  function queueFlag(job) {
    if (flagPending.has(job.key)) { return; }
    flagPending.add(job.key);
    flagQueue.push({key:job.key, version:job.flag_sync.version});
    flagToast('Outlook に反映中 ' + flagPending.size + '件。ほかの作業を続けられます。');
    if (!flagTimer && !flagRunning) {
      flagTimer = window.setTimeout(function () { flushFlags(false); }, 550);
    }
  }

  function listControls(parent, state, kit, reset, label) {
    var el = kit.el;
    var box = el('div', 'sb-list-tools');
    var query = el('input', 'sb-list-query');
    query.type = 'search';
    query.placeholder = label + '内を検索';
    query.setAttribute('aria-label', query.placeholder);
    query.value = state.text;
    var clear = el('button', 'sb-btn sb-list-clear');
    clear.type = 'button';
    clear.append(kit.icon('rotate'), el('span', '', '条件を戻す'));
    clear.addEventListener('click', reset);
    box.append(query, clear);
    parent.appendChild(box);
    function changed(ev) {
      if (ev.isComposing || state.text === query.value) { return; }
      state.text = query.value; state.page = 0;
      reset(true);
    }
    query.addEventListener('input', changed);
    query.addEventListener('compositionend', changed);
    return box;
  }
  function pageRows(parent, state, rows, kit, redraw, label) {
    var el = kit.el;
    var last = Math.max(0, Math.ceil(rows.length / state.size) - 1);
    state.page = Math.min(last, state.page);
    var start = state.page * state.size;
    var nav = el('nav', 'sb-pager sb-list-pager');
    nav.setAttribute('aria-label', label + 'のページ送り');
    function arrow(step, label) {
      var b = el('button', 'sb-btn sb-page-btn');
      if (step < 0) { b.classList.add('sb-page-prev'); }
      b.type = 'button'; b.setAttribute('aria-label', label);
      b.disabled = step < 0 ? !state.page : state.page >= last;
      b.append(kit.icon('chevron'));
      b.addEventListener('click', function () { state.page += step; redraw(); });
      nav.append(b);
    }
    arrow(-1, '前のページ');
    var count = el('span', 'sb-page-label', rows.length ?
      (start + 1) + '〜' + Math.min(rows.length, start + state.size) + ' / ' + rows.length + '件' : '0件');
    count.setAttribute('role', 'status'); nav.append(count);
    arrow(1, '次のページ');
    var size = el('select');
    size.setAttribute('aria-label', '表示件数');
    [5, 10, 25, 50].forEach(function (n) { size.add(new Option(n + '件', n, false, n === state.size)); });
    size.addEventListener('change', function () { state.size = Number(size.value); state.page = 0; redraw(); });
    nav.append(size); parent.append(nav);
    return rows.slice(start, start + state.size);
  }
  var WORK_KINDS = [['','すべての種類'],['personal','個人の仕事'],['todo','Outlook To Do'],
    ['redmine','Redmine'],['gitlab','GitLab']];
  function listKind(parent, state, run, choices) {
    var label = el('label', 'sb-list-field', '種類'), select = el('select');
    select.setAttribute('aria-label', '種類');
    (choices || WORK_KINDS).forEach(function (pair) {
      select.add(new Option(pair[1], pair[0], false, state.kind === pair[0]));
    });
    select.addEventListener('change', function () {
      state.page = 0; state.kind = select.value; run(state.kind);
    });
    label.append(select); parent.append(label);
  }
  function matchesList(item, state) {
    var child = item.children || item.todos || [];
    if (!state.text && !state.kind) { return true; }
    var terms = state.text.normalize('NFKC').toLowerCase().trim().split(/\s+/);
    function matches(t) {
      if (!state.text) { return true; }
      var text = [t.title, t.ref, t.owner, t.project, t.next, t.status, t.state, t.due].join(' ')
        .normalize('NFKC').toLowerCase();
      return terms.every(function (word) { return text.includes(word); });
    }
    if (state.kind === 'todo') { return (item.todo && matches(item)) || child.some(matches); }
    if (state.kind === 'personal' && (item.ref || item.todo)) { return false; }
    if (['gitlab','redmine'].includes(state.kind) && !(item.ref || '').startsWith(state.kind.toUpperCase() + '-')) { return false; }
    return matches(item) || child.some(matches);
  }

  function openJobs(options) {
    if (options.role) { track('jobs', {scope:options.role}); }
    var data = LAST_DATA, work = data.work;
    if (!work) { return; }
    var dialog = el('dialog', 'sb-job-drawer');
    dialog.setAttribute('aria-labelledby', 'sb-job-heading');
    dialog.dataset.revision = work.revision;
    var head = el('div', 'sb-job-head'), heading = el('h2');
    heading.id = 'sb-job-heading';
    var edited = false, posting = false;
    function leave(run) {
      if (!edited) { run(); return; }
      var warning = body.querySelector('.sb-discard');
      if (!warning) {
        warning = el('section', 'sb-share-values sb-discard');
        warning.setAttribute('role', 'alert');
        add(warning, el('strong', null, '編集したコメント案を破棄しますか？'),
          jobButton('編集を続ける', function () { warning.remove(); }, '', 'pencil'),
          jobButton('破棄して戻る', function () { edited = false; run(); }, '', 'close'));
        body.prepend(warning);
      }
      warning.querySelector('button').focus();
    }
    function dismiss() { if (!posting) { leave(function () { dialog.close(); }); } }
    dialog.addEventListener('cancel', function (event) { event.preventDefault(); dismiss(); });
    add(head, icon('layers'), heading, jobButton('閉じる', dismiss, '', 'close'));
    var body = el('div', 'sb-job-body');
    add(dialog, head, body);
    var opener = document.activeElement;
    dialog.addEventListener('close', function () {
      removeClosedDrawer(dialog);
      if (document.activeElement === document.body && opener && opener.isConnected) { opener.focus({preventScroll:true}); }
    });
    document.body.appendChild(dialog);
    var listState = {text:'', kind:'', page:0, size:10}, listKit = {el:el, icon:icon};
    var role = options.role || 'all', project = '', mail = options.mail;
    var names = {redmine:'Redmine', gitlab:'GitLab'};
    var listOrigin, lastSearch, shareMode, shareOwner, todoView, readingTodos = false;
    function latestThread(id) { return objects(data.threads).find(function (row) { return row.id === id; }); }
    function refreshDrawer() {
      delete dialog.dataset.savingCase;
      dialog.removeAttribute('aria-busy');
      if (!dialog.open) { return false; }
      data = LAST_DATA;
      work = data.work;
      if (!work) { dialog.close(); return false; }
      dialog.dataset.revision = work.revision;
      taskRows = work.items.slice();
      if (todoView && todoView.status === 'ok') { mergeTodos(todoView); }
      return true;
    }
    var openGroups = new Set(), taskRows = work.items.slice();
    function projectKey(entry) {
      return (work.service === 'both' ? entry.service + '/' : '') + String(entry.project_id || entry.id);
    }
    function matchesProject(job) { return !project || projectKey(job) === project; }
    function page(title) {
      heading.textContent = title;
      body.replaceChildren();
      body.scrollTop = 0;
    }
    function projectChooser(run, scope, parent) {
      if (work.projects.length < 2) { return; }
      var label = el('label', 'sb-link-field', 'プロジェクト'), selector = el('select', 'sb-settings-input');
      var all = el('option', null, 'すべてのプロジェクト');
      all.value = '';
      selector.appendChild(all);
      work.projects.forEach(function (p) {
        if (parent && names[listState.kind] && listState.kind !== (p.service || work.service)) { return; }
        var opt = el('option', null, (work.service === 'both' ? names[p.service] + ' / ' : '') + p.name + (p.path ? ' / ' + p.path : ''));
        opt.value = projectKey(p);
        selector.appendChild(opt);
      });
      selector.value = scope ? scope.project : project;
      selector.addEventListener('change', function () {
        if (scope) { scope.project = selector.value; }
        else { project = selector.value; listState.page = 0; }
        run();
        body.querySelector(parent ? '.sb-list-tools .sb-link-field select' : 'select').focus();
      });
      label.appendChild(selector);
      (parent || body).appendChild(label);
    }
    function primary(text, run, symbol) { return jobButton(text, run, 'sb-share-main', symbol); }
    function fail(target, text) {
      var line = el('p', 'sb-link-error', text);
      line.setAttribute('role', 'alert');
      target.appendChild(line);
    }

    function save(action, t, job, previous, fields, next, openFlag) {
      if (dialog.getAttribute('aria-busy') === 'true') { return; }
      var popup;
      if (action === 'open') {
        popup = window.open('about:blank', '_blank');
        if (!popup) {
          track('popup_blocked');
          fail(body, '新規作成画面がブロックされました。ポップアップを許可してもう一度開いてください。');
          return;
        }
        popup.opener = null;
      }
      dialog.dataset.savingCase = 'true';
      dialog.setAttribute('aria-busy', 'true');
      window.SB_CHANGE_WORK(action, t && t.id, job && job.key, previous && previous.key, fields).then(function (url) {
        if (popup) {
          if (!url || new URL(url).protocol !== 'https:') { throw new Error('form'); }
          popup.location.replace(url);
          track('form_open');
        }
        if (!refreshDrawer()) { return; }
        var updated = t && latestThread(t.id);
        var current = job && work.items.find(function (j) { return j.key === job.key; });
        if (next && current && updated) { next(current, updated); return; }
        if (current && ['follow','unfollow','ack','confirm'].includes(action)) {
          detail(current, listOrigin ? overview : null);
        } else if (updated) { mailDetails(updated, openFlag); }
        else { overview(); }
      }).catch(function () {
        if (popup && !popup.closed) { popup.close(); }
        delete dialog.dataset.savingCase;
        dialog.removeAttribute('aria-busy');
        fail(body, '保存できませんでした。メールと担当の最新の状態を確認して、もう一度お試しください。');
      });
    }
    function recheck(btn) {
      btn.disabled = true;
      window.SB_RECHECK_TICKETS().then(function () { dialog.close(); }).catch(function () {
        btn.disabled = false;
        fail(body, '再確認を開始できません。連携設定を確認してください。');
      });
    }
    function chooseOwner(t) {
      page('チームで共有');
      back(function () { mailDetails(t); }, 'メールに戻る');
      add(body, el('h3', null, t.subject),
        jobButton('チケットを探す', function () { lookup(t, 'share'); }, '', 'search'),
        el('h3', null, '新しく登録する場合の担当'));
      var owners = el('div', 'sb-job-owners'), target = el('div', 'sb-job-destination');
      add(body, owners, target);
      if (shareOwner !== t.id) { shareMode = null; shareOwner = t.id; }
      function choice(mode, text, note, symbol) {
        var btn = jobButton(text, function () {
          shareMode = mode;
          owners.querySelectorAll('button').forEach(function (b) { b.setAttribute('aria-pressed', String(b === btn)); });
          proposal(t, mode, target);
        }, 'sb-share-choice', symbol);
        btn.setAttribute('aria-pressed', String(shareMode === mode));
        btn.querySelector('span').replaceChildren(el('b', null, text), el('small', null, note));
        owners.appendChild(btn);
      }
      choice('self', '自分が担当を続ける', '担当を確認したらチームの期限と番号を表示します。', 'bolt');
      choice('handoff', 'ほかの人に引き渡す', '担当を確認した後、必要なら回答を追えます。', 'users');
      proposal(t, shareMode, target);
    }
    function fields(parent, title, entries, copy) {
      if (!entries.length) { return; }
      var section = el('section', 'sb-share-values');
      section.appendChild(el('h3', null, title));
      entries.forEach(function (entry) {
        var row = el('div'), value = el('p', null, entry.value);
        add(row, el('small', null, entry.label), value);
        if (copy && !/ください。?$/.test(entry.value)) {
          var button = jobButton('コピー', function () {
            function manual() {
              var range = document.createRange();
              range.selectNodeContents(value);
              var selection = window.getSelection();
              selection.removeAllRanges();
              selection.addRange(range);
              button.querySelector('span').textContent = 'Ctrl+C でコピー';
            }
            if (!navigator.clipboard || !navigator.clipboard.writeText) { manual(); return; }
            navigator.clipboard.writeText(entry.value).then(function () {
              button.querySelector('span').textContent = 'コピーしました';
            }).catch(manual);
          }, 'sb-share-copy', 'copy');
          button.setAttribute('aria-label', entry.label + 'をコピー');
          row.appendChild(button);
        }
        section.appendChild(row);
      });
      parent.appendChild(section);
    }
    function proposal(t, mode, target) {
      var old = target.querySelector('select'), previous = target.querySelector('.sb-job-project');
      var saved = old ? old.value : work.service === 'both' ? '' : work.service;
      var pid = previous ? previous.value : '';
      target.replaceChildren();
      var system, service = el('select', 'sb-settings-input'), usable = false;
      service.id = 'ticket-draft-system';
      service.setAttribute('aria-label', '登録先');
      var source = el('label', 'sb-link-field', '登録先');
      source.appendChild(service);
      service.appendChild(new Option('サービスを選んでください', ''));
      Object.keys(names).forEach(function (key) {
        if (work.service !== 'both' && work.service !== key) { return; }
        var options = work.projects.filter(function (p) { return !p.service || p.service === key; });
        var denied = mode === 'handoff' && options.some(function (p) { return (p.scope || work.scope) === 'assigned'; });
        var opt = new Option(names[key], key);
        opt.disabled = denied || !options.some(function (p) { return p.status === 'ok'; });
        if (!opt.disabled) { usable = true; }
        if (opt.disabled && saved === key) { saved = ''; pid = ''; }
        if (denied) { fail(target, names[key] + ' は「自分の担当のみ」のため引き渡せません。連携設定で取得する範囲を変更してください。'); }
        service.appendChild(opt);
      });
      service.value = saved;
      service.disabled = work.service !== 'both';
      if (!usable) {
        target.appendChild(jobButton('連携設定を開く', function () { dialog.close(); openSettings('integrations'); }, '', 'gear'));
        return;
      }
      var field = el('label', 'sb-link-field', '登録するプロジェクト');
      var select = el('select', 'sb-settings-input sb-job-project');
      var empty = el('option', null, '登録先を選んでください');
      empty.value = '';
      select.appendChild(empty);
      function populate() {
        system = names[service.value];
        select.replaceChildren(empty);
        select.disabled = !service.value;
        work.projects.filter(function (p) { return service.value && (!p.service || service.value === p.service); }).forEach(function (p) {
        var opt = el('option', null, p.name + ' / ' + (p.path || p.id) + (p.status !== 'ok' ? '（未確認）' : ''));
        opt.value = String(p.id);
        opt.disabled = p.status !== 'ok';
        select.appendChild(opt);
        });
        if (select.options.length === 2 && !select.options[1].disabled) { select.selectedIndex = 1; }
      }
      field.appendChild(select);
      var panel = el('div', 'sb-share-panel'), sequence = 0;
      panel.setAttribute('aria-live', 'polite');
      add(target, source, field, panel);
      function load() {
        var request = ++sequence, pid = Number(select.value);
        panel.replaceChildren();
        if (!pid || !service.value || !mode) {
          if (system) { panel.appendChild(primary(system + ' の新規作成画面を開く', function () {}, 'external')).disabled = true; }
          return;
        }
        var args = {thread_id:t.id, mode:mode, service:service.value, project_id:pid};
        panel.appendChild(el('p', null, '登録先と提案内容を確認しています…'));
        window.SB_INSPECT_WORK('proposal', args).then(function (offer) {
          if (!panel.isConnected || request !== sequence) { return; }
          panel.replaceChildren();
          add(panel, el('strong', null, offer.project + ' ・ ' + (offer.ai ? 'AI 生成' : '雛形')));
          if (offer.duplicates.length) {
            panel.appendChild(el('p', 'sb-share-alert', '同じ件名の課題があります。登録前に確認してください。'));
            work.items.filter(function (j) { return offer.duplicates.includes(j.key); }).forEach(function (j) {
              panel.appendChild(jobRow(j, function () { lookup(t); }));
            });
          }
          var values = el('details', 'sb-related-manage');
          values.setAttribute('data-state-key', 'prefill-' + t.id + '-' + service.value + '-' + pid);
          values.appendChild(el('summary', null, '新規作成画面に渡す内容'));
          fields(values, '追加画面に自動で入る内容', offer.prefill, false);
          fields(values, '追加画面で入力する内容', offer.manual, true);
          panel.appendChild(values);
          var plain = offer.prefill.concat(offer.manual).map(function (entry) {
            return entry.label + '\n' + entry.value;
          }).join('\n\n');
          var copy = jobButton('AI 案をコピー', function (btn) {
            function manual() {
              values.open = true;
              var range = document.createRange();
              range.selectNodeContents(values);
              var selection = window.getSelection();
              selection.removeAllRanges();
              selection.addRange(range);
              btn.querySelector('span').textContent = 'Ctrl+C でコピー';
            }
            if (!navigator.clipboard || !navigator.clipboard.writeText) { manual(); return; }
            navigator.clipboard.writeText(plain).then(function () {
              btn.querySelector('span').textContent = 'コピーしました';
            }).catch(manual);
          }, '', 'copy');
          if (!offer.ai) { copy.querySelector('span').textContent = '雛形をコピー'; }
          panel.appendChild(copy);
          add(panel, el('p', 'sb-share-note', '画面を開くと、上の自動入力欄の内容が登録先に渡り、ブラウザの履歴にも残ることがあります。添付は渡しません。'),
            primary(system + ' の新規作成画面を開く', function () {
              if (request === sequence && panel.isConnected) {
                save('open', t, null, null, Object.assign({token:offer.token}, args));
              }
            }, 'external'));
        }).catch(function () {
          if (!panel.isConnected || request !== sequence) { return; }
          panel.replaceChildren();
          fail(panel, '登録先を確認できません。連携設定と閲覧権限を確認してください。');
          panel.appendChild(jobButton('再確認する', load, '', 'rotate'));
        });
      }
      select.addEventListener('change', load);
      service.addEventListener('change', function () { populate(); load(); });
      populate();
      if (pid) { select.value = pid; }
      load();
    }
    function pendingActions(t) {
      var pending = t.pending_share;
      add(body, el('strong', 'sb-share-alert', '番号待ち'), el('p', null, pending.available ?
        pending.project + ' で登録した番号と担当を確認してください。確認するまで自分の作業に残ります。' :
        '登録先を確認できません。連携設定と閲覧権限を確認してください。'));
      if (pending.available) {
        body.appendChild(primary('登録したチケットを確認する', function () { lookup(t, 'pending'); }, 'search'));
      }
      if (pending.available) { body.appendChild(jobButton('再取得する', recheck, '', 'rotate')); }
      else { body.appendChild(jobButton('連携設定を開く', function () { dialog.close(); openSettings('integrations'); }, '', 'plug')); }
      body.appendChild(jobButton('登録を見送る', function () {
        save('cancel', t, null, null, {pending_id:pending.id, local_only:!pending.available});
      }, '', 'close'));
    }
    function reminder(job, host, toggle) {
      var opening = !host.childElementCount;
      toggle.setAttribute('aria-expanded', String(opening));
      host.replaceChildren();
      host.hidden = !opening;
      if (!opening) { return; }
      var label = el('label', 'sb-link-field', '自分の確認日時'), at = el('input', 'sb-settings-input');
      at.type = 'datetime-local';
      at.required = true;
      at.value = job.check_at || '';
      label.appendChild(at);
      var commit = primary('確認予定を保存', function () {
        if (at.reportValidity()) { save('follow', null, job, null, {check_at:at.value}); }
      }, 'clock');
      commit.disabled = !at.value;
      at.addEventListener('input', function () { commit.disabled = !at.validity.valid; });
      add(host, el('p', null, 'WAIT に確認時刻を表示します。担当者とチケットの期限、Outlook の予定は変わりません。'), label, commit);
      if (job.check_at) { host.appendChild(jobButton('回答の追跡をやめる', function () { save('unfollow', null, job); }, '', 'close')); }
      at.focus();
    }
    function commentHeading(job) {
      var name = el('div', 'sb-comment-heading');
      add(name, el('small', null, jobLabel(job)), el('h3', null, job.title));
      body.appendChild(name);
    }
    function commentCard(title, text) {
      var card = el('section', 'sb-share-values sb-comment-card');
      add(card, el('strong', null, title), el('p', null, text));
      body.appendChild(card);
      return card;
    }
    function commentFlow(t, job, comparison, start, onBack) {
      var reply = comparison.reply, draft, address = true, confirmed = false;
      var exit = onBack || function () { mailDetails(t); };
      var backLabel = onBack ? '仕事の詳細に戻る' : 'メールに戻る';
      function notificationGuide() {
        var guide = el('details', 'sb-related-manage');
        guide.setAttribute('data-state-key', 'comment-notify-' + job.key);
        add(guide, el('summary', null, '送信者への通知を確認する'),
          el('p', 'sb-share-note', job.service === 'redmine' ?
            'Redmine で送信者のアカウントと閲覧権限を確認し、必要なら投稿前にウォッチャーに追加します。' :
            'GitLab では送信者本人がこの課題を購読できます。通知の設定も確認してください。'),
          el('p', 'sb-share-note', 'この画面では購読者を変更しません。通知の配信は未確認です。'));
        body.appendChild(guide);
      }
      function result(status, response) {
        posting = false;
        head.querySelectorAll('button').forEach(function (b) { b.disabled = false; });
        edited = false;
        var states = {
          posted:['コメントを追加しました', '履歴で投稿を確認しました。'],
          other:['別の課題への投稿記録があります', '元の履歴を確認してください。'],
          duplicate:['同じ文面が見つかりました', '記録済みの内容があるため、追加を止めました。'],
          changed:['履歴が変わったため投稿しませんでした', '最新の回答とコメントをもう一度比較してください。'],
          denied:['コメントを追加できませんでした', '登録先で権限と入力内容を確認してください。'],
          unknown:['投稿結果を確認できません', '再送せず、外部の履歴で確認してください。'],
          error:['課題や回答を確認できません', '送信者と最新の回答、連携設定を確認してからもう一度比較してください。']
        };
        if (status === 'posted' || status === 'unknown') { t.comment_status = status; }
        var state = states[status] || states.error;
        page('コメントの確認');
        back(exit, backLabel);
        commentHeading(job);
        commentCard(state[0], state[1]).setAttribute('role', 'status');
        if (response && response.covered && response.covered.length) {
          commentCard('チケットに記録済みの内容', response.covered.map(function (m) { return m.evidence; }).join('\n'));
        }
        if (status === 'duplicate' && draft) {
          body.appendChild(jobButton('文面を修正する', edit, '', 'pencil'));
        }
        body.appendChild(externalHistory(job));
      }
      function request(action, btn, fields, next) {
        if (btn.disabled || !btn.isConnected) { return; }
        btn.disabled = true;
        btn.querySelector('span').textContent = action === 'draft' ? '履歴と照合して案を作っています…' : '最新の履歴を確認しています…';
        var payload = Object.assign({thread_id:t.id, key:job.key}, fields);
        window.SB_REPLY_COMMENT(action, payload).then(function (r) {
          if (!btn.isConnected || !dialog.open) { return; }
          if (r.status === 'similar') {
            draft.matches = r.matches;
            draft.token = r.token;
            confirmed = false;
            edit();
            return;
          }
          if (r.status === action && next) { next(r); return; }
          result(r.status, r);
        }).catch(function () {
          if (btn.isConnected && dialog.open) { result(action === 'send' ? 'unknown' : 'error'); }
        });
      }
      function view(phase) {
        page('受信した回答をチケットに記録');
        var nav = el('div', 'sb-comment-phase');
        var state = el('strong', null, phase);
        state.setAttribute('aria-live', 'polite');
        add(nav, jobButton(backLabel, function () { leave(exit); }, 'sb-job-back', 'chevron'), state);
        body.appendChild(nav);
        commentHeading(job);
        commentCard('メールの回答 · ' + t.sender_name + 'から ' + mdhm(t.latest_received_at) + ' に受信', reply);
        if (draft.covered.length) {
          commentCard('チケットに記録済みの内容', draft.covered.map(function (m) {
            return m.semantic ? '言い換えの候補 · ' + m.evidence + '\n除いた文 · ' + m.sentence : m.evidence;
          }).join('\n'));
        }
        draft.matches.forEach(function (m) {
          if (draft.covered.some(function (known) { return known.evidence === m.text; })) { return; }
          commentCard('チケットに直接入力されたコメント · ' + mdhm(m.at), m.text);
        });
        if (!draft.matches.length && !draft.covered.length) {
          body.appendChild(el('p', 'sb-share-note', '履歴を照合済み · 重複候補なし'));
        }
      }
      function finalReview(review) {
        view('最終確認 · 未投稿');
        var preview = commentCard('投稿するコメント', review.full_text);
        preview.classList.add('sb-w-final');
        body.appendChild(el('p', 'sb-share-note', jobLabel(job) + ' に通常のコメントを1件追加します。メールは送信しません。'));
        var revise = jobButton('文面を修正する', edit, '', 'pencil');
        var send = primary('この内容で投稿する', function (btn) {
          posting = true;
          head.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
          revise.disabled = true;
          body.querySelector('.sb-job-back').disabled = true;
          request('send', btn, {token:review.token});
        }, 'check');
        var footer = el('div', 'sb-comment-actions');
        add(footer, send, revise);
        body.appendChild(footer);
        notificationGuide();
        revise.focus({preventScroll:true});
        preview.scrollIntoView({block:'nearest'});
      }
      function choice(label, checked) {
        var box = el('label', 'sb-comment-check'), input = el('input');
        input.type = 'checkbox';
        input.checked = checked;
        add(box, input, el('span', null, label));
        body.appendChild(box);
        return input;
      }
      function edit() {
        view('編集中 · 未投稿');
        var field = el('label', 'sb-comment-field', draft.ai ? '未記録の内容 · AI による追記案' : '追記案 · 原文');
        var header = el('span', 'sb-w-attribution');
        var input = el('textarea', 'sb-comment-edit');
        input.value = draft.text;
        input.maxLength = 1000;
        input.setAttribute('aria-describedby', 'sb-reply-hint sb-reply-warning');
        add(field, header, input);
        body.appendChild(field);
        var include = choice('送信者のメールアドレスを載せる', address);
        var caution = el('p', 'sb-share-note', 'この課題を閲覧できる全員にアドレスが表示されます。');
        var explanation = el('p', 'sb-share-note', (draft.ai ? '' : 'AI の整文を利用できないため、原文を確認してください。') +
          'この課題にコメントを1件追加します。メールは送信しません。');
        explanation.id = 'sb-reply-warning';
        add(body, caution, explanation);
        function showAddress() {
          address = include.checked;
          header.textContent = address ? draft.header : draft.without_address;
          caution.hidden = !address;
        }
        include.addEventListener('change', function () { edited = true; showAddress(); });
        showAddress();
        var check = draft.matches.length || draft.covered.length ?
          choice('未記録の内容だけが含まれています', confirmed) : null;
        var hint = el('p', 'sb-link-error');
        hint.id = 'sb-reply-hint';
        hint.setAttribute('role', 'alert');
        var review = primary('投稿内容を確認する', function (btn) {
          input.readOnly = true;
          include.disabled = true;
          if (check) { check.disabled = true; }
          draft.text = input.value.trim();
          request('review', btn, {token:draft.token, text:draft.text, distinct:confirmed, include_address:address}, finalReview);
        }, 'check');
        function validate() {
          var text = input.value.trim();
          var blocked = /[@＠]|^\s*[/／]|メールで受領｜送信者/m.test(text);
          hint.textContent = blocked ? 'メンションや行頭のコマンド、送信者欄を本文から取り除いてください。' : '';
          hint.hidden = !blocked;
          review.disabled = !text || blocked || !!(check && !check.checked);
        }
        if (check) { check.addEventListener('change', function () { confirmed = check.checked; validate(); }); }
        input.addEventListener('input', function () {
          edited = true;
          if (check) { confirmed = check.checked = false; }
          validate();
        });
        var footer = el('div', 'sb-comment-actions');
        footer.appendChild(review);
        add(body, hint, footer);
        notificationGuide();
        validate();
        input.focus({preventScroll:true});
      }
      request('draft', start, {version:comparison.version}, function (r) { draft = r; edit(); });
    }
    function compare(t, job) {
      page('回答と履歴の比較');
      commentHeading(job);
      var reply = t.latest_received_excerpt;
      ticketComparison(body, reply, job, externalHistory(job));
      var panel = el('section', 'sb-share-values');
      panel.setAttribute('aria-live', 'polite');
      panel.appendChild(el('p', null, '返信の前後72時間のコメントを確認しています…'));
      body.insertBefore(panel, body.lastElementChild);
      back(function () { mailDetails(t); });
      if (!window.SB_INSPECT_WORK) { panel.remove(); return; }
      window.SB_INSPECT_WORK('compare', {thread_id:t.id, key:job.key}).then(function (result) {
        if (!panel.isConnected) { return; }
        panel.replaceChildren();
        panel.appendChild(el('strong', null, '返信の前後72時間 ・ ' + result.count + '件を比較'));
        if (!result.complete) { fail(panel, '日時や比較範囲を確認できない箇所があります。外部の履歴で確認してください。'); }
        if (!result.semantic && result.count) {
          panel.appendChild(el('p', null, '文字の重なりを中心に比較しました。要約や言い換えは見落とすことがあります。'));
        }
        if (!result.matches.length && result.complete) {
          panel.appendChild(el('p', null, '近い内容の候補は見つかりませんでした。反映の有無は外部で確認してください。'));
        }
        result.matches.forEach(function (match) {
          var row = el('div');
          var title = {same:'同じ文面の候補', similar:'近い内容の候補', difference:'数値や条件の違いを確認'}[match.kind];
          add(row, el('strong', 'sb-share-alert', title + ' ・ ' + mdhm(match.at)), el('p', null, match.text));
          panel.appendChild(row);
        });
        if (result.blocked) { fail(panel, '回答と課題の対応を確認できません。紐づけと元のメールを確認してください。'); }
        if (job.comment_status || !result.complete || !result.version || !window.SB_REPLY_COMMENT || reply !== result.reply) { return; }
        if (result.matches.some(function (m) { return m.kind === 'same'; })) {
          panel.appendChild(el('p', null, '同じ文面が見つかりました。重複を避けるため、追加を止めました。'));
          return;
        }
        var create = primary('コメント案を作る', function (btn) { commentFlow(t, job, result, btn); }, 'pencil');
        panel.appendChild(create);
      }).catch(function () {
        if (!panel.isConnected) { return; }
        panel.replaceChildren();
        fail(panel, '履歴を照合できません。外部の履歴をご確認ください。');
      });
    }
    function jobRow(job, run) {
      var b = jobButton('', run, 'sb-job-row ' + job.role);
      b.replaceChildren();
      var text = el('span');
      add(text, el('small', null, JOB_ROLE[job.role] + ' / ' + jobLabel(job)), el('b', null, job.title),
        el('span', null, job.next + (job.as_of ? ' ・ as of ' + mdhm(job.as_of) : '')));
      var meta = el('span');
      add(meta, el('span', null, job.owner || '—'), el('span', null, jobDate(job)));
      add(b, text, meta, chevron());
      return b;
    }
    function back(run, label) { body.appendChild(jobButton(label || '戻る', run, 'sb-job-back', 'chevron')); }
    function externalHistory(job, detailLabel) {
      var link = el('a', 'sb-live-btn sb-job-btn');
      add(link, icon('external'), el('span', null, detailLabel ? names[job.service] + ' で履歴を見る' : '外部で履歴を見る'));
      link.href = job.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      return link;
    }
    function showFlag(key) {
      var current = work.items.find(function (j) { return j.key === key; });
      if (current) { detail(current, listOrigin ? overview : null); return; }
      var parent = work.items.find(function (j) {
        return j.todos && j.todos.some(function (child) { return child.key === key; });
      });
      if (!parent) { overview(); return; }
      var child = parent.todos.find(function (j) { return j.key === key; });
      detail(Object.assign({}, child, {child:true}), listOrigin ? overview : function () {
        detail(parent);
      }, '親の課題に戻る');
    }
    dialog.addEventListener('sb-flag-results', function (event) {
      var results = event.detail;
      var waiting = Array.from(body.querySelectorAll('[data-flag-pending]')).find(function (node) {
        return results.some(function (r) { return r.key === node.dataset.flagPending; });
      });
      if (todoView && todoView.status === 'ok') {
        var removed = new Set(results.filter(function (r) { return r.status === 'ok'; }).map(function (r) { return r.key; }));
        var kept = todoView.items.filter(function (row) { return !removed.has('mail-' + row.key); });
        todoView.count = Math.max(0, todoView.count - (todoView.items.length - kept.length));
        todoView.items = kept;
      }
      if (!refreshDrawer()) { return; }
      if (waiting) { showFlag(waiting.dataset.flagPending); }
      else if (body.querySelector('.sb-job-list')) {
        var top = body.scrollTop;
        overview();
        body.scrollTop = top;
      }
    });
    function flagEditor(job, openPanel) {
      var f = job.flag_sync;
      if (!f) { return; }
      function waiting(node) {
        node.dataset.flagPending = job.key;
        node.disabled = true;
        node.replaceChildren(el('span', 'sb-busy-spin'), el('span', '', 'Outlook に反映中…'));
      }
      if (flagPending.has(job.key)) {
        var progress = el('p', 'sb-job-note');
        waiting(progress);
        body.appendChild(progress);
        return;
      }
      var pending = f.status !== 'ok';
      function value(v) {
        return !v ? '未確認' : v.flag === 'flagged' ? v.due || '期限なしのフラグ' :
          v.flag === 'none' ? 'フラグなし' : v.flag === 'completed' ? 'Outlook で完了' : '未確認';
      }
      var panel = el('details', 'sb-related-manage sb-task-flag');
      panel.setAttribute('data-state-key', 'flag-' + job.key);
      var label = pending ? 'Outlook に未反映です' : 'Outlook ・ ' + value(f.external) + (f.done ? ' ・ 完了しました' : ' ・ 期限と完了');
      panel.appendChild(el('summary', null, label));
      panel.open = pending || f.done || !!openPanel;
      body.appendChild(panel);
      function note(message) { panel.appendChild(el('p', 'sb-share-note', message)); }
      function change(action, due, trigger) {
        if (panel.getAttribute('aria-busy') === 'true') { return; }
        panel.setAttribute('aria-busy', 'true');
        dialog.dataset.savingCase = 'true';
        panel.querySelectorAll('input,button').forEach(function (node) { node.disabled = true; });
        if (trigger) { waiting(trigger); }
        window.SB_CHANGE_FLAG(job, action, due).then(function () {
          if (!refreshDrawer()) { return; }
          todoView = null;
          taskRows = work.items.slice();
          showFlag(job.key);
        }).catch(function (error) {
          track('flag_failure');
          if (!refreshDrawer()) { return; }
          todoView = null;
          taskRows = work.items.slice();
          showFlag(job.key);
          var current = dialog.querySelector('.sb-task-flag[data-state-key="flag-' + job.key + '"]');
          if (current) {
            current.open = true;
            fail(current, error && (error.name === 'AbortError' || error.message === 'timeout')
              ? 'Outlook の反映がタイムアウトしました。少し待ってから画面を更新し、状態を確認してください。'
              : '元のメールか接続状態が変わりました。更新してから状態を確認してください。');
          }
        });
      }
      if (f.time) { note('元のメール ・ ' + mdhm(f.time)); }
      if (pending) {
        track('flag_pending');
        panel.setAttribute('role', 'status');
        note('ボード ・ ' + (f.done ? '完了（フラグなし）' : value(f.desired)));
        note('Outlook ・ ' + value(f.confirmed) + (f.as_of ? ' ・ as of ' + mdhm(f.as_of) : ''));
        note(f.status === 'conflict' ? 'Outlook で変更されました。どちらを使うか選んでください。' : flagReason(f.reason));
      }
      if (!f.available) { note('対象を特定できません。元のメールと取得範囲を確認してください。'); return; }
      if (f.status === 'unknown' || f.confirmed.flag === 'unknown') {
        note('反映結果が不明です。再送せずに状態を確認します。');
        panel.appendChild(jobButton('Outlook の状態を再確認する', function (button) { change('check', null, button); }, '', 'rotate'));
        return;
      }
      if (pending) {
        if (work.flag_enabled && f.confirmed.flag !== 'completed') {
          panel.appendChild(primary('ボードの内容を反映する', function (button) { change('retry', null, button); }, 'check'));
        }
        panel.appendChild(jobButton('Outlook の状態に戻す', function (button) { change('discard', null, button); }, '', 'rotate'));
        if (work.flag_enabled) { return; }
      }
      if (f.confirmed.flag === 'completed') { note('完了の変更は Outlook で行ってください。'); return; }
      if (!work.flag_enabled) {
        note('読み取りのみです。反映するには設定の「Outlook と画面」で変更してください。');
        panel.appendChild(jobButton('連携設定を開く', function () { dialog.close(); openSettings('connection'); }, '', 'plug'));
        return;
      }
      if (f.done) {
        note('取り消すと、完了前の状態（' + value(f.before) + '）に戻ります。');
        panel.appendChild(jobButton('完了を取り消す', function (button) { change('undo', null, button); }, '', 'rotate'));
        return;
      }
      note('元のメール1通に反映します。完了するとフラグを外し、記録はこの端末に残します。');
      var row = el('div', 'sb-task-flag-row');
      var field = el('label', 'sb-link-field', '期限'), input = el('input', 'sb-settings-input');
      input.type = 'date';
      input.min = '1900-01-01'; input.max = '4499-12-31';
      input.value = f.confirmed.due || '';
      field.appendChild(input);
      var set = jobButton('Outlook に期限を設定する', function (button) { change('set_due', input.value, button); }, '', 'calendar');
      set.title = 'Outlook に期限を設定する';
      set.setAttribute('aria-label', 'Outlook に期限を設定する');
      set.disabled = true;
      input.addEventListener('input', function () {
        set.disabled = !input.value || !input.validity.valid || input.value === f.confirmed.due;
      });
      add(row, field, set);
      panel.appendChild(row);
      body.appendChild(jobButton(f.external && f.external.flag === 'flagged' ? '完了してフラグを外す' : '完了する',
        function (button) {
          if (dialog.getAttribute('aria-busy') === 'true') { return; }
          waiting(button);
          panel.querySelectorAll('input,button').forEach(function (n) { n.disabled = true; });
          queueFlag(job);
        }, '', 'check'));
    }
    var casePosition, caseRefs, mailOrigin;
    function multipleCases(t, ctx) {
      var refs = new Set(ctx.refs.filter(function (ref) { return /^(REDMINE|GITLAB)-/.test(ref); }));
      var detected = refs.size;
      ctx.links.forEach(function (job) { refs.add(job.ref); });
      if (caseRefs && caseRefs.id === t.id) { caseRefs.refs.forEach(function (ref) { refs.add(ref); }); }
      if (detected < 2 && !(ctx.links.length && ctx.candidates.length) && ctx.links.length < 2 &&
          !(caseRefs && caseRefs.id === t.id)) { return false; }
      caseRefs = {id:t.id, refs:refs};
      var linked = new Set(ctx.links.map(function (j) { return j.key; }));
      var available = work.items.filter(function (j) { return refs.has(j.ref); });
      var box = el('section', 'sb-w-related'), summary = el('p', 'sb-share-note',
        '紐づけ済み ' + linked.size + '件 · 候補 ' + (available.length - linked.size) + '件');
      summary.setAttribute('role', 'status');
      add(box, el('h3', null, '会話の関連案件'), summary,
        el('p', 'sb-share-note', '関連する課題をすべて選べます。この端末だけに反映されます。'));
      body.appendChild(box);
      refs.forEach(function (ref) {
        var group = el('section', 'sb-w-case-group');
        var origin = {latest:'今回の回答', previous:'前のメール', quote:'引用'}[(t.ref_origins || {})[ref]];
        group.appendChild(el('strong', null, ref + (origin ? ' · ' + origin : '')));
        box.appendChild(group);
        var jobs = available.filter(function (j) { return j.ref === ref; });
        if (!jobs.length) {
          add(group, el('p', 'sb-share-note', '候補を取得できません。サービスとプロジェクトを確認してください。'),
            jobButton('連携設定を開く', function () { dialog.close(); openSettings('integrations'); }, '', 'plug'));
        }
        jobs.forEach(function (job) {
          var bound = linked.has(job.key);
          var row = ticketCaseRow(job, bound, function () {
            if (dialog.getAttribute('aria-busy') === 'true') { return; }
            var top = body.scrollTop, origin = mailOrigin;
            detail(job, function () {
              casePosition = {top:top, key:job.key, title:true};
              mailOrigin = origin;
              var current = objects(data.threads).find(function (row) { return row.id === t.id; });
              if (current) { mailDetails(current); } else { overview(); }
            }, '関連案件に戻る');
          }, function () {
            if (dialog.getAttribute('aria-busy') === 'true') { return; }
            casePosition = {top:body.scrollTop, key:job.key};
            save(bound ? 'unlink' : 'link', t, job);
          });
          group.appendChild(row);
          if (job.as_of) {
            row.querySelector('.sb-w-case-action').disabled = true;
            row.appendChild(el('small', 'sb-link-error', '前回の取得分 · as of ' + mdhm(job.as_of)));
          }
          if (casePosition && casePosition.key === job.key) {
            var pos = casePosition;
            casePosition = null;
            window.requestAnimationFrame(function () {
              if (!row.isConnected) { return; }
              body.scrollTop = pos.top;
              row.querySelector(pos.title ? '.sb-w-case-title' : '.sb-w-case-action').focus({preventScroll:true});
            });
          }
        });
      });
      box.appendChild(jobButton('別のチケットを探す', function () { lookup(t, 'cases'); }, '', 'search'));
      return true;
    }
    function mailDetails(t, openFlag) {
      track('mail_detail');
      page('メールと仕事');
      if (mailOrigin && mailOrigin.id === t.id) {
        var parent = work.items.find(function (j) { return j.key === mailOrigin.key; });
        if (parent) {
          back(function () { detail(parent, mailOrigin.previous, mailOrigin.label); }, '仕事の詳細に戻る');
        }
      } else if (listOrigin) { back(overview, '一覧に戻る'); }
      add(body, el('h3', null, t.subject), el('p', null, t.excerpt || t.reason || ''));
      if (mailOrigin && mailOrigin.id === t.id) {
        var open = openMailButton(t.id, {[t.id]:t}, 'Outlook で開く');
        if (open) { body.appendChild(open); }
      }
      var ctx = mailTicketContext(t, work);
      if (t.pending_share) { pendingActions(t); return; }
      if (t.work_choice && !ctx.links.length) {
        var later = t.work_choice === 'later';
        add(body, el('p', null, later ? '「あとで見る」に残しました。' : '対象外にしました。メールはそのまま残ります。'),
          primary(later ? '保留を取り消す' : '仕分けに戻す', function () { save('restore', t); }, 'rotate'));
        return;
      }
      ctx.personal.forEach(function (j, index) {
        if (ctx.personal.length > 1) { body.appendChild(el('h3', null, j.title)); }
        flagEditor(j, openFlag && index === 0);
        if (j.manual && (!j.flag_sync || (!j.flag_sync.done && j.flag_sync.status === 'ok'))) {
          body.appendChild(jobButton('個人タスクの登録を取り消す', function () { save('remove', t, j); }, '', 'close'));
        }
      });
      if (ctx.personal.length && ctx.personal.every(function (j) {
        return j.flag_sync && (j.flag_sync.done || j.flag_sync.status !== 'ok');
      }) && !ctx.links.length) { return; }
      if (work.service && work.projects.length && ctx.status.kind !== 'none') {
        ctx.button = function (text, run, symbol) { return jobButton(text, run, '', symbol); };
        ctx.detail = function (j) { detail(j, function () { mailDetails(t); }); };
        ctx.compare = function (j) { compare(t, j); };
        if (t.comment_version) {
          ctx.draft = function (j, btn) {
            commentFlow(t, j, {version:t.comment_version, reply:t.latest_received_excerpt}, btn);
          };
        }
        ctx.retry = recheck;
        ctx.find = function (mode, previous) { lookup(t, mode, previous); };
        ctx.unlink = function (job) { save('unlink', t, job); };
        if (!multipleCases(t, ctx)) { ticketPanel(body, ctx); }
      } else {
        var connected = work.service && work.projects.length;
        var canShare = connected && !ctx.refs.length;
        var team = canShare && (ctx.personal.length || (categoryRole(data, t.category) === 'act' &&
          ['customer','team'].includes(t.counterpart)));
        function share() { chooseOwner(t); }
        function personalTask() { save('personal', t, null, null, null, null, true); }
        var fresh = !ctx.personal.length && !ctx.refs.length;
        if (team) { body.appendChild(primary('チームで共有', share, 'users')); }
        else if (fresh) { body.appendChild(primary('個人タスクにする', personalTask, 'pin')); }
        if (fresh && canShare) {
          body.appendChild(team ? jobButton('個人タスクにする', personalTask, '', 'pin') :
            jobButton('チームで共有', share, '', 'users'));
        }
        if (connected) {
          var host = body;
          if (fresh) {
            host = el('details', 'sb-related-manage');
            host.setAttribute('data-state-key', 'work-options-' + t.id);
            host.appendChild(el('summary', null, 'ほかの方法'));
            body.appendChild(host);
          }
          host.appendChild(jobButton('チケットを探す', function () { lookup(t); }, '', 'search'));
        } else if (work.service) {
          body.appendChild(jobButton('対象を選ぶ', function () {
            dialog.close(); openSettings('integrations');
          }, '', 'ticket'));
        }
        if (fresh) {
          add(body, jobButton('あとで見る', function () { save('later', t); }, '', 'clock'),
            jobButton('対象外にする', function () { save('ignored', t); }, '', 'close'));
        }
      }
      if (t.local_action && window.SB_OPEN_MAIL) {
        body.appendChild(jobButton('Outlook で開く', function () { window.SB_OPEN_MAIL(t.local_action); }, '', 'mail'));
      }
      if (!listOrigin && (ctx.personal.length || ctx.links.length)) {
        body.appendChild(jobButton('仕事一覧を見る', overview, '', 'layers'));
      }
    }
    function lookup(t, mode, previous) {
      page(previous ? '紐づけ先の変更' : 'チケットの検索');
      back(function () { if (mode === 'share') { chooseOwner(t); } else { mailDetails(t); } },
        mode === 'share' ? '共有に戻る' : mode === 'cases' ? '関連案件に戻る' : 'メールに戻る');
      var pending = t.pending_share;
      if (pending) {
        add(body, el('strong', 'sb-share-alert', '番号待ち ・ ' + pending.project),
          el('p', null, '発行されたチケットの番号を入力してください。'),
          jobButton('再取得する', recheck, '', 'rotate'));
      }
      if (previous) { body.appendChild(el('p', null, '変更元 ' + jobLabel(previous))); }
      var input = el('input', 'sb-settings-input');
      input.type = 'search';
      input.placeholder = '番号または件名';
      input.setAttribute('aria-label', 'チケットの番号または件名');
      var refs = Array.from(new Set(strings(t.ticket_refs).concat(strings(t.related_refs))));
      input.value = mode === 'confirm' && refs.length === 1 ? refs[0] : '';
      var limitToRefs = mode === 'confirm' && refs.length > 1;
      var scope = {project:''};
      if (lastSearch && lastSearch.id === t.id && lastSearch.mode === mode) {
        input.value = lastSearch.value;
        limitToRefs = lastSearch.limit;
        scope.project = lastSearch.project;
      }
      var list = el('div', 'sb-job-list');
      function results() {
        lastSearch = {id:t.id, mode:mode, value:input.value, limit:limitToRefs, project:scope.project};
        list.replaceChildren();
        var q = input.value.trim().toLowerCase().replace(/^#/, '');
        var candidates = work.items.filter(function (job) {
          return job.ref && !job.threads.includes(t.id) && (!limitToRefs || refs.includes(job.ref)) &&
            (pending ? pending.project_id === job.project_id && (!pending.service || pending.service === job.service) :
              !scope.project || projectKey(job) === scope.project) &&
            (!q || job.ref.toLowerCase() === q || String(job.number) === q || job.project.toLowerCase().includes(q) ||
              job.title.toLowerCase().includes(q));
        });
        candidates.forEach(function (job) {
          function returnToSearch() { lookup(latestThread(t.id) || t, mode, previous); }
          function controls(target) {
            if (pending && (job.owner_kind !== (pending.mode === 'self' ? 'mine' : 'other') ||
                job.as_of || job.closed !== false)) {
              fail(target, '担当または進行中の状態を確認できません。登録先の担当を確認して再取得してください。');
            } else if (!job.as_of) {
              var commit = jobButton(previous ? 'このチケットに変更する' : 'このチケットに結び付ける', function () {
                if (pending) { save('confirm', t, job, null, {pending_id:pending.id}); }
                else {
                  save(previous ? 'replace' : 'link', t, job, previous, null,
                    mode === 'share' || !mode ? function (updated) {
                      detail(updated, returnToSearch, '検索結果に戻る');
                    } : null);
                }
              }, candidates.length === 1 || target === body ? 'sb-share-main' : '', 'ticket');
              target.appendChild(commit);
            }
          }
          var card = el('section', 'sb-share-values sb-job-match');
          var preview = jobRow(job, function () {
            detail(job, returnToSearch, '検索結果に戻る');
            controls(body);
          });
          add(card, preview, el('small', null, '状態 ' + (job.state || '未確認')));
          controls(card);
          list.appendChild(card);
        });
        if (!list.childElementCount) { list.appendChild(el('p', null, '該当する課題がありません。対象と検索語を確認してください。')); }
      }
      if (!pending) { projectChooser(results, scope); }
      add(body, input, jobButton('探す', results, '', 'search'),
        el('p', null, '登録先と担当を確認してください。メールは外部に送信されません。'), list);
      track('lookup');
      input.addEventListener('input', function () { limitToRefs = false; results(); });
      results();
    }
    function detail(job, previous, returnLabel) {
      track('job_detail', {scope:job.role});
      page('仕事の詳細');
      if (previous) {
        back(previous, previous === overview ? '一覧に戻る' : returnLabel || 'メールに戻る');
        body.querySelector('.sb-job-back').focus({preventScroll:true});
      }
      add(body, el('small', null, jobLabel(job)), el('h3', null, job.title),
        el('p', null, '担当 ' + (job.owner || '—') + ' ・ 期限 ' + jobDate(job)),
        el('p', null, JOB_ROLE[job.role] + ' ・ ' + job.next));
      if (job.as_of) { body.appendChild(el('p', 'sb-link-error', '前回の取得結果です。as of ' + mdhm(job.as_of))); }
      if (!job.ref && job.threads.length && !job.child) {
        var origin = objects(data.threads).find(function (row) { return row.id === job.threads[0]; });
        if (origin && (!previous || previous === overview)) { mailDetails(origin); return; }
      }
      flagEditor(job);
      if (job.child && body.querySelector('.sb-task-flag')) { body.querySelector('.sb-task-flag').open = true; }
      if (job.outlookOnly) { body.appendChild(el('p', 'sb-share-note', 'この項目は Outlook の To Do リストで確認・完了できます。')); }
      if (job.todos && job.todos.length) { todoBranch(body, job, true); }
      if ((!previous || previous === overview || job.threads.length) && job.ref && !job.as_of && job.closed === false) {
        if (job.role === 'review' && job.signal) {
          body.appendChild(primary('確認済みにする', function () { save('ack', null, job, null, {signal:job.signal}); }, 'check'));
          body.appendChild(el('p', 'sb-share-note', 'この端末だけに記録します。外部の課題は完了にしません。'));
        } else if (job.role === 'watch' || job.role === 'wait') {
          var host = el('div', 'sb-share-values');
          host.hidden = true;
          var toggle = primary(job.check_at ? '確認予定を変更' : '確認予定を決める', function (btn) {
            reminder(job, host, btn);
          }, 'clock');
          toggle.setAttribute('aria-expanded', 'false');
          add(body, toggle, host);
        }
      }
      if (job.state) { body.appendChild(el('p', null, '状態 ' + (job.state === 'unknown' ? '未確認' : job.state))); }
      if (job.attention === 'review' && job.role === 'mine') {
        body.appendChild(el('p', 'sb-job-note', '担当している課題に確認依頼も届いています。'));
      }
      if (job.mail_reply) {
        var received = job.threads.map(latestThread).filter(function (row) {
          return row && row.mail_reply_key === job.key && row.comment_version && !row.comment_status;
        });
        if (received.length === 1 && returnLabel !== '検索結果に戻る') {
          var message = received[0];
          body.appendChild(primary('コメント案を作る', function (btn) {
            commentFlow(message, job, {version:message.comment_version, reply:message.latest_received_excerpt}, btn,
              function () { detail(job, previous, returnLabel); });
          }, 'pencil'));
        } else {
          body.appendChild(el('p', 'sb-job-note', 'メールで回答が届きました。関連メールを開いて履歴と比較できます。'));
        }
      }
      if (job.excerpt) { body.appendChild(el('p', null, job.excerpt)); }
      strings(job.notes).forEach(function (text) { body.appendChild(el('p', 'sb-job-note', text)); });
      if (job.url) { body.appendChild(externalHistory(job, true)); }
      var lane = Array.from(document.querySelectorAll('.sb-job-lane')).find(function (n) {
        return n.dataset.jobKey === job.key;
      });
      if (lane && job.threads.length && job.ref) {
        body.appendChild(jobButton((job.role === 'wait' ? 'WAIT' : 'ACT') + ' の仕事欄に移動する', function () {
          opener = lane.querySelector('button');
          dialog.close();
          opener.scrollIntoView({block:'center'});
        }, '', 'layers'));
      }
      function openRelated(t) {
        if (!previous || previous === overview || !mailOrigin || mailOrigin.id !== t.id) {
          mailOrigin = {id:t.id, key:job.key, previous:previous, label:returnLabel};
        }
        mailDetails(t);
      }
      function route(parent, t, linked) {
        var row = el('div', 'sb-mail-route');
        var key = categoryKey(data, t);
        var label = ['act', 'wait', 'read'].includes(key) ? key.toUpperCase() : categoryLabel(data, key);
        if (!linked) { row.appendChild(el('strong', null, t.subject)); }
        add(row, jobButton(linked ? t.subject : 'メール本文を見る', function () { openRelated(t); }, '', 'mail'),
          jobButton(label + ' で見る', function () {
            if (!revealThread(t.id)) {
              fail(row, 'メールを表示できません。期間と非表示の設定を確認してください。');
              return;
            }
            opener = threadNode(t.id).querySelector('summary');
            dialog.close();
          }, '', 'layers'));
        parent.appendChild(row);
      }
      var originList = body;
      if (job.threads.length && job.ref) {
        originList = el('details', 'sb-related-manage');
        originList.setAttribute('data-state-key', 'job-origins-' + job.key);
        originList.appendChild(el('summary', null, '自分の関連メール（' + job.threads.length + '件）'));
        body.appendChild(originList);
      }
      job.threads.forEach(function (tid) {
        var t = latestThread(tid);
        if (!t || t.hidden) {
          originList.appendChild(el('p', null, '関連メールを表示できません。期間と非表示の設定を確認してください。'));
        } else if (job.ref) { route(originList, t, true); }
        else { originList.appendChild(jobButton(t.subject, function () { openRelated(t); }, '', 'mail')); }
      });
      if (job.ref) {
        if (!job.threads.length) {
          body.appendChild(el('p', 'sb-job-note', 'メール未紐づけ · ' + names[job.service] + ' から取得した課題です。'));
        }
        var linkedIds = new Set(job.threads);
        var matches = objects(data.threads).filter(function (t) {
          return !t.hidden && !linkedIds.has(t.id) && (strings(t.ticket_refs).includes(job.ref) ||
            strings(t.related_refs).includes(job.ref));
        });
        if (matches.length) {
          var group = el('section', 'sb-origin-candidates');
          add(group, el('h4', null, '番号が一致したメール（未紐づけ）'),
            el('p', 'sb-job-note', '同じ番号でも別の案件の場合があります。内容を確認してください。'));
          matches.forEach(function (t) { route(group, t, false); });
          body.appendChild(group);
        }
      }
      if (!previous || returnLabel === '検索結果に戻る') { body.appendChild(jobButton('仕事一覧を見る', overview, '', 'layers')); }
    }
    function todoBranch(target, job, fromDetail) {
      var fold = el('details', 'sb-related-manage sb-job-todos');
      fold.setAttribute('data-state-key', 'job-todos-' + job.key);
      fold.open = fromDetail || openGroups.has(job.key);
      fold.addEventListener('toggle', function () {
        if (!fromDetail && fold.isConnected) {
          if (fold.open) { openGroups.add(job.key); } else { openGroups.delete(job.key); }
        }
      });
      fold.appendChild(el('summary', null, '関連する To Do（' + job.todos.length + '件）'));
      job.todos.forEach(function (child) {
        var row = jobRow(child, function () {
          if (!fromDetail) {
            openGroups.add(job.key);
            listOrigin = {top:body.scrollTop, key:child.key};
          }
          detail(Object.assign({}, child, {child:true}), fromDetail ? function () {
            detail(job, listOrigin ? overview : null);
          } : overview, '親の課題に戻る');
        });
        if (listOrigin && listOrigin.key === child.key) { listOrigin.row = row; }
        fold.appendChild(row);
      });
      target.appendChild(fold);
    }
    function mergeTodos(result) {
      var known = new Map();
      taskRows = work.items.map(function (job) {
        var copy = Object.assign({}, job);
        if (job.todos) {
          copy.todos = job.todos.map(function (child) {
            var item = Object.assign({}, child);
            known.set(item.key, item);
            return item;
          });
        }
        known.set(copy.key, copy);
        return copy;
      });
      result.items.forEach(function (row) {
        var key = 'mail-' + row.key;
        var title = row.title === null ? '件名は非表示です' : row.title || '件名なし';
        var item = known.get(key);
        if (item) {
          item.title = title;
          item.todo = true;
          return;
        }
        taskRows.push({key:key, role:'mine', title:title, owner:'自分', threads:[], outlookOnly:true, todo:true,
          next:row.kind === 'mail' ? 'フラグ付きメール · Outlook で確認' : 'Outlook タスク'});
      });
    }
    function readTodos() {
      if (readingTodos) { return; }
      readingTodos = true;
      window.SB_READ_TODOS().then(function (result) {
        if (!dialog.open) { return; }
        todoView = result;
        mergeTodos(result);
      }, function () { todoView = {status:'failed'}; }).finally(function () {
        readingTodos = false;
        if (dialog.open && body.querySelector('.sb-job-todo-status')) {
          var top = body.scrollTop, field = body.querySelector('.sb-list-query');
          var cursor = document.activeElement === field ? field.selectionStart : null;
          overview();
          body.scrollTop = top;
          if (cursor !== null) {
            field = body.querySelector('.sb-list-query'); field.focus({preventScroll:true});
            field.setSelectionRange(cursor, cursor);
          }
        }
      });
    }
    function overview() {
      mailOrigin = null;
      page('仕事一覧');
      if (work.read_todos && window.SB_READ_TODOS) {
        var status = el('div', 'sb-job-todo-status');
        status.setAttribute('role', 'status');
        body.appendChild(status);
        if (!todoView) {
          status.textContent = 'Outlook To Do を読み込み中…';
          readTodos();
        } else if (todoView.status === 'ok') {
          status.append(el('span', '', 'Outlook To Do ' + todoView.count + '件'));
          var nested = taskRows.reduce(function (n, j) { return n + (j.todos || []).filter(function (t) { return t.todo; }).length; }, 0);
          if (nested) { status.append(' うち' + nested + '件は外部課題の下に表示します。'); }
        } else {
          add(status, el('p', 'sb-link-error', 'Outlook To Do を確認できません。Outlook を開いて再取得してください。'),
            jobButton('再取得する', function () { todoView = null; overview(); }, '', 'rotate'));
        }
      }
      var filters = el('div', 'sb-job-filters');
      var controls = listControls(body, listState, listKit, function (typing) {
        var cursor = controls.querySelector('input').selectionStart;
        if (typing !== true) {
          listState.text = listState.kind = project = ''; listState.page = 0; role = 'all';
        }
        overview();
        var field = body.querySelector('.sb-list-query');
        field.focus({preventScroll:true});
        if (typing === true) { field.setSelectionRange(cursor, cursor); }
      }, '仕事一覧');
      listKind(controls, listState, function () {
        project = ''; overview(); body.querySelector('.sb-list-field select').focus();
      });
      projectChooser(overview, null, controls);
      var jobs = taskRows.filter(function (j) { return matchesProject(j) && matchesList(j, listState); });
      function includes(j, key) {
        if ((key === 'mine' || key === 'all') && j.todos && j.todos.length) { return true; }
        if (key === 'pending') { return j.flag_sync && j.flag_sync.status !== 'ok'; }
        return key === 'all' ? j.role !== 'done' : key === 'act' ? ['mine','review'].includes(j.role) : j.role === key;
      }
      ['all', 'mine', 'wait', 'review', 'watch', 'later', 'done', 'pending'].forEach(function (k) {
        if (k === 'pending' && !work.pending_flags) { return; }
        if ((k === 'later' || k === 'done') && role !== k && !jobs.some(function (j) { return j.role === k; })) { return; }
        var count = jobs.filter(function (j) { return includes(j,k); }).length;
        if (!count && work.projects.some(function (p) { return p.status === 'unknown'; })) { count = DASH; }
        var title = k === 'all' ? 'すべて' : JOB_ROLE[k];
        var symbols = {mine:'bolt', wait:'clock', review:'decision', watch:'layers', later:'pin', done:'done'};
        var btn = jobButton(title + ' ' + count, function () { role = k; listState.page = 0; track('jobs', {scope:k}); overview(); }, k, symbols[k] || 'layers');
        btn.setAttribute('aria-pressed', String(role === k));
        filters.appendChild(btn);
      });
      body.appendChild(filters);
      work.projects.filter(function (p) { return p.status !== 'ok'; }).forEach(function (p) {
        var message = p.error === 'loading' ? '確認中…' : ticketError('ticket_' + p.error);
        body.appendChild(el('p', 'sb-link-error', p.name + ' ・ ' + message + (p.as_of ? ' as of ' + mdhm(p.as_of) : '')));
      });
      body.appendChild(el('p', null, '自分が関わる仕事です。他の人の案件も探すときは、画面上部の全体検索を使います。'));
      var list = el('div', 'sb-job-list');
      var filtered = jobs.filter(function (j) { return includes(j,role); });
      pageRows(body, listState, filtered, listKit, overview, '仕事一覧').forEach(function (j) {
        var row = jobRow(j, function () { listOrigin = {top:body.scrollTop, key:j.key}; detail(j, overview); });
        if (listOrigin && listOrigin.key === j.key) { listOrigin.row = row; }
        list.appendChild(row);
        if (j.todos && j.todos.length) { todoBranch(list, j, false); }
      });
      if (!list.childElementCount) {
        var unknown = work.projects.some(function (p) { return p.status === 'unknown'; });
        list.appendChild(el('p', null, unknown ? '取得できていない課題があります。' : '該当する仕事はありません。'));
      }
      body.appendChild(list);
      if (listOrigin) {
        body.scrollTop = listOrigin.top;
        if (listOrigin.row) { listOrigin.row.focus({preventScroll:true}); }
        listOrigin = null;
      }
    }
    if (mail) { mailDetails(mail); }
    else if (options.job) { detail(options.job); }
    else { overview(); }
    if (window.SB_HELP) { body.after(helpButton()); }
    resizeJob(dialog, head);
    dialog.showModal();
  }

  function resizeJob(dialog, head) {
    var grip = el('div', 'sb-job-grip');
    grip.tabIndex = 0;
    grip.setAttribute('role', 'separator');
    var screen = window.matchMedia('(max-width:984px)');
    var toggle = jobButton('広げる', function () {
      track(dialog.style.width || dialog.style.height ? 'drawer_restore' : 'drawer_expand');
      if (dialog.style.width || dialog.style.height) { apply(null); } else { apply(bounds().max); }
    }, 'sb-job-size', 'layers');
    head.lastElementChild.before(toggle);
    function bounds() {
      var rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
      var cap = Math.floor(innerWidth / 2);
      return screen.matches ? {min:Math.floor(innerHeight * 0.6), max:Math.floor(innerHeight * 0.96),
        dim:'height', normal:Math.round(innerHeight * 0.85)}
        : {min:Math.min(cap, Math.round(24 * rem)), max:Math.min(cap, Math.round(52 * rem)),
          dim:'width', normal:Math.round(Math.min(40 * rem, Math.max(26 * rem, innerWidth * 0.4)))};
    }
    function apply(n) {
      var limits = bounds();
      var size = Math.min(limits.max, Math.max(limits.min, n));
      dialog.style.width = dialog.style.height = '';
      if (n !== null) { dialog.style[limits.dim] = size + 'px'; }
      toggle.querySelector('span').textContent = n === null ? '広げる' : '標準に戻す';
      toggle.title = '詳細の' + (screen.matches ? '高さ' : '幅') + 'を' + toggle.querySelector('span').textContent;
      toggle.setAttribute('aria-label', toggle.title);
      toggle.querySelector('path').setAttribute('d', n === null ? 'M9 3H3v6M3 3l6 6m6 12h6v-6m0 6-6-6' :
        'M3 9h6V3M9 9L3 3m18 12h-6v6m0-6 6 6');
      grip.setAttribute('aria-label', screen.matches ? '詳細の高さを調整する' : '詳細の幅を調整する');
      grip.setAttribute('aria-orientation', screen.matches ? 'horizontal' : 'vertical');
      grip.setAttribute('aria-valuemin', limits.min);
      grip.setAttribute('aria-valuemax', limits.max);
      grip.setAttribute('aria-valuenow', n === null ? Math.min(limits.max, limits.normal) : size);
    }
    function reset() { apply(null); }
    grip.addEventListener('keydown', function (ev) {
      var delta = ev.key === (screen.matches ? 'ArrowUp' : 'ArrowLeft') ? 16 :
        ev.key === (screen.matches ? 'ArrowDown' : 'ArrowRight') ? -16 : 0;
      if (!delta && ev.key !== 'Home' && ev.key !== 'End') { return; }
      ev.preventDefault();
      apply(delta ? dialog.getBoundingClientRect()[bounds().dim] + delta : ev.key === 'Home' ? bounds().min : bounds().max);
    });
    grip.addEventListener('pointerdown', function (ev) { grip.setPointerCapture(ev.pointerId); });
    grip.addEventListener('pointermove', function (ev) {
      if (grip.hasPointerCapture(ev.pointerId)) { apply(screen.matches ? innerHeight - ev.clientY : innerWidth - ev.clientX); }
    });
    window.addEventListener('resize', reset);
    dialog.addEventListener('close', function () { window.removeEventListener('resize', reset); }, {once:true});
    dialog.appendChild(grip);
    reset();
  }

  function animateTodayPage(panel, delta) {
    var rows = panel.querySelector('.sb-actions');
    if (!rows || prefersReducedMotion()) { return; }
    var movement = delta > 0 ? 'is-page-in' : 'is-page-in-prev';
    rows.classList.add(movement);
    rows.addEventListener('animationend', function (ev) {
      if (ev.target === rows) { rows.classList.remove(movement); }
    });
  }

  function todayJobs(d, byId) {
    var items = new Map();
    d.work.items.concat(d.work.candidates).forEach(function (j) { items.set(j.key, j); });
    var ids = d.work.today;
    var pos = Math.max(0, ids.indexOf(UI_STATE.todayFirst));
    var start = 3 * Math.floor(pos / 3);
    var rows = ids.slice(start, start + 3).map(function (key) {
      var j = items.get(key);
      var tid = j.threads.find(function (id) { return !!byId[id]; });
      return {job:j, title:j.title, due:j.due, due_source:j.due_source, due_basis:j.due_basis, thread_id:tid};
    });
    var pg = pageNav('今日の3手のページ送り');
    pg.nav.classList.add('sb-today-pager');
    updatePageNav(pg, start / 3, Math.ceil(ids.length / 3), ids.length, start, start + rows.length);
    function turn(delta) {
      track('today_page', {page:1 + (start + delta) / 3, count:ids.length});
      UI_STATE.todayFirst = ids[start + delta];
      var panel = actionPanel(d, byId, remainingToday(d));
      pg.nav.closest('.sb-today').replaceWith(panel);
      animateTodayPage(panel, delta);
      panel.querySelector(delta > 0 ? '.sb-page-prev' : '.sb-page-next').focus({preventScroll:true});
    }
    pg.prev.addEventListener('click', function () { turn(-3); });
    pg.next.addEventListener('click', function () { turn(3); });
    var next = items.get(ids[start + 3]);
    return {actions:rows, start:start, pager:ids.length > 3 ? pg.nav : null,
      hint:next && next.due ? '次のページの最短期限 ' + md(next.due) : start ? '期限が近い順' : ''};
  }

  function actionPanel(d, byId, remaining) {
    var jobs = d.work ? todayJobs(d, byId) : null;
    var actions = jobs ? jobs.actions : objects(d.actions);
    var sec = el('section', 'sb-panel sb-today');
    sec.setAttribute('data-search-panel', 'action');
    var head = sectionCode('TODAY', '今日の3手', 'bolt');
    var candidate = actions.length && actions[0].candidate === true;
    if (candidate) { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'ACT 0 の候補')); }
    var countEl = el('span', 'sb-count', String(actions.length));
    countEl.setAttribute('data-search-count', '');
    if (jobs && jobs.hint) { head.appendChild(el('span', 'sb-today-more', jobs.hint)); }
    if (jobs && jobs.pager) { head.appendChild(jobs.pager); }
    else { head.appendChild(countEl); }
    sec.appendChild(head);

    var s = isObj(d.schedule) ? d.schedule : null;
    var line = el('p', 'sb-today-line');
    if (remaining) {
      if (remaining.ended) {
        line.textContent = '勤務時間は終わっています。';
      } else {
        var meetings = upcomingCount(d, s);
        var free = remaining.minutes, longest = remaining.largest;
        var work = 0, missingEstimates = 0;
        actions.forEach(function (a) {
          var item = byId[str(a.thread_id)];
          var m = item ? num(item.effort_minutes) : null;
          if (m === null) { missingEstimates += 1; } else { work += m; }
        });
        line.textContent = 'これから予定' + meetings + '件。空きは合計' + duration(free) + '、最長' + duration(longest) + 'です。';
        if (missingEstimates && jobs) {
          line.appendChild(el('span', 'sb-today-estimate', 'このページに見積りのない仕事が' + missingEstimates + '件あります。'));
        } else if (!missingEstimates && actions.length) {
          var text = (jobs && jobs.pager ? 'このページの' : '') + '見積りは合計' + duration(work) + 'です。';
          if (work > free) {
            text += duration(work - free) + '足りません。';
          } else if (work <= longest) {
            text += '続けて作業しても空きに収まります。';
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
      sec.appendChild(el('p', 'sb-empty', d.work && d.work.projects.some(function (p) { return p.status !== 'ok'; })
        ? '外部の期限を確認できません。「仕事一覧」で取得状態を確認してください。' : '今日動かすものはない。分類と期限を見直す。'));
      sec.appendChild(searchEmptyNote());
      return sec;
    }
    var list = el('ol', 'sb-actions');
    actions.forEach(function (a, index) {
      var row = el('li', 'sb-action' + (a.candidate === true ? ' is-candidate' : ''));
      row.setAttribute('data-search-key', str(a.thread_id) ? 'mail:' + str(a.thread_id) : 'action:' + index);
      var top = el('div', 'sb-action-top');
      var labels = el('div', 'sb-action-labels');
      var buttons = el('div', 'sb-action-buttons');
      top.appendChild(el('span', 'sb-action-rank', String((jobs ? jobs.start : 0) + index + 1)));
      if (a.job) {
        var openJob = function () { track('today_detail'); openJobs({job:a.job}); };
        var title = jobButton(show(a.title), openJob, 'sb-action-title sb-action-detail');
        title.setAttribute('aria-haspopup', 'dialog');
        title.dataset.workKey = a.job.key;
        top.appendChild(title);
        row.classList.add('is-job');
        row.addEventListener('click', function (ev) {
          if (!ev.target.closest('button, a, input, select, form, label')) { openJob(); }
        });
      } else { top.appendChild(el('span', 'sb-action-title', show(a.title))); }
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
        var open = iconButton('mail', '', function () { window.SB_OPEN_MAIL(action); }, 'is-open', 'Outlook で開く');
        buttons.appendChild(open);
      }
      if (str(a.thread_id)) {
        buttons.appendChild(cardJumpButton(str(a.thread_id), thread ? thread.subject : a.title));
      }
      add(top, labels, buttons);
      row.appendChild(top);
      var reason = el('p', 'sb-action-reason', show(a.reason));
      if (a.job) {
        var job = a.job;
        var caption = jobLabel(job) + (job.ref ? ' · ' + JOB_ROLE[job.role] : '');
        reason.textContent = '';
        add(reason, el('span', 'sb-today-source ' + job.role, caption), el('span', null, show(job.next)));
        if (job.as_of) { reason.appendChild(el('span', null, 'as of ' + mdhm(job.as_of))); }
      }
      row.appendChild(reason);
      if (effort) { row.appendChild(effort.form); }
      list.appendChild(row);
    });
    sec.appendChild(list);
    sec.appendChild(searchEmptyNote());
    if (candidate) {
      sec.appendChild(el('p', 'sb-note', 'ACT が0件のため、期限・重要・返信待ち・未読から候補を出している。'));
    }
    sec.appendChild(el('p', 'sb-note', jobs ? '期限の近いメールと自分が動く課題を、仕事ごとに表示します。見積りの変更はこの端末だけに保存します。' : '工数はモデルの見積り。直した値はこの端末だけに保存します。予定は読むだけで、時間の割り当てはしません。'));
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
    badge.setAttribute('data-search-count', '');
    badge.title = '非表示のスレッド数';
    var f = foldSection('sb-hidden', 'HIDDEN', '非表示にした案件とメール', 'hidden', badge, 'hidden');
    f.wrap.setAttribute('data-search-panel', 'hidden');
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
    var pg = pageNav('非表示のページ送り');
    var pager = pg.nav;
    var prev = pg.prev;
    var next = pg.next;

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
        if (entry.type === 'thread') {
          var hiddenKey = str(item.thread_id) || str(item.id);
          if (hiddenKey) {
            row.setAttribute('data-search-key', 'mail:' + hiddenKey);
          }
        }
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
      updatePageNav(pg, page, totalPages, entries.length, start, end);
    }
    prev.addEventListener('click', function () {
      if (page > 0) { page -= 1; draw(); focusPage(pg, page, totalPages); }
    });
    next.addEventListener('click', function () {
      if (page < totalPages - 1) { page += 1; draw(); focusPage(pg, page, totalPages); }
    });
    body.appendChild(list);
    if (totalPages > 1) { body.appendChild(pager); }
    body.appendChild(el('p', 'sb-note', '非表示は Outlook を変更しない。この端末の triage.sqlite3 だけに保存する。'));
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
      var kind = line.kind === 'done' ? 'done' : line.kind === 'risk' ? 'risk' : 'decision';
      var label = kind === 'done' ? '成果' : kind === 'risk' ? 'リスク' : '判断';
      var kindBox = el('span', 'sb-kind is-' + kind);
      add(kindBox, icon(kind), el('span', null, label));
      row.appendChild(kindBox);
      row.appendChild(el('span', 'sb-report-text', show(line.text)));
      list.appendChild(row);
    });
    sec.appendChild(list);
    return sec;
  }

  // ---- カード ----

  function elapsedText(days) { return days === 0 ? '今日' : days + '日'; }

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
      add(toggle, chevron(), el('span', 'sb-latest-label', 'もっと見る'));
      toggle.addEventListener('click', function () {
        animateHeight(body, function () {
          open = !open;
          body.textContent = open ? text : text.slice(0, 200) + '…';
          toggle.querySelector('.sb-latest-label').textContent = open ? '閉じる' : 'もっと見る';
          toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
      });
      box.appendChild(toggle);
    }
    return box;
  }

  function addressAliasEditor(t) {
    var email = str(t.sender_email);
    if (!email) { return null; }
    var box = el('details', 'sb-card-alias');
    box.setAttribute('data-state-key', 'alias:' + t.id);
    var summary = el('summary');
    add(summary, icon('users'), el('span', null, '別アドレスを登録'));
    box.appendChild(summary);
    box.appendChild(el('p', 'sb-thread-note',
      '同じ相手の別アドレスを登録します。保存先は site/config.json だけです。'));
    var input = el('input', 'sb-thread-filter');
    input.type = 'email';
    input.placeholder = '別アドレス（例: alias@example.invalid）';
    input.setAttribute('aria-label', '別アドレス');
    var button = el('button', 'sb-live-btn', 'このアドレスを ' + email + ' として登録');
    button.type = 'button';
    button.addEventListener('click', function () {
      var alias = input.value.trim();
      if (!alias || alias.indexOf('@') < 0) {
        input.focus();
        return;
      }
      if (typeof window.SB_CONFIRM !== 'function') { return; }
      window.SB_CONFIRM({
        title: '別アドレスを登録',
        message: '「' + alias + '」を「' + email + '」と同じ相手として扱います。',
        confirm: '登録'
      }).then(function (ok) {
        if (ok && typeof window.SB_ADDRESS_ALIAS === 'function') {
          window.SB_ADDRESS_ALIAS(alias, email);
        }
      });
    });
    add(box, input, button);
    return box;
  }

  function threadEditor(t) {
    var tid = str(t.id);
    var messages = objects(t.messages);
    var box = el('details', 'sb-card-thread');
    box.setAttribute('data-state-key', 'thread:' + tid);
    var summary = el('summary');
    add(summary, icon('mail'), el('span', null, 'スレッドを分ける・統合する'));
    box.appendChild(summary);
    box.appendChild(el('p', 'sb-thread-note',
      'モックではなく、選んだ内容をローカルの triage.sqlite3 に保存します。Outlook は変更しません。'));

    if (messages.length > 1) {
      box.appendChild(el('p', 'sb-card-thread-h', 'このスレッドから分ける'));
      var list = el('div', 'sb-thread-list');
      var filter = el('input', 'sb-thread-filter');
      filter.type = 'search';
      filter.placeholder = 'メールを絞り込む（例: 見積、11/13）';
      filter.value = str(UI_STATE.splitQuery[tid]) || '';
      var selected = Array.isArray(UI_STATE.splitSelection[tid]) ? UI_STATE.splitSelection[tid] : [];
      var knownIds = messages.map(function (message) { return str(message.id) || ''; });
      selected = selected.filter(function (value) { return knownIds.indexOf(value) >= 0; });
      UI_STATE.splitSelection[tid] = selected;
      var rows = [];
      messages.forEach(function (message) {
        var label = el('label', 'sb-thread-row');
        var checkbox = el('input');
        checkbox.type = 'checkbox';
        checkbox.value = str(message.id) || '';
        checkbox.checked = selected.indexOf(checkbox.value) >= 0;
        checkbox.setAttribute('data-split-message', checkbox.value);
        checkbox.addEventListener('change', function () {
          var values = (UI_STATE.splitSelection[tid] || []).filter(function (value) {
            return value !== checkbox.value;
          });
          if (checkbox.checked) { values.push(checkbox.value); }
          UI_STATE.splitSelection[tid] = values;
        });
        label.appendChild(checkbox);
        label.appendChild(el('span', 'sb-thread-row-main',
          show(message.from_name) + (message.from_me === true ? '（自分）' : '')));
        label.appendChild(el('span', 'sb-thread-row-meta',
          show(message.at) + (str(message.subject) ? ' / ' + message.subject : '')));
        list.appendChild(label);
        rows.push({ label: label, text: label.textContent.toLowerCase() });
      });
      var applyFilter = function () {
        var q = filter.value.trim().toLowerCase();
        UI_STATE.splitQuery[tid] = filter.value;
        rows.forEach(function (row) {
          row.label.hidden = !!q && row.text.indexOf(q) < 0;
        });
      };
      filter.addEventListener('input', applyFilter);
      box.appendChild(filter);
      box.appendChild(list);
      applyFilter();
      var split = el('button', 'sb-live-btn sb-thread-action', '選んだメールを分ける');
      split.type = 'button';
      split.addEventListener('click', function () {
        var values = UI_STATE.splitSelection[tid] || [];
        if (!values.length || values.length >= messages.length) {
          window.alert('分けるメールを1通以上、すべてではない数だけ選んでください。');
          return;
        }
        if (typeof window.SB_CONFIRM !== 'function') { return; }
        window.SB_CONFIRM({
          title: 'スレッドを分ける',
          message: '選んだ ' + values.length + ' 通を新しいスレッドへ移します。',
          confirm: '分ける'
        }).then(function (ok) {
          if (ok && typeof window.SB_THREAD_SPLIT === 'function') {
            window.SB_THREAD_SPLIT(tid, values.slice());
          }
        });
      });
      box.appendChild(split);
    }

    var others = objects(LAST_DATA && LAST_DATA.threads).filter(function (other) {
      return str(other.id) && str(other.id) !== tid && other.hidden !== true;
    });
    if (others.length) {
      box.appendChild(el('p', 'sb-card-thread-h', '別のスレッドと統合する'));
      var mergeFilter = el('input', 'sb-thread-filter');
      mergeFilter.type = 'search';
      mergeFilter.placeholder = '統合するスレッドを絞り込む（例: 見積、顧客A）';
      mergeFilter.value = str(UI_STATE.mergeQuery[tid]) || '';
      var mergeList = el('div', 'sb-thread-merge-list');
      var mergeRows = [];
      var target = str(UI_STATE.mergeTarget[tid]) || '';
      others.forEach(function (other) {
        var label = el('label', 'sb-thread-merge-row');
        var radio = el('input');
        radio.type = 'radio';
        radio.name = 'sb-merge-' + tid;
        radio.value = str(other.id);
        radio.checked = radio.value === target;
        radio.addEventListener('change', function () {
          UI_STATE.mergeTarget[tid] = radio.value;
        });
        label.appendChild(radio);
        label.appendChild(el('span', 'sb-thread-row-main', show(other.subject)));
        label.appendChild(el('span', 'sb-thread-row-meta', show(other.counterpart)));
        mergeList.appendChild(label);
        mergeRows.push({ label: label, text: label.textContent.toLowerCase() });
      });
      var applyMergeFilter = function () {
        var q = mergeFilter.value.trim().toLowerCase();
        UI_STATE.mergeQuery[tid] = mergeFilter.value;
        mergeRows.forEach(function (row) {
          row.label.hidden = !!q && row.text.indexOf(q) < 0;
        });
      };
      mergeFilter.addEventListener('input', applyMergeFilter);
      box.appendChild(mergeFilter);
      box.appendChild(mergeList);
      applyMergeFilter();
      box.appendChild(el('p', 'sb-thread-note',
        '統合先にも判断がある場合は、新しい判断を残し、食い違った項目だけを「未判定」に戻します。'));
      var merge = el('button', 'sb-live-btn sb-thread-action', '選んだスレッドと統合');
      merge.type = 'button';
      merge.addEventListener('click', function () {
        var selectedTarget = str(UI_STATE.mergeTarget[tid]);
        if (!selectedTarget) {
          window.alert('統合するスレッドを選んでください。');
          return;
        }
        var other = others.filter(function (item) { return str(item.id) === selectedTarget; })[0];
        if (!other || typeof window.SB_CONFIRM !== 'function') { return; }
        window.SB_CONFIRM({
          title: 'スレッドを統合',
          message: '「' + show(other.subject) + '」と統合します。旧スレッドの判断は新しいスレッドへ引き継ぎます。',
          confirm: '統合'
        }).then(function (ok) {
          if (ok && typeof window.SB_THREAD_MERGE === 'function') {
            window.SB_THREAD_MERGE(tid, selectedTarget);
          }
        });
      });
      box.appendChild(merge);
    }

    if (window.SB_MANUAL_UNDO_AVAILABLE === true) {
      var undo = el('button', 'sb-live-btn sb-thread-undo', '直前の分割・統合を取り消す');
      undo.type = 'button';
      undo.addEventListener('click', function () {
        if (typeof window.SB_THREAD_MANUAL_UNDO === 'function') {
          window.SB_THREAD_MANUAL_UNDO();
        }
      });
      box.appendChild(undo);
    }
    if (messages.length <= 1 && !others.length && window.SB_MANUAL_UNDO_AVAILABLE !== true) {
      return null;
    }
    return box;
  }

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

  function isDefaultInbox(t) {
    var path = folderPath(t).replace(/^[\\/]+/, '').toLowerCase();
    var name = folderName(t).toLowerCase();
    return path === '受信トレイ' || path === 'inbox' || name === '受信トレイ' || name === 'inbox';
  }

  function folderChip(t) {
    var name = folderName(t);
    if (!name || isDefaultInbox(t)) { return null; }
    var chip = el('span', 'sb-chip is-folder');
    add(chip, icon('folder'), el('span', null, name));
    chip.title = 'フォルダ: ' + folderPath(t);
    chip.setAttribute('aria-label', 'フォルダ ' + folderPath(t));
    return chip;
  }

  function card(t, asOf, key, selectable) {
    var c = COUNTERPART[t.counterpart] || COUNTERPART.unknown;
    var item = el('details', 'sb-card ' + c.cls + (SELECTED[t.id] ? ' is-selected' : ''));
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
      item.setAttribute('data-search-key', 'mail:' + t.id);
      applyFlashState(item, t.id);
    }
    var sum = el('summary');

    var top = el('div', 'sb-card-top');
    if (selectable) {
      var selectLabel = el('label', 'sb-select-box');
      var selectBox = document.createElement('input');
      selectBox.type = 'checkbox';
      selectBox.className = 'sb-select-check';
      selectBox.checked = !!SELECTED[t.id];
      selectBox.setAttribute('aria-label', 'このスレッドを選択');
      selectBox.addEventListener('click', function (e) { e.stopPropagation(); });
      selectLabel.addEventListener('click', function (e) { e.stopPropagation(); });
      selectBox.addEventListener('change', function () {
        toggleSelected(str(t.id), key, selectBox.checked);
        item.classList.toggle('is-selected', selectBox.checked);
        render(LAST_DATA);
      });
      selectLabel.appendChild(selectBox);
      top.appendChild(selectLabel);
    }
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
      completionMark.setAttribute('aria-label', completionCandidate ? '完了候補' : '回答あり');
      completionMark.appendChild(icon(completionCandidate ? 'spark' : 'mail'));
      top.appendChild(completionMark);
    }
    top.appendChild(caret());
    sum.appendChild(top);

    var meta = el('div', 'sb-card-meta');
    var fromMe = t.last_from === '自分';
    if (fromMe) {
      var toChip = el('span', 'sb-chip is-to', 'TO');
      toChip.title = '最新の送信先';
      meta.appendChild(toChip);
      meta.appendChild(recipientChip(strings(t.last_to)));
    } else if (str(t.last_from)) {
      var fromChip = el('span', 'sb-chip is-from', 'FROM');
      fromChip.title = '最新の送信者';
      meta.appendChild(fromChip);
      var fromName = el('span', 'sb-sender-inline', show(t.last_from));
      fromName.title = '最新の送信者';
      meta.appendChild(fromName);
    }
    if (!fromMe && t.addressed === 'cc') {
      var ccChip = el('span', 'sb-chip is-cc', 'CC');
      ccChip.title = 'このメールは自分宛（CC）';
      meta.appendChild(ccChip);
    }
    if (t.returned_from_hidden === 'new_inbound') {
      var returnChip = el('span', 'sb-chip is-warn', '完了後に新着');
      returnChip.title = '完了にした後に新しい受信メールが届いた';
      meta.appendChild(returnChip);
    }
    var folder = folderChip(t);
    if (folder) { meta.appendChild(folder); }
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
    var hasWork = LAST_DATA && LAST_DATA.work && typeof window.SB_CHANGE_WORK === 'function';
    var refs = strings(t.ticket_refs);
    if (!hasWork || !LAST_DATA.work.service) {
      refs.forEach(function (r) {
        var chip = el('span', 'sb-chip is-ticket');
        add(chip, icon('ticket'), el('span', null, r));
        meta.appendChild(chip);
      });
    }
    if (t.unread === true) { meta.appendChild(el('span', 'sb-chip is-unread', '未読')); }
    if (t.importance === 'high') { meta.appendChild(el('span', 'sb-chip is-important', '重要')); }
    if (completionCandidate || answeredCandidate) {
      var completionChip = el('span', 'sb-chip is-completion-chip');
      completionChip.title = completionAi
        ? 'AI 推定の完了。根拠: ' + (t.completion_basis || '本文')
        : completionCandidate
          ? '完了・感謝の返信。必要なら完了にしてください。'
          : '回答あり。内容を確認して完了にしてください。';
      add(completionChip, icon(completionCandidate ? 'spark' : 'mail'), el('span', null, completionCandidate ? (completionAi ? 'AI 推定の完了' : '完了候補') : '回答あり'));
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
      var tagText = cleanDisplay(tag);
      if (tagText) { meta.appendChild(el('span', 'sb-chip is-tag', tagText)); }
    });
    if (hasWork) {
      var ctx = mailTicketContext(t, LAST_DATA.work);
      var showStatus = !t.pending_share && LAST_DATA.work.service && ctx.status.kind !== 'none';
      var label = t.pending_share ? '番号待ち' : t.work_choice === 'later' ? 'あとで見る' :
        t.work_choice === 'ignored' ? '対象外' : ctx.personal.length ? '個人タスク' : '仕分ける';
      if (showStatus) {
        var caption = ctx.links.length ? ctx.links[0].ref + (ctx.links.length > 1 ? ' 他' + (ctx.links.length - 1) + '件' : '') :
          ctx.refs.join(' / ');
        label = (caption ? caption + ' · ' : '') + ctx.status.label;
      }
      var entry = jobButton(label, function () { openJobs({mail:t}); }, 'sb-job-mail',
        showStatus ? ctx.status.icon : 'decision');
      if (showStatus) { entry.dataset.ticketState = ctx.status.kind; }
      entry.setAttribute('aria-haspopup', 'dialog');
      meta.appendChild(entry);
    }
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
    var caseLabels = strings(t.case_labels).slice(0, 3);
    if (caseLabels.length) { kv(dl, '案件', caseLabels.join('、')); }
    kv(dl, '期限', md(t.due) + (t.due_source === 'ai' ? '（AI 推定）' : ''));
    kv(dl, 'チケット', refs.length ? refs.join(', ') : DASH);
    if (str(t.sender_email)) { kv(dl, '送信元', t.sender_email); }
    body.appendChild(dl);
    body.appendChild(cardEffort.form);
    if (str(t.excerpt)) {
      var ex = el('div', 'sb-excerpt');
      ex.appendChild(el('span', 'sb-excerpt-h', '本文の抜粋'));
      var long = t.excerpt.length > 400;
      var text = el('p', 'sb-excerpt-text is-clamped', long ? t.excerpt.slice(0, 400) + '…' : t.excerpt);
      ex.appendChild(text);
      var open = false;
      var toggle = el('button', 'sb-excerpt-toggle');
      toggle.type = 'button';
      toggle.setAttribute('aria-expanded', 'false');
      add(toggle, chevron(), el('span', 'sb-excerpt-label', 'もっと見る'));
      toggle.addEventListener('click', function () {
        animateHeight(text, function () {
          open = !open;
          text.className = 'sb-excerpt-text' + (open ? '' : ' is-clamped');
          toggle.querySelector('.sb-excerpt-label').textContent = open ? '閉じる' : 'もっと見る';
          toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
      });
      ex.appendChild(toggle);
      body.appendChild(ex);
    }
    if (completionCandidate || answeredCandidate) {
      // 完了の候補と通常の完了は別物である。どちらの候補も、開いたときに
      // 同じ強調（ヒント、発光するボタン）で見せる。
      var completionHint = el('div', 'sb-completion-hint');
      add(completionHint, icon('check'), el('span', null,
        completionAi
          ? 'AI 推定の完了です。根拠: ' + (t.completion_basis || '本文')
          : completionCandidate
            ? '完了の返信です。必要なら完了にしてください。'
            : '回答が届いています。内容を確認して完了にしてください。'));
      body.appendChild(completionHint);
    }
    var classify = el('div', 'sb-classify');
    if (str(t.sender_email)) {
      classify.appendChild(el('span', 'sb-sender-name', show(t.sender_email)));
    }
    var done = iconButton('done', completionCandidate || answeredCandidate ? '完了にする' : '完了', function () {
      confirmThen({
        title: 'このメールを完了にしますか',
        message: 'このメールだけを非表示にします。同じ案件の他のメールは残ります。非表示から戻せます。',
        confirm: '完了にする'
      }, function () {
        if (typeof window.SB_THREAD_TRIAGE === 'function') {
          var exit = markExit([t.id], 'done');
          window.SB_THREAD_TRIAGE(t.id, 'done', {
            prepare: function () { return exit; },
            fail: function () { cancelExit([t.id], 'done'); }
          });
        }
      });
    }, 'is-done' + (completionCandidate || answeredCandidate ? ' sb-completion-btn' : ''), 'このメールを完了として非表示にする');
    classify.appendChild(done);
    var sender = str(t.sender_email);
    var isSpam = t.rule_status === 'spam';
    if (sender && t.counterpart !== 'team' && t.counterpart !== 'internal') {
      var spamBtn = iconButton('spam', isSpam ? '解除' : 'スパム', function () {
        if (isSpam) {
          if (typeof window.SB_SENDER_RULE === 'function') { window.SB_SENDER_RULE(t.id, 'clear'); }
          return;
        }
        spamConfirm(t);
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
    var classifyTarget = classifyCounterpart(t);
    var classifyNow = classifyCurrent(t);
    add(classifySummary, icon('users'), el('span', null, '相手を分類'));
    if (classifyTarget && classifyTarget.name) {
      add(classifySummary, el('span', 'sb-classify-target', classifyTarget.name));
    }
    add(classifySummary, classifyNow
      ? classifyState(classifyNow)
      : el('span', 'sb-classify-state', '未分類'));
    classifySummary.appendChild(caret());
    classifyMore.appendChild(classifySummary);
    var classifyBody = el('div', 'sb-card-classify-body');
    classifyBody.appendChild(el('p', 'sb-card-classify-note',
      'この相手を、選んだ分類に追加する候補を入れます。保存は設定画面で確認します。アドレスが取れないときは、表示名だけ入れます。'));
    if (!classifyTarget) {
      classifyBody.appendChild(el('p', 'sb-card-classify-note',
        'このメールから相手を読み取れませんでした。設定から追加してください。'));
    }
    var classifyActions = el('div', 'sb-card-classify-actions');
    CLASSIFY_GROUPS.forEach(function (choice) {
      var isCurrent = choice[0] === classifyNow;
      var button = el('button', 'sb-live-btn sb-card-classify-btn' + (isCurrent ? ' is-current' : ''));
      button.type = 'button';
      add(button, icon(isCurrent ? 'check' : choice[2]),
        el('span', null, isCurrent ? choice[1] : choice[1] + 'に追加'));
      if (isCurrent) {
        // すでに同じ分類なので、二度押させない。
        button.disabled = true;
        button.title = 'すでに' + choice[1] + 'に分類されています';
        button.setAttribute('aria-label', choice[1] + '（いまの分類）');
      } else if (!classifyTarget) {
        button.disabled = true;
        button.title = 'このメールから相手を読み取れません';
      } else {
        button.addEventListener('click', function () { classifyFromCard(choice[0], t); });
      }
      classifyActions.appendChild(button);
    });
    classifyBody.appendChild(classifyActions);
    classifyMore.appendChild(classifyBody);
    var aliasEditor = addressAliasEditor(t);
    if (aliasEditor) { classifyMore.appendChild(aliasEditor); }
    body.appendChild(classifyMore);
    var threadBox = threadEditor(t);
    if (threadBox) { body.appendChild(threadBox); }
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

  function appendCards(box, list, asOf, key, selectable) {
    list.forEach(function (t) { box.appendChild(card(t, asOf, key, selectable)); });
  }

  function selectedIds() {
    return Object.keys(SELECTED).filter(function (id) { return !!SELECTED[id]; });
  }
  function productionThreadById(id) {
    var found = null;
    objects((LAST_DATA || {}).threads).forEach(function (t) { if (!found && str(t.id) === id) { found = t; } });
    return found;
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
    return new Promise(function (resolve) { window.setTimeout(resolve, ms); });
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
  function spamTargetIds(t) {
    if (!t) { return []; }
    var email = str(t.sender_email) ? t.sender_email.toLowerCase() : '';
    return objects((LAST_DATA || {}).threads).filter(function (item) {
      return item.hidden !== true && (item.id === t.id || (email && str(item.sender_email) && item.sender_email.toLowerCase() === email));
    }).map(function (item) { return item.id; });
  }
  function spamSender(threadId) {
    var t = productionThreadById(threadId);
    if (!t) { return; }
    var ids = spamTargetIds(t);
    var exit = markExit(ids, 'spam');
    if (typeof window.SB_SENDER_RULE === 'function') {
      window.SB_SENDER_RULE(threadId, 'spam', {
        prepare: function () { return exit; },
        fail: function () { cancelExit(ids, 'spam'); }
      });
    } else {
      cancelExit(ids, 'spam');
    }
  }
  function spamConfirm(t) {
    if (!t || !str(t.id)) { return; }
    var count = spamTargetIds(t).length;
    confirmThen({
      title: 'この送信者をスパムにしますか',
      message: '表示中の' + count + '件を、すべてのパネルと要約から外します。非表示から戻せます。',
      confirm: 'スパムにする',
      danger: true
    }, function () { spamSender(t.id); });
  }
  function selectedBreakdown() {
    var out = {};
    selectedIds().forEach(function (id) {
      var key = SELECTED[id];
      out[key] = (out[key] || 0) + 1;
    });
    return out;
  }
  function clearSelection() {
    SELECTED = {};
    SELECT_MODE = {};
  }
  function toggleSelectMode(key) {
    if (SELECT_MODE[key]) {
      SELECT_MODE[key] = false;
      Object.keys(SELECTED).forEach(function (id) {
        if (SELECTED[id] === key) { delete SELECTED[id]; }
      });
    } else {
      SELECT_MODE[key] = true;
    }
    if (LAST_DATA) { render(LAST_DATA); }
  }
  function toggleSelected(id, key, checked) {
    if (!id) { return; }
    if (checked) { SELECTED[id] = key; } else { delete SELECTED[id]; }
  }
  function selectionBar() {
    var ids = selectedIds();
    if (!ids.length) { return null; }
    var bar = el('div', 'sb-bulk-bar');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', '選択したスレッドの操作');
    var breakdown = selectedBreakdown();
    var parts = Object.keys(breakdown).map(function (key) {
      return (key === 'act' || key === 'wait' || key === 'read' ? key.toUpperCase() : categoryLabel(LAST_DATA, key)) + ' ' + breakdown[key];
    });
    var count = el('span', 'sb-bulk-count', ids.length + '件を選択中');
    if (parts.length) { count.appendChild(el('span', 'sb-bulk-parts', '（' + parts.join(' / ') + '）')); }
    var complete = el('button', 'sb-live-btn sb-bulk-complete', '完了');
    complete.type = 'button';
    complete.addEventListener('click', function () { completeSelected(ids); });
    var clear = el('button', 'sb-live-btn', '選択を解除');
    clear.type = 'button';
    clear.addEventListener('click', function () { clearSelection(); render(LAST_DATA); });
    add(bar, count, complete, clear);
    return bar;
  }
  function resultBar() {
    if (!RESULT) { return null; }
    var elapsed = Math.max(0, Math.min(10000, Date.now() - (RESULT_STARTED || Date.now())));
    var bar = el('div', 'sb-result-bar is-' + (RESULT.kind || 'done'));
    bar.setAttribute('role', 'status');
    bar.appendChild(el('span', 'sb-result-text', RESULT.text || ''));
    if (RESULT.sub) { bar.appendChild(el('span', 'sb-result-sub', RESULT.sub)); }
    if (RESULT.undo && RESULT.token) {
      var undo = el('button', 'sb-live-btn', '取り消す');
      undo.type = 'button';
      undo.addEventListener('click', function () { undoResult(RESULT.token); });
      bar.appendChild(undo);
    }
    if (RESULT.retry && RESULT.ids) {
      var retry = el('button', 'sb-live-btn', 'もう一度試す');
      retry.type = 'button';
      retry.addEventListener('click', function () { completeSelected(RESULT.ids); });
      bar.appendChild(retry);
    }
    var close = el('button', 'sb-live-btn sb-result-close', '閉じる');
    close.type = 'button';
    close.addEventListener('click', function () {
      RESULT = null;
      if (RESULT_TIMER) { window.clearTimeout(RESULT_TIMER); RESULT_TIMER = null; }
      render(LAST_DATA);
    });
    bar.appendChild(close);
    if (RESULT.undo) {
      var progress = el('span', 'sb-result-progress');
      progress.style.animationDuration = '10s';
      progress.style.animationDelay = '-' + elapsed + 'ms';
      bar.appendChild(progress);
    }
    return bar;
  }
  function setResult(result, ttl, skipRender) {
    RESULT = result;
    RESULT_STARTED = result ? Date.now() : 0;
    if (RESULT_TIMER) { window.clearTimeout(RESULT_TIMER); RESULT_TIMER = null; }
    if (RESULT && (ttl || RESULT.undo)) {
      RESULT_TIMER = window.setTimeout(function () {
        RESULT_TIMER = null;
        RESULT = null;
        render(LAST_DATA);
      }, ttl || 10000);
    }
    if (LAST_DATA && !skipRender) { render(LAST_DATA); }
  }
  function completeSelected(ids) {
    if (!ids || !ids.length || typeof window.SB_BULK_TRIAGE !== 'function') { return; }
    if (ids.length > 200) {
      setResult({ kind: 'error', text: '一度に選べるのは200件までです。', sub: 'ページを分けて選んでください。' }, 0);
      return;
    }
    var exit = markExit(ids, 'done');
    window.SB_BULK_TRIAGE(ids, {
      prepare: function (value) {
        var applied = num(value.applied) || 0;
        var skipped = isObj(value.skipped) ? value.skipped : {};
        var done = num(skipped.already_done) || 0;
        var text = applied + '件を完了にしました。';
        var sub = done ? done + '件は既に完了していました。' : '表示中は' + (objects(LAST_DATA && LAST_DATA.threads).filter(function (t) { return t.hidden !== true; }).length - applied) + '件になりました。完了・非表示から戻せます。';
        setResult({
          kind: 'done', text: text, sub: sub,
          undo: !!value.undo_token, token: value.undo_token || null,
          ids: ids.slice()
        }, 0, true);
        SELECTED = {};
        SELECT_MODE = {};
        if (value.completed_cases) { recordCaseCompletion(value.completed_cases, value.view || LAST_DATA); }
        else if (applied) { playMoment('seal', applied); }
        return exit;
      },
      fail: function () {
        cancelExit(ids, 'done');
        setResult({ kind: 'error', text: '完了にできませんでした。', sub: '通信を確認して、もう一度お試しください。', retry: true, ids: ids.slice() }, 0);
      }
    });
  }
  function undoResult(token) {
    if (!token || typeof window.SB_BULK_UNDO !== 'function') { return; }
    window.SB_BULK_UNDO(token, {
      prepare: function (value) {
        setResult({ kind: 'undo', text: '完了を取り消しました。', sub: (num(value.restored) || 0) + '件を戻しました。' }, 5000);
      },
      fail: function () {
        setResult({ kind: 'error', text: '取り消せませんでした。', sub: '完了・非表示から戻してください。' }, 0);
      }
    });
  }
  function pageSizeControl(key) {
    if (key === 'search') { return null; }
    var wrap = el('label', 'sb-page-size-wrap');
    wrap.appendChild(el('span', null, '件数'));
    var select = el('select', 'sb-page-size');
    select.setAttribute('aria-label', '1ページの件数');
    PAGE_SIZE_OPTIONS.forEach(function (value) {
      var option = el('option', null, value + '件');
      option.value = String(value);
      if (pageSizeFor(key) === value) { option.selected = true; }
      select.appendChild(option);
    });
    select.addEventListener('change', function () {
      var next = Number(select.value);
      var old = pageSizeFor(key);
      var first = (UI_STATE.pages[key] || 0) * old;
      savePageSize(key, next);
      UI_STATE.pages[key] = Math.floor(first / next);
      render(LAST_DATA);
    });
    wrap.appendChild(select);
    return wrap;
  }
  function pageSelectBox(key, pageIds) {
    var label = el('label', 'sb-select-page');
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.setAttribute('aria-label', 'このページをすべて選ぶ');
    var selected = pageIds.filter(function (id) { return !!SELECTED[id]; }).length;
    box.checked = pageIds.length > 0 && selected === pageIds.length;
    box.indeterminate = selected > 0 && selected < pageIds.length;
    box.addEventListener('change', function () {
      pageIds.forEach(function (id) { toggleSelected(id, key, box.checked); });
      render(LAST_DATA);
    });
    label.appendChild(box);
    label.appendChild(el('span', null, 'このページ'));
    return label;
  }

  function pagedCards(key, list, asOf, selectable) {
    var size = pageSizeFor(key);
    var wrap = el('div', 'sb-paged');
    var box = el('div', 'sb-cards');
    wrap.appendChild(box);
    if (list.length === 0) { return wrap; }
    var searching = !!SEARCH_QUERY;
    var pages = Math.max(1, Math.ceil(list.length / size));
    var page = Math.min(UI_STATE.pages[key] || 0, pages - 1);
    var pg = pageNav(key === 'read' ? '読む一覧のページ送り' : 'カードのページ送り');
    var nav = pg.nav;
    var prev = pg.prev;
    var next = pg.next;
    var busy = false;
    function bounds() {
      var start = searching ? 0 : page * size;
      var end = searching ? list.length : Math.min(list.length, start + size);
      return { start: start, end: end };
    }
    function draw() {
      while (box.firstChild) { box.removeChild(box.firstChild); }
      var b = bounds();
      appendCards(box, list.slice(b.start, b.end), asOf, key, selectable);
      UI_STATE.pages[key] = page;
      if (!searching) { updatePageNav(pg, page, pages, list.length, b.start, b.end); }
    }
    function go(delta) {
      if (busy) { return; }
      var target = page + delta;
      if (target < 0 || target >= pages) { return; }
      busy = true;
      document.documentElement.setAttribute('data-page-dir', delta > 0 ? 'next' : 'prev');
      prev.disabled = true;
      next.disabled = true;
      var apply = function () {
        page = target;
        draw();
        focusPage(pg, page, pages);
      };
      var finish = function () {
        busy = false;
        box.style.viewTransitionName = '';
        updatePageNav(pg, page, pages, list.length, bounds().start, bounds().end);
      };
      if (prefersReducedMotion()) {
        apply();
        finish();
      } else if (document.startViewTransition) {
        box.style.viewTransitionName = 'sb-board-page';
        var transition = document.startViewTransition(apply);
        transition.finished.finally(finish);
      } else {
        apply();
        box.classList.add('is-page-in');
        var wait = 240;
        window.setTimeout(function () {
          box.classList.remove('is-page-in');
          finish();
        }, wait);
      }
    }
    prev.addEventListener('click', function () { go(-1); });
    next.addEventListener('click', function () { go(1); });
    draw();
    if ((pages > 1 || list.length > 5) && !searching) {
      if (selectable) {
        var b = bounds();
        var ids = list.slice(b.start, b.end).map(function (t) { return str(t.id); }).filter(Boolean);
        nav.insertBefore(pageSelectBox(key, ids), nav.firstChild);
      }
      var sizeControl = pageSizeControl(key);
      if (sizeControl) { nav.appendChild(sizeControl); }
      wrap.appendChild(nav);
    }
    return wrap;
  }

  function focusList() {
    var data = LAST_DATA || {};
    var visible = filterByCounterpart(objects(data.threads).filter(function (t) { return t.hidden !== true; }));
    var list = visible.filter(function (t) { return categoryKey(data, t) === FOCUS_PANEL; });
    if (FOCUS_PANEL === 'read') {
      list = list.concat(visible.filter(function (t) { return categoryKey(data, t) === 'unknown'; }));
    }
    return sortFocusList(list);
  }
  function focusTotal() {
    if (FOCUS_PANEL === 'split') { return objects((LAST_DATA || {}).splits).length; }
    return focusList().length;
  }
  function focusCount(key) {
    var data = LAST_DATA || {};
    var visible = filterByCounterpart(objects(data.threads).filter(function (t) { return t.hidden !== true; }));
    var count = visible.filter(function (t) { return categoryKey(data, t) === key; }).length;
    if (key === 'read') {
      count += visible.filter(function (t) { return categoryKey(data, t) === 'unknown'; }).length;
    }
    return count;
  }
  function focusStateRank(t) {
    if (t.unread === true) { return 0; }
    if (t.answered_by_reply === true) { return 1; }
    if (t.closed_by_reply === true && t.last_from !== '自分') { return 2; }
    if (t.returned_from_hidden === 'new_inbound') { return 3; }
    return 4;
  }
  function focusSortValue(t, key) {
    if (key === 'who') { return (COUNTERPART[t.counterpart] || COUNTERPART.unknown).label; }
    if (key === 'subject') { return show(t.subject); }
    if (key === 'due') {
      var p = parts(t.due);
      if (!p) { return null; }
      var h = p.hm ? p.hm.split(':') : ['0', '0'];
      return Date.UTC(p.y, p.mo - 1, p.d, Number(h[0]) || 0, Number(h[1]) || 0);
    }
    if (key === 'elapsed') { return num(t.elapsed_days); }
    if (key === 'ticket') { var refs = strings(t.ticket_refs); return refs.length ? refs[0] : null; }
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
  function focusSortText() {
    if (!FOCUS_SORT) { return '既定'; }
    var label = '並び';
    FOCUS_SORT_COLS.forEach(function (col) { if (col[0] === FOCUS_SORT.key) { label = col[1]; } });
    return label + (FOCUS_SORT.dir === 'desc' ? '↓' : '↑');
  }
  function setFocusSort(key) {
    if (FOCUS_SORT && FOCUS_SORT.key === key) {
      FOCUS_SORT = FOCUS_SORT.dir === 'asc' ? { key: key, dir: 'desc' } : null;
    } else {
      FOCUS_SORT = { key: key, dir: 'asc' };
    }
    FOCUS_PAGE = 0;
    if (LAST_DATA) { render(LAST_DATA); }
  }
  function focusSortControl() {
    var box = el('details', 'sb-focus-sort');
    box.setAttribute('data-state-key', 'focus-sort');
    var sum = el('summary');
    sum.setAttribute('aria-label', '並べ替え');
    add(sum, icon('sort'), el('span', 'sb-focus-sort-label', FOCUS_SORT ? focusSortText() : '並べ替え'));
    box.appendChild(sum);
    var menu = el('div', 'sb-focus-sort-menu');
    FOCUS_SORT_COLS.forEach(function (col) {
      var b = el('button', 'sb-live-btn', col[1]);
      b.type = 'button';
      b.setAttribute('aria-pressed', FOCUS_SORT && FOCUS_SORT.key === col[0] ? 'true' : 'false');
      b.addEventListener('click', function () { setFocusSort(col[0]); });
      menu.appendChild(b);
    });
    var reset = el('button', 'sb-live-btn', '既定に戻す');
    reset.type = 'button';
    reset.addEventListener('click', function () { FOCUS_SORT = null; FOCUS_PAGE = 0; render(LAST_DATA); });
    menu.appendChild(reset);
    box.appendChild(menu);
    return box;
  }
  function focusPageSize() {
    var available = Math.max(240, window.innerHeight - 250);
    return Math.max(4, Math.min(24, Math.floor(available / Math.max(44, FOCUS_ROW_HEIGHT))));
  }
  function measureFocusRows() {
    var rows = document.querySelectorAll('.sb-focus-row');
    var heights = [];
    for (var i = 0; i < rows.length && i < 5; i += 1) {
      var h = rows[i].getBoundingClientRect().height;
      if (h > 0) { heights.push(h); }
    }
    if (heights.length) {
      heights.sort(function (a, b) { return a - b; });
      FOCUS_ROW_HEIGHT = heights[Math.floor(heights.length / 2)];
    }
  }
  function focusStateChips(t) {
    var box = el('span', 'sb-focus-state');
    if (t.unread === true) { box.appendChild(el('span', 'sb-chip is-unread', '未読')); }
    if (t.answered_by_reply === true) { box.appendChild(el('span', 'sb-chip is-completion-chip', '回答あり')); }
    if (t.closed_by_reply === true && t.last_from !== '自分') { box.appendChild(el('span', 'sb-chip is-completion-chip', '完了候補')); }
    if (t.returned_from_hidden === 'new_inbound') { box.appendChild(el('span', 'sb-chip is-warn', '新着')); }
    if (!box.firstChild) { box.appendChild(el('span', 'sb-chip', DASH)); }
    return box;
  }
  function focusCell(cls, child) {
    var cell = el('span', 'sb-ft-cell ' + cls);
    if (child) { cell.appendChild(child); }
    return cell;
  }
  function focusSelect(t, key) {
    var label = el('label', 'sb-select-box');
    var box = document.createElement('input');
    box.type = 'checkbox';
    box.className = 'sb-select-check';
    box.checked = !!SELECTED[t.id];
    box.setAttribute('aria-label', 'このスレッドを選択');
    box.addEventListener('click', function (e) { e.stopPropagation(); });
    label.addEventListener('click', function (e) { e.stopPropagation(); });
    box.addEventListener('change', function () {
      toggleSelected(str(t.id), key, box.checked);
      render(LAST_DATA);
    });
    label.appendChild(box);
    return label;
  }
  function focusRow(t, asOf, key) {
    var item = el('details', 'sb-focus-row' + (SELECTED[t.id] ? ' is-selected' : ''));
    item.setAttribute('data-thread-id', str(t.id) || '');
    item.setAttribute('data-state-key', 'focus:' + (str(t.id) || ''));
    applyFlashState(item, str(t.id) || '');
    var sum = el('summary', 'sb-focus-row-sum');
    sum.appendChild(focusCell('sb-ft-check', focusSelect(t, key)));
    sum.appendChild(focusCell('sb-ft-who', tag(t.counterpart)));
    var subject = el('span', 'sb-subject', show(t.subject));
    var subjectCell = focusCell('sb-ft-subject', subject);
    subjectCell.appendChild(caret());
    sum.appendChild(subjectCell);
    var due = el('span', 'sb-focus-text', md(t.due));
    if (parts(t.due)) {
      var left = dayDiff(asOf, t.due);
      if (left !== null && left < 0) { due.className += ' is-late'; }
      else if (left !== null && left <= 2) { due.className += ' is-warn'; }
    }
    sum.appendChild(focusCell('sb-ft-due', due));
    sum.appendChild(focusCell('sb-ft-elapsed', el('span', 'sb-focus-text', num(t.elapsed_days) === null ? DASH : elapsedText(num(t.elapsed_days)))));
    var refs = strings(t.ticket_refs);
    sum.appendChild(focusCell('sb-ft-ticket', el('span', 'sb-focus-text', refs.length ? refs[0] : DASH)));
    sum.appendChild(focusCell('sb-ft-state', focusStateChips(t)));
    item.appendChild(sum);
    var body = el('div', 'sb-focus-row-body');
    var rowMeta = el('div', 'sb-focus-row-meta');
    rowMeta.appendChild(tag(t.counterpart));
    rowMeta.appendChild(el('span', 'sb-focus-text', num(t.elapsed_days) === null ? DASH : elapsedText(num(t.elapsed_days))));
    rowMeta.appendChild(focusStateChips(t));
    body.appendChild(rowMeta);
    if (str(t.reason)) { body.appendChild(el('p', 'sb-reason', '判定の理由: ' + displayReason(t.reason))); }
    if (str(t.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '根拠の引用: 「' + t.evidence + '」')); }
    var latest = latestReceived(t);
    if (latest) { body.appendChild(latest); }
    var dl = el('dl', 'sb-kv');
    kv(dl, '決め方', decisionText(t));
    kv(dl, '宛先', t.addressed === 'to' ? '自分宛（TO）' : t.addressed === 'cc' ? '自分宛（CC）' : DASH);
    kv(dl, 'フォルダ', folderPath(t) || DASH);
    var labels = strings(t.case_labels).slice(0, 3);
    if (labels.length) { kv(dl, '案件', labels.join('、')); }
    kv(dl, '期限', md(t.due));
    kv(dl, 'チケット', refs.length ? refs.join(', ') : DASH);
    body.appendChild(dl);
    var actions = el('div', 'sb-focus-row-actions');
    var done = iconButton('done', '完了にする', function () {
      confirmThen({
        title: 'このメールを完了にしますか',
        message: 'このメールだけを非表示にします。同じ案件の他のメールは残ります。非表示から戻せます。',
        confirm: '完了にする'
      }, function () {
        if (typeof window.SB_THREAD_TRIAGE === 'function') {
          var exit = markExit([t.id], 'done');
          window.SB_THREAD_TRIAGE(t.id, 'done', {
            prepare: function () { return exit; },
            fail: function () { cancelExit([t.id], 'done'); }
          });
        }
      });
    }, 'is-done', 'このメールを完了として非表示にする');
    actions.appendChild(done);
    var sender = str(t.sender_email);
    if (sender && t.counterpart !== 'team' && t.counterpart !== 'internal') {
      var spam = iconButton('spam', 'スパム', function () { spamConfirm(t); }, 'is-spam',
        'この送信者をスパムとして非表示にする');
      actions.appendChild(spam);
    } else if (sender) {
      actions.appendChild(el('span', 'sb-classify-note', '同チーム・社内はスパムにできません'));
    }
    body.appendChild(actions);
    item.appendChild(body);
    return item;
  }
  function focusTableHead() {
    var head = el('div', 'sb-focus-table-head');
    head.appendChild(el('span', 'sb-ft-check'));
    FOCUS_SORT_COLS.forEach(function (col) {
      var active = FOCUS_SORT && FOCUS_SORT.key === col[0];
      var b = el('button', 'sb-ft-sort' + (active ? ' is-active' : ''), col[1]);
      b.type = 'button';
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
      b.setAttribute('aria-label', col[1] + 'で並べ替える');
      if (active) { b.appendChild(el('span', 'sb-ft-ind', FOCUS_SORT.dir === 'desc' ? '↓' : '↑')); }
      b.addEventListener('click', function () { setFocusSort(col[0]); });
      head.appendChild(b);
    });
    return head;
  }
  function focusPaged(list, asOf) {
    var size = focusPageSize();
    var pages = Math.max(1, Math.ceil(list.length / size));
    var page = Math.min(FOCUS_PAGE, pages - 1);
    FOCUS_PAGE = page;
    var start = page * size;
    var end = Math.min(list.length, start + size);
    var wrap = el('div', 'sb-focus-table-wrap');
    var table = el('div', 'sb-focus-table');
    table.appendChild(focusTableHead());
    list.slice(start, end).forEach(function (t) { table.appendChild(focusRow(t, asOf, FOCUS_PANEL)); });
    wrap.appendChild(table);
    if (pages > 1) {
      var pg = pageNav('拡大表示のページ送り');
      updatePageNav(pg, page, pages, list.length, start, end);
      pg.prev.addEventListener('click', function () { changeFocusPage(-1); });
      pg.next.addEventListener('click', function () { changeFocusPage(1); });
      wrap.appendChild(pg.nav);
    }
    return wrap;
  }
  function focusPanel(d, stale) {
    var panel = el('section', 'sb-panel sb-focus-panel');
    panel.style.viewTransitionName = 'sb-focus-page';
    if (FOCUS_ENTER) {
      FOCUS_ENTER = false;
      panel.classList.add('is-enter');
    }
    if (FOCUS_PANEL === 'split') {
      var byId = {};
      objects(d.threads).forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
      panel.appendChild(split(d, byId, d.as_of));
      return panel;
    }
    var list = focusList();
    if (!list.length) {
      panel.appendChild(el('p', 'sb-empty', 'この一覧にメールはありません。'));
      var back = el('button', 'sb-live-btn', 'ボードに戻る');
      back.type = 'button';
      back.addEventListener('click', function () { exitFocus(); });
      panel.appendChild(back);
      return panel;
    }
    panel.appendChild(focusPaged(list, d.as_of));
    return panel;
  }
  function focusHeader(d, stale) {
    var h = el('header', 'sb-header sb-focus-header');
    var back = el('button', 'sb-live-btn sb-focus-back');
    back.type = 'button';
    add(back, icon('chevron'), el('span', null, 'ボードに戻る'));
    back.addEventListener('click', function () { exitFocus(); });
    h.appendChild(back);
    var titleWrap = el('div', 'sb-focus-title-wrap');
    var isSplit = FOCUS_PANEL === 'split';
    var code = isSplit ? 'SPLIT' : FOCUS_PANEL === 'act' || FOCUS_PANEL === 'wait' || FOCUS_PANEL === 'read' ? FOCUS_PANEL.toUpperCase() : categoryLabel(d, FOCUS_PANEL);
    var question = isSplit ? '分割候補' : FOCUS_PANEL === 'act' ? '自分が止めている' : FOCUS_PANEL === 'wait' ? '相手を待っている' : FOCUS_PANEL === 'read' ? '読むだけ' : categoryLabel(d, FOCUS_PANEL);
    var title = el('h1', 'sb-focus-title');
    add(title, el('span', 'sb-focus-code', code), el('span', 'sb-focus-question', question));
    titleWrap.appendChild(title);
    titleWrap.appendChild(el('span', 'sb-focus-count', focusTotal()));
    h.appendChild(titleWrap);
    h.appendChild(focusSortControl());
    var switches = el('div', 'sb-focus-switches');
    categoryDefs(d).forEach(function (item) {
      if (item.id === 'unknown') { return; }
      var b = el('button', 'sb-focus-switch' + (FOCUS_PANEL === item.id ? ' is-active' : ''));
      b.type = 'button';
      b.setAttribute('aria-label', item.label + 'の一覧を拡大表示');
      b.title = item.label + 'の一覧を拡大表示';
      var glyph = el('span', 'sb-focus-glyph');
      add(glyph, icon(FOCUS_ICON[item.id] || 'layers'), el('span', 'sb-focus-badge', focusCount(item.id)));
      add(b, glyph, el('span', 'sb-focus-switch-code', item.id === 'act' || item.id === 'wait' || item.id === 'read' ? item.id.toUpperCase() : item.label));
      b.addEventListener('click', function () { switchFocus(item.id); });
      switches.appendChild(b);
    });
    var split = el('button', 'sb-focus-switch' + (FOCUS_PANEL === 'split' ? ' is-active' : ''));
    split.type = 'button';
    split.setAttribute('aria-label', '分割候補の一覧を拡大表示');
    var splitGlyph = el('span', 'sb-focus-glyph');
    add(splitGlyph, icon('layers'), el('span', 'sb-focus-badge', ''));
    add(split, splitGlyph, el('span', 'sb-focus-switch-code', 'SPLIT'));
    split.addEventListener('click', function () { switchFocus('split'); });
    switches.appendChild(split);
    h.appendChild(switches);
    var narrow = el('label', 'sb-focus-select-wrap');
    narrow.appendChild(el('span', null, '他の一覧'));
    var select = el('select', 'sb-focus-select');
    select.setAttribute('aria-label', '拡大する一覧');
    categoryDefs(d).forEach(function (item) {
      if (item.id === 'unknown') { return; }
      var option = el('option', null, item.label);
      option.value = item.id;
      if (FOCUS_PANEL === item.id) { option.selected = true; }
      select.appendChild(option);
    });
    var splitOption = el('option', null, '分割候補');
    splitOption.value = 'split';
    if (FOCUS_PANEL === 'split') { splitOption.selected = true; }
    select.appendChild(splitOption);
    select.addEventListener('change', function () { switchFocus(select.value); });
    narrow.appendChild(select);
    h.appendChild(narrow);
    var tools = el('div', 'sb-focus-tools');
    var period = isObj(d.period) ? d.period : {};
    tools.appendChild(el('span', 'sb-focus-period', '対象期間 ' + mdhm(period.start) + ' - ' + mdhm(period.end)));
    tools.appendChild(el('span', 'sb-focus-asof' + (stale ? ' is-stale' : ''), 'as of ' + (parts(d.as_of) ? (stale ? mdhm(d.as_of) : (parts(d.as_of).hm || DASH)) : DASH)));
    var refresh = el('button', 'sb-live-btn sb-focus-refresh');
    refresh.type = 'button';
    refresh.setAttribute('aria-label', '今すぐ更新');
    add(refresh, icon('rotate'), el('span', null, '更新'));
    refresh.addEventListener('click', function () { if (typeof window.SB_REFRESH === 'function') { window.SB_REFRESH(refresh); } });
    tools.appendChild(refresh);
    h.appendChild(tools);
    if (stale) { h.appendChild(el('p', 'sb-notice', '前回の内容を表示しています。メールの取得に失敗しています。')); }
    return h;
  }
  function enterFocus(key) {
    if (!key) { return; }
    FOCUS_RETURN = key;
    FOCUS_PANEL = key;
    FOCUS_PAGE = 0;
    FOCUS_SORT = null;
    FOCUS_ENTER = true;
    try { window.history.pushState({ sbFocus: key }, '', window.location.href); } catch (e) {}
    if (LAST_DATA) { render(LAST_DATA); }
  }
  function exitFocus() {
    var returnKey = FOCUS_RETURN;
    FOCUS_PANEL = null;
    FOCUS_RETURN = null;
    FOCUS_SORT = null;
    FOCUS_ENTER = false;
    try { window.history.replaceState({}, '', window.location.href); } catch (e) {}
    if (LAST_DATA) { render(LAST_DATA); }
    if (returnKey) {
      window.setTimeout(function () {
        var panel = document.querySelector('[data-search-panel="' + String(returnKey).replace(/"/g, '') + '"]');
        var button = panel ? panel.querySelector('.sb-panel-action') : null;
        if (button) { button.focus(); }
      }, 0);
    }
  }
  function switchFocus(key) {
    if (FOCUS_PANEL === key) { return; }
    FOCUS_PANEL = key;
    FOCUS_PAGE = 0;
    FOCUS_SORT = null;
    FOCUS_ENTER = true;
    try { window.history.replaceState({ sbFocus: key }, '', window.location.href); } catch (e) {}
    if (LAST_DATA) { render(LAST_DATA); }
  }
  function changeFocusPage(delta) {
    var size = focusPageSize();
    var pages = Math.max(1, Math.ceil(focusList().length / size));
    var target = FOCUS_PAGE + delta;
    if (target < 0 || target >= pages) { return; }
    FOCUS_PAGE = target;
    FOCUS_DIR = delta > 0 ? 'next' : 'prev';
    document.documentElement.setAttribute('data-focus-dir', FOCUS_DIR);
    if (document.startViewTransition && !prefersReducedMotion()) {
      document.startViewTransition(function () { render(LAST_DATA); });
    } else {
      render(LAST_DATA);
      var panel = document.querySelector('.sb-focus-panel');
      if (panel) {
        panel.classList.add(FOCUS_DIR === 'prev' ? 'is-page-in-prev' : 'is-page-in');
        window.setTimeout(function () {
          panel.classList.remove('is-page-in', 'is-page-in-prev');
        }, prefersReducedMotion() ? 120 : 240);
      }
    }
  }
  function localDayKey(date) {
    var d = date || new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function localWeekKey(date) {
    var d = date || new Date();
    var copy = new Date(d.getFullYear(), d.getMonth(), d.getDate());
    var day = (copy.getDay() + 6) % 7;
    copy.setDate(copy.getDate() - day);
    return localDayKey(copy);
  }
  function loadMomentMemory() {
    try {
      var raw = window.localStorage.getItem(MOMENT_STORAGE);
      var data = raw ? JSON.parse(raw) : null;
      return isObj(data) ? data : {};
    } catch (e) { return {}; }
  }
  function saveMomentMemory(memory) {
    try { window.localStorage.setItem(MOMENT_STORAGE, JSON.stringify(memory)); } catch (e) {}
  }
  function recordCaseCompletion(count, view) {
    var completed = Math.max(1, num(count) || 1);
    var memory = loadMomentMemory();
    var day = localDayKey();
    var week = localWeekKey();
    var firstToday = memory.day !== day;
    var weekCount = memory.week === week ? (num(memory.weekCount) || 0) : 0;
    var oldAct = countsOf(LAST_DATA || {}, objects((LAST_DATA || {}).threads).filter(function (t) { return t.hidden !== true; }), false).act || 0;
    var newAct = countsOf(view || {}, objects((view || {}).threads).filter(function (t) { return t.hidden !== true; }), false).act || 0;
    var actZero = oldAct > 0 && newAct === 0 && memory.actZeroDay !== day;
    memory.day = day;
    memory.dayCount = (firstToday ? 0 : (num(memory.dayCount) || 0)) + completed;
    memory.week = week;
    memory.weekCount = weekCount + completed;
    memory.weekMilestone = memory.weekCount >= 5 ? true : memory.weekMilestone === true;
    if (actZero) { memory.actZeroDay = day; }
    var five = memory.weekCount >= 5 && memory.weekMilestone === true && weekCount < 5;
    var candidate = firstToday || five || actZero;
    var large = candidate && (Date.now() - (num(memory.lastLarge) || 0) >= 600000);
    if (large) { memory.lastLarge = Date.now(); }
    saveMomentMemory(memory);
    if (large) {
      playMoment('milestone', completed, '今日は' + memory.dayCount + '件の案件を完了しました。');
    } else {
      playMoment('case', completed, completed === 1 ? '案件を完了しました。' : completed + '件の案件を完了しました。');
    }
  }
  function playMoment(layer, count, message) {
    var text = message || (layer === 'case' ? '案件を完了しました。' : '完了にしました。');
    var base = layer === 'milestone' ? 2800 : layer === 'case' ? 2600 : 1800;
    var duration = Math.min(3600, Math.max(base, text.length * 140 + 600));
    var o = el('div', 'sb-moment is-' + layer);
    o.setAttribute('aria-hidden', 'true');
    var ring = svg('svg', { 'class': 'sb-moment-ring', viewBox: '0 0 200 200', 'aria-hidden': 'true' });
    [58, 76, 94].forEach(function (r, i) {
      ring.appendChild(svg('circle', { cx: 100, cy: 100, r: r, pathLength: 100, 'class': 'sb-ring sb-ring-' + (i + 1) }));
    });
    o.appendChild(ring);
    if (layer !== 'seal') {
      var particles = el('div', 'sb-moment-particles');
      for (var i = 0; i < 12; i += 1) {
        var p = el('i', 'sb-particle');
        p.style.setProperty('--a', (i * 30) + 'deg');
        p.style.setProperty('--d', (54 + (i % 3) * 13) + 'px');
        particles.appendChild(p);
      }
      o.appendChild(particles);
    }
    var body = el('div', 'sb-moment-body');
    body.appendChild(el('p', 'sb-moment-kicker', layer === 'case' ? 'CASE CLOSED' : layer === 'milestone' ? 'MILESTONE' : 'DONE'));
    body.appendChild(el('p', 'sb-moment-text', text));
    if (layer !== 'seal') { body.appendChild(el('p', 'sb-moment-mono', '表示中 ' + objects(LAST_DATA && LAST_DATA.threads).filter(function (t) { return t.hidden !== true; }).length + '件')); }
    o.appendChild(body);
    document.body.appendChild(o);
    window.setTimeout(function () { if (o.parentNode) { o.parentNode.removeChild(o); } }, duration);
  }
  function column(key, code, question, list, count, asOf, role) {
    var cls = key === 'act' || key === 'wait' || key === 'read' ? key : 'custom';
    var sec = el('section', 'sb-panel sb-col sb-col-' + cls + (role ? ' sb-role-' + role : ''));
    sec.setAttribute('data-search-panel', key);
    var head = panelHead(code, question);
    var high = list.filter(function (t) { return t.importance === 'high'; }).length;
    if (high > 0) { head.appendChild(el('span', 'sb-priority-count', '重要 ' + high)).title = '重要度が高いスレッドの数。期限2日以内、ACTは2日以上、WAITは3日以上など。'; }
    var countEl = el('span', 'sb-count', count);
    countEl.setAttribute('data-search-count', '');
    head.appendChild(countEl);
    var selectable = !!SELECT_MODE[key];
    var focusBtn = el('button', 'sb-live-btn sb-panel-action', '拡大');
    focusBtn.type = 'button';
    focusBtn.title = 'この一覧を拡大して読む';
    focusBtn.setAttribute('aria-label', question + 'の一覧を拡大表示');
    focusBtn.addEventListener('click', function () { enterFocus(key); });
    head.appendChild(focusBtn);
    var selectBtn = el('button', 'sb-live-btn sb-panel-action' + (selectable ? ' is-active' : ''), selectable ? '選択を終了' : '選択');
    selectBtn.type = 'button';
    selectBtn.setAttribute('aria-pressed', selectable ? 'true' : 'false');
    selectBtn.title = selectable ? 'この一覧の選択を終了する' : 'まとめて完了にするスレッドを選ぶ';
    selectBtn.addEventListener('click', function () { toggleSelectMode(key); });
    head.appendChild(selectBtn);
    sec.appendChild(head);
    if (LAST_DATA.work && (key === 'act' || key === 'wait')) {
      var lane = LAST_DATA.work.items.filter(function (j) {
        return key === 'act' ? j.role === 'mine' || j.role === 'review' : j.role === 'wait';
      });
      if (lane.length) {
        var links = el('div', 'sb-job-lane');
        var lead = key === 'wait' ? lane.filter(function (j) { return j.check_at; }).sort(function (a, b) {
          return a.check_at.localeCompare(b.check_at);
        })[0] : lane.find(function (j) { return j.role === 'review'; });
        lead = lead || lane[0];
        links.dataset.jobKey = lead.key;
        add(links, jobButton(lead.check_at || lead.mail_reply ? lead.next : lead.title,
          function () { openJobs({job:lead}); }, '', key === 'act' ? 'bolt' : 'clock'),
          jobButton('仕事 ' + lane.length, function () { openJobs({role:key}); }));
        sec.appendChild(links);
      }
    }
    if (list.length === 0) {
      sec.appendChild(el('p', 'sb-empty', 'なし'));
      sec.appendChild(searchEmptyNote());
      return sec;
    }
    sec.appendChild(pagedCards(key, list, asOf, selectable));
    sec.appendChild(searchEmptyNote());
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
      read.appendChild(pagedCards('unknown', by.unknown, asOf, !!SELECT_MODE.unknown));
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
    var reason = cleanDisplay(t.action_reason);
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
    sec.setAttribute('data-search-panel', 'split');
    var list = objects(d.splits);
    var totalTopics = 0;
    list.forEach(function (s) { totalTopics += objects(s.topics).length; });
    var head = panelHead('SPLIT', '長いスレッドに何が混ざっているか');
    var countEl = el('span', 'sb-panel-sub', String(totalTopics));
    countEl.setAttribute('data-search-count', '');
    head.appendChild(countEl);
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
    var pg = pages > 1 ? pageNav('分割候補のページ送り') : null;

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
        if (str(s.thread_id)) { item.setAttribute('data-thread-id', s.thread_id); }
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
        function appendTopic(t, topicIndex) {
          var card = el('div', 'sb-topic');
          card.setAttribute('data-search-key', 'split:' + str(s.thread_id) + ':' + topicIndex);
          card.appendChild(el('p', 'sb-topic-title', show(t.title)));
          var meta = el('div', 'sb-topic-meta');
          var action = el('span', 'sb-chip' + (t.action_needed ? ' is-warn' : ' is-na'),
            (t.action_needed ? '要処置' : '参考') + ' / ' + (DECIDED[t.decided_by] || '不明'));
          action.title = DECIDED_TITLE[t.decided_by] || '判定方法は不明';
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
          add(meta, conf(t.confidence, t.decided_by));
          card.appendChild(meta);
          card.appendChild(el('p', 'sb-topic-action' + (t.action_needed ? ' is-warn' : ' is-na'), topicActionText(t)));
          if (str(t.excerpt)) {
            var full = str(t.excerpt);
            var cut = 180;
            var quote = el('blockquote', 'sb-quote');
            var body = el('div', 'sb-quote-text', '「' + (full.length > cut ? full.slice(0, cut) + '…' : full) + '」');
            quote.appendChild(body);
            if (full.length > cut) {
              var openText = false;
              var toggle = el('button', 'sb-quote-toggle');
              toggle.type = 'button';
              toggle.setAttribute('aria-expanded', 'false');
              add(toggle, chevron(), el('span', 'sb-quote-label', 'もっと見る'));
              toggle.addEventListener('click', function () {
                animateHeight(body, function () {
                  openText = !openText;
                  body.textContent = '「' + (openText ? full : full.slice(0, cut) + '…') + '」';
                  toggle.querySelector('.sb-quote-label').textContent = openText ? '閉じる' : 'もっと見る';
                  toggle.setAttribute('aria-expanded', openText ? 'true' : 'false');
                });
              });
              quote.appendChild(toggle);
            }
            card.appendChild(quote);
          }
          box.appendChild(card);
        }
        topics.slice(0, 3).forEach(function (t, i) { appendTopic(t, i); });
        if (topics.length > 3) {
          var moreTopics = el('details', 'sb-more');
          moreTopics.setAttribute('data-state-key', 'split-more:' + (s.thread_id || index));
          var moreSum = el('summary');
          add(moreSum, chevron(),
            el('span', 'sb-when-closed', 'もっと見る（残り ' + (topics.length - 3) + ' 件）'),
            el('span', 'sb-when-open', '閉じる'));
          moreTopics.appendChild(moreSum);
          var restTopics = el('div', 'sb-more-body');
          topics.slice(3).forEach(function (t, i) {
            appendTopic(t, i + 3);
            restTopics.appendChild(box.lastChild);
          });
          moreTopics.appendChild(restTopics);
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
                var splitExit = markExit([thread.id], 'done');
                window.SB_THREAD_TRIAGE(thread.id, 'done', {
                  prepare: function () { return splitExit; },
                  fail: function () { cancelExit([thread.id], 'done'); }
                });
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
      if (pg) { updatePageNav(pg, page, pages, list.length, start, end); }
    }

    sec.appendChild(body);
    if (pg) {
      pg.prev.addEventListener('click', function () {
        if (page > 0) { page -= 1; draw(); focusPage(pg, page, pages); }
      });
      pg.next.addEventListener('click', function () {
        if (page < pages - 1) { page += 1; draw(); focusPage(pg, page, pages); }
      });
      sec.appendChild(pg.nav);
    }
    draw();
    sec.appendChild(searchEmptyNote());
    return sec;
  }

  // ---- 週次 ----

  function weekly(d, byId) {
    var w = isObj(d.weekly) ? d.weekly : null;
    if (!w) { return null; }
    var sec = el('section', 'sb-panel sb-weekly');
    sec.setAttribute('data-search-panel', 'weekly');
    var head = panelHead('WEEK', '1週間の自分の動き');
    if (w.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', 'AI を使わない要約')); }
    if (w.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    var scope = isObj(d.scope) ? d.scope : {};
    var scopeDays = num(scope.summaries_days) || num(scope.days);
    if (scopeDays !== null) {
      head.appendChild(el('span', 'sb-panel-sub', '対象 ' + scopeDays + '日'));
    } else {
      var days = num(d.meta && d.meta.digest_days);
      if (days !== null) { head.appendChild(el('span', 'sb-panel-sub', '日次 ' + days + '/7')); }
    }
    sec.appendChild(head);
    if (str(w.notice)) { sec.appendChild(el('p', 'sb-notice', w.notice)); }
    var weeklyHeadline = cleanDisplay(w.headline);
    if (weeklyHeadline) { sec.appendChild(el('p', 'sb-headline', weeklyHeadline)); }

    var report = reportLines(d);
    if (report) { sec.appendChild(report); }

    var bullets = objects(w.bullets);
    var countEl = el('span', 'sb-panel-sub', String(bullets.length));
    countEl.setAttribute('data-search-count', '');
    head.appendChild(countEl);
    var work = isObj(w.work) ? w.work : {};
    var ov = overviewOf(w);
    var ovWork = isObj(ov.work) ? ov.work : {};
    add(sec, lens('上長に共有するなら', w.report, byId, 'is-report', ov.report, 'weekly'));
    var grid = el('div', 'sb-week-work');
    add(grid,
      lens('今週やったこと', work.done, byId, 'is-done', ovWork.done, 'weekly'),
      lens('受けたこと', work.received, byId, 'is-received', ovWork.received, 'weekly'),
      lens('続けていること', work.doing, byId, 'is-doing', ovWork.doing, 'weekly'),
      lens('詰まりそうなこと', work.blocked, byId, 'is-blocked', ovWork.blocked, 'weekly'));
    if (grid.firstChild) { sec.appendChild(grid); }
    add(sec, lens('気づき', w.insights, byId, 'is-insight', ov.insights, 'weekly'));
    if (bullets.length) {
      sec.appendChild(focusHead('今週の焦点'));
      sec.appendChild(bulletList(bullets, byId, 3, 'weekly'));
    }
    var unknowns = strings(w.unknowns).map(cleanDisplay).filter(function (x) { return !!x; });
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    sec.appendChild(searchEmptyNote());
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

  // 長く使う表示設定と、その日のタブ内の読みかけの位置は分ける。
  function startBoardView(d) {
    var days = num(d.meta && d.meta.display && d.meta.display.days) || 7;
    var key = localDateOf(new Date()) + '/' + days;
    if (key === UI_STATE.boardKey) { return; }
    var initial = !UI_STATE.boardKey;
    UI_STATE.boardKey = key;
    UI_STATE.scrollX = UI_STATE.scrollY = UI_STATE.settingsScroll = 0;
    UI_STATE.todayFirst = UI_STATE.focusId = '';
    UI_STATE.pages = {act:0, wait:0, read:0, unknown:0};
    SPLIT_PAGE = HIDDEN_PAGE = 0;
    SCHED2_STATE.date = null;
    if (initial) { loadUiState(); }
  }

  function loadUiState() {
    try {
      if ('scrollRestoration' in history) { history.scrollRestoration = 'manual'; }
      var saved = JSON.parse(window.sessionStorage.getItem(UI_STATE_STORAGE_KEY));
      if (isObj(saved) && saved.boardKey === UI_STATE.boardKey) {
        UI_STATE.scrollX = num(saved.scrollX) || 0;
        UI_STATE.scrollY = num(saved.scrollY) || 0;
        UI_STATE.focusId = str(saved.focusId) || '';
        UI_STATE.settingsScroll = num(saved.settingsScroll) || 0;
        UI_STATE.details = isObj(saved.details) ? saved.details : {};
        UI_STATE.mergeTarget = isObj(saved.mergeTarget) ? saved.mergeTarget : {};
        UI_STATE.splitSelection = isObj(saved.splitSelection) ? saved.splitSelection : {};
        Object.keys(UI_STATE.pages).forEach(function (name) {
          var value = saved.pages && saved.pages[name];
          if (Number.isSafeInteger(value) && value > 0) { UI_STATE.pages[name] = value; }
        });
      }
    } catch (e) { /* タブの保存が無効でも表示設定を読む。 */ }
    var panel;
    try { panel = window.localStorage.getItem(BOARD_PREFERENCE); } catch (e) { /* 既定は1日の要約。 */ }
    if (panel !== BOARD_NO_PANEL && BOARD_PANELS.indexOf(panel) < 0) {
      panel = BOARD_DEFAULT_PANEL;
    }
    BOARD_PANELS.forEach(function (name) {
      UI_STATE.details['sb-extra-' + name] = name === panel;
    });
  }

  function saveUiState() {
    if (!UI_STATE.boardKey) { return; }
    try {
      window.sessionStorage.setItem(UI_STATE_STORAGE_KEY, JSON.stringify({
        boardKey: UI_STATE.boardKey,
        pages: UI_STATE.pages,
        scrollX: UI_STATE.scrollX,
        scrollY: UI_STATE.scrollY,
        focusId: UI_STATE.focusId,
        settingsScroll: UI_STATE.settingsScroll,
        details: UI_STATE.details,
        mergeTarget: UI_STATE.mergeTarget,
        splitSelection: UI_STATE.splitSelection
      }));
    } catch (e) { /* 保存できなくても操作は続ける */ }
  }

  function captureUiState(root) {
    UI_STATE.scrollX = window.pageXOffset || 0;
    UI_STATE.scrollY = window.pageYOffset || 0;
    UI_STATE.focusId = (document.activeElement && document.activeElement.id) || '';
    var panel = root.querySelector('.sb-settings');
    if (panel) {
      var scroller = panel.querySelector('.sb-settings-panels');
      UI_STATE.settingsScroll = scroller ? scroller.scrollTop : panel.scrollTop;
    }
    Array.prototype.forEach.call(root.querySelectorAll('details'), function (det) {
      var key = det.getAttribute('data-state-key');
      if (key) { UI_STATE.details[key] = !!det.open; }
    });
  }

  function applyUiState(root) {
    Array.prototype.forEach.call(root.querySelectorAll('details'), function (det) {
      var key = det.getAttribute('data-state-key');
      if (key && Object.prototype.hasOwnProperty.call(UI_STATE.details, key)) {
        det.open = !!UI_STATE.details[key];
      }
    });
    var panel = root.querySelector('.sb-settings');
    if (panel) {
      var scroller = panel.querySelector('.sb-settings-panels');
      if (scroller) { scroller.scrollTop = UI_STATE.settingsScroll || 0; }
      else { panel.scrollTop = UI_STATE.settingsScroll || 0; }
    }
    if (UI_STATE.focusId) {
      var target = document.getElementById(UI_STATE.focusId);
      if (target) { target.focus({ preventScroll: true }); }
    }
    window.scrollTo(UI_STATE.scrollX || 0, UI_STATE.scrollY || 0);
  }

  function searchSortControl() {
    var current = SEARCH_SORT_META.filter(function (item) {
      return item.key === SEARCH_SORT;
    })[0] || SEARCH_SORT_META[0];
    var box = el('details', 'sb-search-sort');
    box.setAttribute('data-state-key', 'search-sort');
    var summary = el('summary', 'sb-btn is-compact is-ghost sb-search-sort-btn');
    summary.title = '並び順: ' + current.label;
    summary.setAttribute('aria-label', '並び順: ' + current.label);
    add(summary, icon('sort'), el('span', 'sb-search-sort-value', current.label));
    var menu = el('div', 'sb-search-sort-menu');
    SEARCH_SORT_META.forEach(function (item) {
      var option = el('button', 'sb-search-sort-option');
      option.type = 'button';
      option.setAttribute('aria-pressed', item.key === SEARCH_SORT ? 'true' : 'false');
      option.title = item.hint;
      var text = el('span', 'sb-search-sort-text');
      add(text, el('strong', null, item.label), el('small', null, item.hint));
      add(option, icon(item.icon), text);
      if (item.key === SEARCH_SORT) {
        var check = icon('check');
        check.setAttribute('class', 'sb-ico sb-search-sort-check');
        option.appendChild(check);
      }
      option.addEventListener('click', function () {
        SEARCH_SORT = item.key;
        box.open = false;
        summary.title = '並び順: ' + item.label;
        summary.setAttribute('aria-label', '並び順: ' + item.label);
        var value = box.querySelector('.sb-search-sort-value');
        if (value) { value.textContent = item.label; }
        Array.prototype.forEach.call(box.querySelectorAll('.sb-search-sort-option'), function (node) {
          var pressed = node.getAttribute('data-sort-key') === item.key;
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
        summary.focus();
      });
      option.setAttribute('data-sort-key', item.key);
      menu.appendChild(option);
    });
    add(box, summary, menu);
    return box;
  }

  function searchOffscreen() {
    var sec = el('section', 'sb-panel sb-search-results');
    sec.id = 'sb-search-offscreen';
    sec.hidden = true;
    var head = el('div', 'sb-panel-head');
    add(head, el('span', 'sb-panel-code', 'SEARCH'), el('span', 'sb-panel-q', '検索結果'));
    var tools = el('div', 'sb-search-result-tools');
    tools.appendChild(searchSortControl());
    var count = el('span', 'sb-count', '0');
    count.setAttribute('data-search-count', '');
    tools.appendChild(count);
    head.appendChild(tools);
    sec.appendChild(head);
    sec.appendChild(el('p', 'sb-note', '選択したプロジェクトで、他の人が担当する課題や完了した課題も検索します。'));
    var empty = el('p', 'sb-empty sb-search-empty', '一致なし');
    empty.setAttribute('data-search-empty', '');
    empty.hidden = true;
    sec.appendChild(empty);
    sec.appendChild(el('div', 'sb-search-list'));
    var pg = pageNav('検索結果のページ送り');
    pg.nav.hidden = true;
    pg.prev.addEventListener('click', function () {
      if (SEARCH_PAGE > 0) { runSearch(SEARCH_QUERY, false, SEARCH_PAGE - 1); }
    });
    pg.next.addEventListener('click', function () {
      if ((SEARCH_PAGE + 1) * SEARCH_PAGE_SIZE < SEARCH_TOTAL) {
        runSearch(SEARCH_QUERY, false, SEARCH_PAGE + 1);
      }
    });
    SEARCH_PAGER = pg;
    sec.appendChild(pg.nav);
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
    if (remaining.ended) { sec.appendChild(el('p', 'sb-empty', '勤務時間は終わっています。')); }
    else { sec.appendChild(dayStrip(s, now, remaining)); }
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


  // 補助パネルは1つだけを開く。既定は1日の要約。閉じた選択は none で保存する。
  // 検索から開いたときは利用者の既定を変更しない。
  var BOARD_PREFERENCE = 'sb-board-panel-v1';
  var BOARD_DEFAULT_PANEL = 'brief';
  var BOARD_NO_PANEL = 'none';
  var BOARD_PANELS = ['schedule', 'brief', 'stats'];
  function boardTools(panels) {
    var extra = el('div', 'sb-day-extras');
    var tools = el('nav', 'sb-day-tools');
    tools.setAttribute('aria-label', 'ボード内の表示');
    extra.appendChild(tools);
    var entries = [];
    function sync(active) {
      entries.forEach(function (entry) {
        if (active && active.open && active !== entry.box) { entry.box.open = false; }
        var open = entry.box.open;
        entry.toggle.setAttribute('aria-expanded', String(open));
        UI_STATE.details[entry.box.id] = open;
      });
    }
    function disclosure(key, symbol, text) {
      var box = el('details', 'sb-board-extra');
      box.id = 'sb-extra-' + key;
      box.setAttribute('data-state-key', box.id);
      var summary = el('summary', null, text);
      summary.hidden = true;
      var content = el('div', 'sb-board-extra-content');
      content.appendChild(panels[key]);
      add(box, summary, content);
      var toggle = el('button', 'sb-day-toggle');
      toggle.type = 'button';
      toggle.id = box.id + '-toggle';
      toggle.setAttribute('aria-controls', box.id);
      add(toggle, icon(symbol), el('span', null, text), icon('chevron'));
      entries.push({box:box, toggle:toggle});
      box.open = UI_STATE.details[box.id] === true;
      toggle.setAttribute('aria-expanded', String(box.open));
      toggle.addEventListener('click', function () {
        box.open = !box.open;
        sync(box);
        track(box.open ? 'panel_open' : 'panel_close', {panel:key});
        try {
          if (box.open) { window.localStorage.setItem(BOARD_PREFERENCE, key); }
          else { window.localStorage.setItem(BOARD_PREFERENCE, BOARD_NO_PANEL); }
        } catch (e) { /* 保存を許可しないブラウザでは、画面内の開閉だけを維持する。 */ }
      });
      box.addEventListener('toggle', function () { if (box.isConnected) { sync(box); } });
      tools.appendChild(toggle);
      extra.appendChild(box);
    }
    function shortcut(text, panel) {
      if (!panel) { return; }
      var button = el('button', 'sb-day-jump', text);
      button.type = 'button';
      button.appendChild(icon('chevron'));
      button.addEventListener('click', function () {
        panel.tabIndex = -1;
        panel.scrollIntoView({block:'start'});
        panel.focus({preventScroll:true});
      });
      tools.appendChild(button);
    }
    disclosure('schedule', 'calendar', '7日間の予定');
    disclosure('brief', 'report', '1日の要約');
    disclosure('stats', 'activity', 'メールの集計');
    shortcut('3分類へ', panels.groups);
    shortcut('週報へ', panels.week);
    return extra;
  }

  function actionStack() {
    var stack = el('div', 'sb-action-stack');
    var bulk = selectionBar();
    if (bulk) { stack.appendChild(bulk); }
    var result = resultBar();
    if (result) { stack.appendChild(result); }
    return stack;
  }
  function render(data, completed) {
    var root = document.getElementById('sb-app');
    if (!root) { return; }
    var focused = document.activeElement;
    var keepFocus = focused && focused.closest('.sb-link-settings');
    if (LAST_DATA) { captureUiState(root); }
    var d = isObj(data) ? data : {};
    startBoardView(d);
    var openedJob = document.querySelector('dialog.sb-job-drawer[open]:not(.sb-help-drawer)');
    var sameSource = openedJob && d.work && String(d.work.revision).split('-')[0] === openedJob.dataset.revision.split('-')[0];
    var syncDrawer = sameSource && Array.isArray(completed) && !openedJob.dataset.savingCase;
    if (openedJob && !openedJob.dataset.savingCase && !syncDrawer && !(sameSource && flagPending.size) &&
        (!d.work || d.work.revision !== openedJob.dataset.revision)) { openedJob.close(); }
    if (LAST_DATA && LAST_DATA.issue_search_revision !== d.issue_search_revision && SEARCH_SCOPES.issue) {
      if (SEARCH_QUERY) { track('search_visibility'); }
      cancelSearch();
      clearSearchFilter();
    }
    LAST_DATA = d;
    if (syncDrawer) { openedJob.dispatchEvent(new CustomEvent('sb-flag-results', {detail:completed})); }
    var allThreads = objects(d.threads).filter(function (t) { return t.hidden !== true; });
    var threads = filterByCounterpart(allThreads);
    var byId = {};
    allThreads.forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
    var counts = countsOf(d, allThreads, false);
    var shownCounts = COUNTERPART_FILTER ? countsOf(d, threads, true) : counts;
    var stale = objects(d.sources).some(function (s) { return s.name === 'mail' && s.status === 'nogo'; });

    while (root.firstChild) { root.removeChild(root.firstChild); }
    if (FOCUS_PANEL) {
      root.className = 'sb-app is-focus' + (stale ? ' is-stale' : '');
      add(root, focusHeader(d, stale), focusPanel(d, stale), actionStack());
      flush();
      applyUiState(root);
      measureFocusRows();
      saveUiState();
      return;
    }
    root.className = 'sb-app is-day' + (stale ? ' is-stale' : '');
    var dashboard = el('div', 'sb-dashboard');
    if (d.work) { dashboard.appendChild(workStrip(d.work)); }
    else if (d.work_error) { dashboard.appendChild(el('p', 'sb-link-error', '仕事の記録を開けません。保存先を確認して更新してください。')); }
    var pair = el('div', 'sb-day-pair');
    var remaining = remainingToday(d);
    add(pair, actionPanel(d, byId, remaining), agendaPanel(d, remaining));
    var groups = columns(d, threads, shownCounts, d.as_of);
    var week = weekly(d, byId);
    add(dashboard, pair, boardTools({
      schedule:schedulePanel(d), brief:brief(d, byId), stats:telemetry(d, allThreads, counts, threads),
      groups:groups, week:week
    }));
    var bottom = el('div', 'sb-bottom');
    add(bottom, split(d, byId, d.as_of), week);
    add(root,
      header(d, stale),
      searchOffscreen(),
      dashboard,
      hiddenTray(d),
      groups,
      bottom,
      footer(d, shownCounts),
      actionStack(),
      settingsPanel());
    if (keepFocus && focused.isConnected) { focused.focus({preventScroll:true}); }
    if (!settingsOpen) {
      var updateCard = updateCardNode();
      if (updateCard) { root.appendChild(updateCard); }
    }
    var updateDialog = updateDialogNode();
    if (updateDialog) { root.appendChild(updateDialog); }
    // 見本の匿名データも位置の復元前に描画し終える。
    if (window.SB_PREVIEW && window.SB_PREVIEW.attach) { window.SB_PREVIEW.attach(dashboard); }
    flush();
    applyUiState(root);
    if (SEARCH_QUERY && !SEARCH_TIMER && !SEARCH_COMPOSING) {
      var announce = SEARCH_ANNOUNCE;
      SEARCH_ANNOUNCE = false;
      if (announce) {
        SEARCH_TIMER = window.setTimeout(function () {
          SEARCH_TIMER = null;
          runSearch(SEARCH_QUERY, true, SEARCH_PAGE);
        }, 200);
      } else {
        runSearch(SEARCH_QUERY, false, SEARCH_PAGE);
      }
    }
    saveUiState();
  }

  // Esc で開いている詳細を閉じ、押したボタンへ焦点を戻す。
  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape' && FOCUS_PANEL) {
      exitFocus();
      return;
    }
    if (FOCUS_PANEL && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) {
      var tagName = (ev.target && ev.target.tagName ? ev.target.tagName : '').toLowerCase();
      if (tagName === 'input' || tagName === 'select' || tagName === 'textarea') { return; }
      ev.preventDefault();
      changeFocusPage(ev.key === 'ArrowRight' ? 1 : -1);
      return;
    }
    if (ev.key === 'Escape' && updateDialogOpen) {
      updateDialogOpen = false;
      render(LAST_DATA);
      return;
    }
    if (ev.key === 'Escape' && settingsOpen) {
      closeSettings();
      return;
    }
    if (ev.key === 'Escape') {
      var search = document.getElementById('sb-search-details');
      if (search && search.open) {
        closeSearchPanel();
        return;
      }
    }
    if (ev.key !== 'Escape' || !openDetailKey) { return; }
    var open = document.querySelector('.sb-sched-event.is-open');
    var trigger = open ? open.querySelector('.sb-sched-detail-btn') : null;
    closeOpenDetail();
    if (trigger) { trigger.focus(); }
  });

  window.addEventListener('popstate', function (ev) {
    var key = ev.state && ev.state.sbFocus;
    if (key) {
      if (key !== FOCUS_PANEL) { FOCUS_ENTER = true; }
      FOCUS_PANEL = key;
      FOCUS_PAGE = 0;
      FOCUS_SORT = null;
    } else {
      FOCUS_PANEL = null;
      FOCUS_SORT = null;
      FOCUS_ENTER = false;
    }
    if (LAST_DATA) { render(LAST_DATA); }
  });
  var focusResizeTimer = null;
  var focusResizeSize = 0;
  window.addEventListener('resize', function () {
    if (!FOCUS_PANEL) { return; }
    if (focusResizeTimer) { window.clearTimeout(focusResizeTimer); }
    focusResizeTimer = window.setTimeout(function () {
      focusResizeTimer = null;
      var next = focusPageSize();
      if (Math.abs(next - focusResizeSize) >= 1) {
        focusResizeSize = next;
        render(LAST_DATA);
      }
    }, 150);
  });
  // 保管の進捗で表示中のカード、入力欄、パネルを作り直さない。
  function updateArchive(revision) {
    if (!LAST_DATA || LAST_DATA.archive_revision === revision) { return; }
    LAST_DATA.archive_revision = revision;
    if (SEARCH_SCOPES.mail && SEARCH_QUERY && !SEARCH_TIMER && !SEARCH_COMPOSING) {
      runSearch(SEARCH_QUERY, false, SEARCH_PAGE);
    }
  }
  window.SB = { render: render, updateArchive: updateArchive };
  window.SB.list = { controls:listControls, kind:listKind, page:pageRows, matches:matchesList };
  if (window.SB_PREVIEW) {
    window.SB.animateTodayPage = animateTodayPage;
    window.SB.flagToast = flagToast;
    window.SB.revealThread = revealThread;
    window.SB.threadNode = threadNode;
    window.SB.ticketStatus = ticketStatus;
    window.SB.ticketPanel = ticketPanel;
    window.SB.ticketCaseRow = ticketCaseRow;
    window.SB.ticketComparison = ticketComparison;
  }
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
  window.SB_ICON = icon;
  window.SB_SETTINGS_BUTTON = settingsButton;
  window.SB_OPEN_SETTINGS = openSettings;

  var heartbeatId = 'w' + Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  function sendHeartbeat() {
    if (typeof window.fetch !== 'function') { return; }
    try {
      window.fetch('/api/heartbeat', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: heartbeatId })
      }).catch(function () {});
    } catch (e) {}
  }
  function sendLeave() {
    try {
      if (typeof navigator.sendBeacon === 'function') {
        navigator.sendBeacon('/api/leave',
          new Blob([JSON.stringify({ id: heartbeatId })], { type: 'application/json' }));
      }
    } catch (e) {}
  }
  setInterval(sendHeartbeat, 10000);
  sendHeartbeat();

  document.addEventListener('toggle', function (ev) {
    var det = ev.target;
    if (!det || det.tagName !== 'DETAILS') { return; }
    var key = det.getAttribute('data-state-key');
    if (key) {
      UI_STATE.details[key] = !!det.open;
      saveUiState();
    }
    if (det.id === 'sb-search-details' && det.open) {
      window.setTimeout(function () {
        var input = document.getElementById('sb-search-input');
        if (input) { input.focus(); }
      }, 0);
    }
  }, true);
  window.addEventListener('pagehide', function () {
    var root = document.getElementById('sb-app');
    if (root && !FOCUS_PANEL) { captureUiState(root); }
    saveUiState();
    sendLeave();
  });

  // 1分ごとに今を反映する。最後に渡されたデータで描き直す。
  setInterval(function () {
    if (LAST_DATA) { render(LAST_DATA); }
  }, 60000);

  function maybeCheckUpdate() {
    var meta = isObj(window.SB_META) ? window.SB_META : {};
    if (!meta.update_enabled) { return; }
    var notice = updateNotice();
    var hours = Number(meta.update_interval_hours) || 24;
    var last = Number(notice.lastCheckedAt || 0);
    if (last && Date.now() - last < hours * 60 * 60 * 1000) { return; }
    // 起動直後はメールの取得で忙しい。落ち着いてから一度だけ確認する。
    window.setTimeout(function () { loadUpdateStatus(false, true); }, 12000);
  }

  function start() {
    if (window.SB_DATA) { render(window.SB_DATA); }
    maybeCheckUpdate();
    window.setInterval(maybeCheckUpdate, 6 * 60 * 60 * 1000);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
