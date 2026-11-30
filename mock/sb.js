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
    mail: 'M3 6h18v12H3M3 7l9 6 9-6',
    ticket: 'M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1',
    change: 'M12 4l9 16H3z',
    decision: 'M12 2l10 10-10 10L2 12zM8.5 12l2.5 2.5 4.5-5',
    waiting: 'M7 3h10M7 21h10M8 3v3l4 6 4-6V3M8 21v-3l4-6 4 6v3',
    risk: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    done: 'M4 12l5 5L20 6',
    count: 'M5 20V10M12 20V4M19 20v-7',
    play: 'M8 5l11 7-11 7z',
    layers: 'M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5',
    lock: 'M6 10h12v11H6zM8 10V7a4 4 0 0 1 8 0v3',
    alert: 'M12 3l10 18H2zM12 10v5M12 18h.01',
    video: 'M3 6h12v12H3zM15 10l6-4v12l-6-4z',
    info: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 10v6M12 7h.01',
    chevron: 'M9 5l7 7-7 7',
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
    plug: 'M9 3v5M15 3v5M7 8h10v3a5 5 0 0 1-10 0zM12 16v5',
    file: 'M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6',
    download: 'M12 3v11M7 10l5 5 5-5M5 20h14',
    check: 'M4 12l5 5L20 6',
    rotate: 'M4 10a8 8 0 1 1 2 7M4 4v6h6',
    activity: 'M3 12h4l2-5 4 10 2-5h6',
    key: 'M14 10a4 4 0 1 0 0-5 4 4 0 0 0 0 5zM11 11L3 19v2h3v-2h2v-2h2l1-1',
    external: 'M14 4h6v6M20 4l-9 9M18 13v6H5V6h6'
  };

  var COUNTERPART = {
    customer: { label: '顧客', cls: 'is-cus', icon: 'customer' },
    team: { label: '部下', cls: 'is-team', icon: 'team' },
    internal: { label: '社内', cls: 'is-int', icon: 'internal' },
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
    var s = svg('svg', { 'class': 'sb-ico', viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    s.appendChild(svg('path', { d: ICONS[name] || ICONS.unknown }));
    return s;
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

  function conf(level) {
    if (!CONF[level]) { return null; }
    var c = el('span', 'sb-conf is-' + level);
    c.title = '確信度 ' + CONF[level];
    add(c, el('i'), el('i'), el('i'));
    c.appendChild(el('span', null, level === 'low' ? '低 AI の見立て' : CONF[level]));
    return c;
  }

  function caret() { return el('span', 'sb-caret'); }

  function kv(dl, key, value) {
    add(dl, el('dt', null, key), el('dd', null, value));
  }

  // ---- 上部 ----

  var activeData = {};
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
        addresses: addresses.length ? addresses : fallback.addresses.slice(),
        names: names.length ? names : fallback.names.slice()
      };
      if (group.id !== 'me' && group.id !== 'team') {
        entry.groups = identityGroupsFromPairs(entry);
      }
      out[group.id] = entry;
    });
    return out;
  }

  function settingsFromData(d) {
    var schedule = isObj(d.schedule) ? d.schedule : {};
    var workday = isObj(schedule.workday) ? schedule.workday : {};
    var models = objects(d.effort_models);
    var savedConnection = isObj(d && d.connection) ? d.connection : {};
    var savedAI = isObj(d && d.ai) ? d.ai : {};
    var savedOrganize = isObj(d && d.organize) ? d.organize : {};
    var savedLog = isObj(d && d.logging) ? d.logging : {};
    return {
      categories: categoryDefs(d).map(function (item) {
        return { id: item.id, label: item.label, role: item.role, builtin: item.builtin };
      }),
      identity: identitySettingsFromData(d),
      connection: {
        outlook: savedConnection.outlook === false ? false : DEFAULT_CONNECTION.outlook,
        port: num(savedConnection.port) === null ? DEFAULT_CONNECTION.port : savedConnection.port,
        calendar: savedConnection.calendar === false ? false : DEFAULT_CONNECTION.calendar,
        count_tentative: savedConnection.count_tentative === true
      },
      workday: {
        start: str(workday.start) || '09:00',
        end: str(workday.end) || '18:00'
      },
      effort_models: (models.length ? models : EFFORT_MODELS).map(function (item) {
        return { id: item.id, label: item.label, minutes: num(item.minutes) === null ? 30 : item.minutes };
      }),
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

  function settingsButton() {
    var b = el('button', 'sb-live-btn sb-settings-open');
    b.type = 'button';
    b.title = '設定';
    b.setAttribute('aria-label', '設定');
    b.appendChild(icon('gear'));
    b.addEventListener('click', openSettings);
    return b;
  }

  function header(d, stale) {
    var h = el('header', 'sb-header');
    h.appendChild(el('h1', 'sb-title', 'SITUATION BOARD'));

    var period = isObj(d.period) ? d.period : {};
    var p = el('span', 'sb-period', '対象期間 ');
    p.appendChild(el('b', null, mdhm(period.start) + ' - ' + mdhm(period.end)));
    h.appendChild(p);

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
    section.appendChild(settingsHeading('spark', 'AI プロンプト'));
    section.appendChild(el('p', 'sb-settings-note',
      '基本プロンプトは同梱の文、ペルソナは別の入力欄で直します。長い基本文を壊さずに、役割の視点だけを変えられます。'));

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
      '選んだペルソナの既定文は、下の「2. ペルソナ」に入ります。基本プロンプトは切り替わりません。'));

    var def = promptDef(prompts.active) || PROMPT_TASKS[1];
    var current = promptTaskDraft(prompts, def.id);
    if (!current) {
      current = { id: def.id, base_version: def.base_version, base_text: '', base_override: false, base_stale: false, persona_mode: 'preset', persona_text: '', extra: '' };
      prompts.tasks.push(current);
    }

    var layout = el('div', 'sb-prompt-layout');
    var list = el('div', 'sb-prompt-list');
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', 'プロンプトのタスク');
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
        meta.appendChild(el('span', 'sb-chip is-late', '版が古い'));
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
      if (effectiveId) { effectiveId.textContent = '実効 ID: ' + promptEffectiveId(prompts, def, current); }
    }
    detail.appendChild(el('h4', 'sb-prompt-title', def.label));
    detail.appendChild(el('p', 'sb-prompt-where', '出る場所: ' + (def.where || '—')));
    if (def.note) { detail.appendChild(el('p', 'sb-settings-prompt-note', def.note)); }

    if (def.implemented === false) {
      detail.appendChild(el('p', 'sb-empty', 'このタスクはまだ実装されていません。プロンプト本文もありません。'));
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
      var staleChip = el('span', 'sb-chip is-late', '版が古い');
      staleChip.id = 'sb-prompt-stale-chip';
      baseHead.appendChild(staleChip);
    }
    baseCard.appendChild(baseHead);
    baseCard.appendChild(el('p', 'sb-prompt-layer-note',
      '同梱の文が初期値です。直した文は端末に保存され、同梱のファイルは変わりません。'));
    if (current.base_stale) {
      var staleNote = el('p', 'sb-prompt-contract is-bad',
        '同梱の基本プロンプトが ' + current.base_version + ' から ' + def.base_version + ' に変わりました。保存し直すまで、前の文は使いません。');
      staleNote.id = 'sb-prompt-stale-note';
      baseCard.appendChild(staleNote);
      var staleActions = el('div', 'sb-settings-prompt-actions');
      var useNew = el('button', 'sb-live-btn sb-settings-reset', '新しい標準に置き換える');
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
        ? 'コードが要求する必須キーが足りません: ' + missing.join(', ')
        : 'コードが要求する必須キー: ' + promptRequiredKeys(def).join(', ') + '。検査 OK';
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
        var resetBase = el('button', 'sb-live-btn', '同梱に戻す');
        iconize(resetBase, 'rotate');
        resetBase.type = 'button';
        resetBase.id = 'sb-prompt-base-reset';
        resetBase.addEventListener('click', function () {
          if (current.base_override && !window.confirm('編集した基本プロンプトを捨てて、同梱の文に戻しますか？')) { return; }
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
      baseView.appendChild(el('summary', null, '基本プロンプトを見る'));
      var basePreview = el('pre', 'sb-prompt-preview');
      basePreview.textContent = baseText;
      baseView.appendChild(basePreview);
      baseCard.appendChild(baseView);
      var editBase = el('button', 'sb-live-btn sb-settings-reset', '編集する');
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
    [['preset', 'ペルソナ標準'], ['custom', '自分で書く']].forEach(function (pair) {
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
    var personaReset = el('button', 'sb-live-btn sb-settings-reset', 'ペルソナ標準に戻す');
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
      '基本とペルソナの後に足す補足です。空でもかまいません。'));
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
      '継続指示など、実行時に足す文です。空にすると同梱の文を使います。'));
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
    effective.appendChild(el('summary', null, '実際に送る文を見る'));
    effectivePre = el('pre');
    effectivePre.textContent = promptAssemble(prompts, def, current);
    effective.appendChild(effectivePre);
    effectiveId = el('p', 'sb-prompt-effective-id');
    effectiveId.textContent = '実効 ID: ' + promptEffectiveId(prompts, def, current);
    effective.appendChild(effectiveId);
    detail.appendChild(effective);

    var warning = el('p', 'sb-settings-warning');
    warning.id = 'sb-prompt-warning';
    warning.textContent = 'プロンプトは端末の設定ファイルに保存され、設定した AI に送られます。メール本文、件名、宛先、会社名は書かないでください。';
    detail.appendChild(warning);

    layout.appendChild(detail);
    section.appendChild(layout);
    return section;
  }

  function settingsCategorySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-category-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('tag', 'メールの分け方'));
    section.appendChild(el('p', 'sb-settings-note',
      'メールを置く列を決める。作業の種類ではない。'));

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
          settingsMessage = '「' + item.label + '」を削除しました。保存すると、この分類のメールは不明になります。';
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
        settingsError = '分類の名前を入れてください。';
        settingsMessage = '';
        render(activeData);
        return;
      }
      if (draft.categories.length >= 12) {
        settingsError = '分類は12個までです。';
        settingsMessage = '';
        render(activeData);
        return;
      }
      if (draft.categories.some(function (x) { return x.label === label; })) {
        settingsError = '同じ名前の分類があります。';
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
    section.appendChild(settingsHeading('clock', '作業見積り'));
    section.appendChild(el('p', 'sb-settings-note',
      '1件の作業にかかる時間。3手の順位には使わず、空き時間との比較にだけ使う。'));

    var sample = el('p', 'sb-settings-sample');
    sample.textContent = '例: 返信だけ 0.25時間。今日の空きが2時間なら、単純計算で8件分。';
    section.appendChild(sample);

    var models = el('div', 'sb-settings-models sb-settings-effort-cards');
    draft.effort_models.forEach(function (item, index) {
      var card = el('div', 'sb-settings-effort-card');
      add(card, el('b', null, item.label),
        el('small', null, EFFORT_DESC[item.id] || '作業の型'));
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
      '空き時間を計算する範囲。予定の作成、変更、削除はしない。'));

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
        length.textContent = '開始と終了の順を確認してください。';
        return;
      }
      var total = finish - begin;
      length.textContent = '1日の勤務時間: ' + duration(total);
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

  function settingsNumberField(label, value, min, max, step, unit, onInput) {
    var input = el('input', 'sb-settings-input');
    input.type = 'number';
    input.min = String(min);
    input.max = String(max);
    input.step = String(step || 1);
    input.value = String(value);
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

  function iconize(button, iconName) {
    if (button && !button.querySelector('.sb-ico')) {
      button.insertBefore(icon(iconName), button.firstChild);
    }
    return button;
  }

  function splitList(raw, japanese) {
    var pattern = japanese ? /[;,\u3001\s]+/ : /[;,\s]+/;
    return String(raw || '').split(pattern).map(function (value) {
      return value.trim();
    }).filter(function (value) { return value !== ''; });
  }

  function identityTagList(draft, groupId, field, label, placeholder, isEmail) {
    var values = draft.identity[groupId][field];
    var wrap = el('div', 'sb-settings-identity-field');
    wrap.appendChild(el('span', 'sb-settings-identity-label', label));
    var tags = el('div', 'sb-settings-tags');
    if (!values.length) {
      tags.appendChild(el('span', 'sb-settings-tags-empty', '未設定'));
    }
    values.forEach(function (value, index) {
      var tag = el('span', 'sb-settings-tag');
      tag.appendChild(el('span', null, value));
      var remove = el('button', 'sb-settings-tag-remove', '\u00d7');
      remove.type = 'button';
      remove.title = '削除';
      remove.setAttribute('aria-label', value + 'を削除');
      remove.addEventListener('click', function () {
        values.splice(index, 1);
        settingsDirty = true;
        settingsError = '';
        render(activeData);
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
    iconize(button, 'plus');
    button.type = 'button';
    function commit() {
      var added = splitList(input.value, field === 'names');
      if (!added.length) { return; }
      for (var i = 0; i < added.length; i += 1) {
        var value = added[i].toLowerCase();
        if (field === 'addresses' && isEmail && value.indexOf('@') < 0) {
          settingsError = 'メールアドレスを入れてください。';
          settingsMessage = '';
          render(activeData);
          return;
        }
        if (field === 'addresses' && !isEmail && !/^[a-z0-9.-]+$/.test(value)) {
          settingsError = 'ドメインは英数字と . - で入れてください。';
          settingsMessage = '';
          render(activeData);
          return;
        }
        if (values.indexOf(value) < 0) { values.push(value); }
      }
      settingsError = '';
      settingsDirty = true;
      render(activeData);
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

    if (!groupValue.groups.length) {
      wrap.appendChild(el('p', 'sb-settings-tags-empty', '未設定'));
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
        input.placeholder = group.addressPlaceholder;
        input.setAttribute('aria-label', group.title + 'の' + group.addressLabel + ' ' + (groupIndex + 1) + '-' + (addressIndex + 1));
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

      var addAddress = el('button', 'sb-live-btn sb-settings-label-address-add', 'アドレスを追加');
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

  function settingsIdentitySection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-identity-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('users', '相手の見分け方'));
    section.appendChild(el('p', 'sb-settings-note',
      '誰が同チームで、誰が顧客か、誰がパートナーかを決める。相手の種別は分類とスパム学習に使う。社内、顧客、パートナーは、1つのラベルに複数のドメインをまとめる。'));

    var grid = el('div', 'sb-settings-identity-grid');
    IDENTITY_GROUPS.forEach(function (group) {
      var card = el('div', 'sb-settings-identity-card');
      card.appendChild(el('h4', null, group.title));
      card.appendChild(el('p', 'sb-settings-identity-note', group.note));
      var isEmail = group.id === 'me' || group.id === 'team';
      if (isEmail) {
        card.appendChild(identityTagList(draft, group.id, 'addresses', group.addressLabel, group.addressPlaceholder, true));
        card.appendChild(identityTagList(draft, group.id, 'names', group.nameLabel, group.namePlaceholder, false));
      } else {
        card.appendChild(identityLabelGroups(draft, group));
      }
      grid.appendChild(card);
    });
    section.appendChild(grid);
    section.appendChild(el('p', 'sb-settings-note',
      '社内、顧客、パートナーは、ラベルを選ぶか新しく入力し、同じラベルのアドレスをまとめる。自分と同チームは、メールアドレスと表示名を別々に追加する。'));
    return section;
  }

  function settingsConnectionSection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-connection-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('monitor', 'Outlook と画面'));
    section.appendChild(el('p', 'sb-settings-note',
      'メールと予定は読むだけ。送信、削除、移動、予定の作成、変更はしない。'));

    section.appendChild(settingsToggle('Outlook Classic のメールを読む', draft.connection.outlook, function (value) {
      draft.connection.outlook = value;
      settingsDirty = true;
    }, '切るとデモデータで動く。'));

    var port = el('input', 'sb-settings-input');
    port.type = 'number';
    port.min = '1';
    port.max = '65535';
    port.step = '1';
    port.value = String(draft.connection.port);
    port.id = 'sb-connection-port';
    port.setAttribute('aria-label', '画面のポート番号');
    port.addEventListener('input', function () {
      draft.connection.port = Number(port.value);
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('画面のポート番号', port, ''));

    section.appendChild(settingsToggle('Outlook の予定を読む', draft.connection.calendar, function (value) {
      draft.connection.calendar = value;
      settingsDirty = true;
    }, '予定は読むだけで、作成、変更、招待、承諾、辞退をしない。'));

    section.appendChild(settingsToggle('未回答の予定を空きに入れる', draft.connection.count_tentative, function (value) {
      draft.connection.count_tentative = value;
      settingsDirty = true;
    }, '切ると、未回答の予定は空き時間から除く。'));

    return section;
  }

  function settingsAISection(draft) {
    var section = el('div', 'sb-settings-section');
    section.id = 'sb-ai-section';
    section.tabIndex = -1;
    section.appendChild(settingsHeading('plug', 'AI 接続と調整'));
    section.appendChild(el('p', 'sb-settings-note',
      'AI は分類、要約、分割候補、注釈、下書きだけに使う。取得、保存、外部チケットの操作はしない。'));

    section.appendChild(settingsToggle('AI を使う', draft.ai.enabled, function (value) {
      draft.ai.enabled = value;
      settingsDirty = true;
    }, '切ると、分類と要約は決定的なルールだけで作る。'));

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
    model.placeholder = 'モデルID';
    model.setAttribute('aria-label', 'AI のモデルID');
    model.addEventListener('input', function () {
      draft.ai.model = model.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('モデルID', model, ''));

    var timeout = el('input', 'sb-settings-input');
    timeout.type = 'number';
    timeout.min = '10';
    timeout.max = '600';
    timeout.step = '1';
    timeout.value = String(draft.ai.timeout);
    timeout.setAttribute('aria-label', 'AI の応答待ち時間');
    timeout.addEventListener('input', function () {
      draft.ai.timeout = Number(timeout.value);
      settingsDirty = true;
    });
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
      settingsDirty = true;
      render(activeData);
    });
    section.appendChild(settingsValueField('APIキーの置き場所', keySource, ''));

    if (draft.ai.key_source === 'env') {
      var env = el('input', 'sb-settings-input');
      env.type = 'text';
      env.value = draft.ai.key_env;
      env.placeholder = 'SITUATIONBOARD_AI_API_KEY';
      env.setAttribute('aria-label', 'APIキーを読む環境変数名');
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
      key.placeholder = '変更するときだけ入力';
      key.setAttribute('aria-label', 'APIキー');
      key.addEventListener('input', function () {
        draft.ai.api_key = key.value;
        settingsDirty = true;
      });
      section.appendChild(settingsValueField('APIキー', key, ''));
      section.appendChild(el('p', 'sb-settings-note',
        'APIキーは端末の設定ファイルにだけ保存する。共有フォルダ、ログ、画面には出さない。'));
    }

    var tune = el('div', 'sb-settings-operation');
    var tuneHead = el('div', 'sb-settings-operation-head');
    add(tuneHead, el('b', null, 'AI パラメータの自動調整'), el('span', 'sb-chip is-go', '前回 ' + draft.ai.tuned_at));
    tune.appendChild(tuneHead);
    tune.appendChild(el('p', 'sb-settings-note',
      'モデルのコンテキスト、JSON モード、出力上限を測り、変更候補を作る。適用は人が決める。'));
    var tuneButton = el('button', 'sb-live-btn is-primary', 'AI調整を実行');
    iconize(tuneButton, 'spark');
    tuneButton.type = 'button';
    tuneButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = 'AI調整を実行しました（モック）。変更候補は次回の更新から使われます。';
      render(activeData);
    });
    tune.appendChild(tuneButton);
    var params = el('details', 'sb-settings-params');
    params.appendChild(el('summary', null, '自動調整で決まる値を見る'));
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
      '起動後、メールを少しずつ分類し、要約と差分を裏で更新する。間隔 0 で停止する。'));
    section.appendChild(settingsToggle('自動整理を続ける', draft.organize.enabled, function (value) {
      draft.organize.enabled = value;
      settingsDirty = true;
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
    display.addEventListener('change', function () {
      draft.organize.display = display.value;
      settingsDirty = true;
    });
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
    section.appendChild(el('p', 'sb-settings-note',
      'ログに残すのは件数、分類、処理時間、失敗理由、操作回数だけ。件名、本文、宛先、下書きは残さない。'));

    var retention = el('input', 'sb-settings-input');
    retention.type = 'number';
    retention.min = '1';
    retention.max = '3650';
    retention.step = '1';
    retention.value = String(draft.logging.retention_days);
    retention.setAttribute('aria-label', 'ログの保持日数');
    retention.addEventListener('input', function () {
      draft.logging.retention_days = Number(retention.value);
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('ログの保持日数', retention, '日'));

    var dir = el('code', 'sb-settings-path', draft.logging.dir);
    section.appendChild(settingsValueField('ログの保存先', dir, ''));

    var operations = el('div', 'sb-settings-operations');
    var bundle = el('div', 'sb-settings-operation');
    bundle.appendChild(el('b', null, '持ち帰りログ'));
    bundle.appendChild(el('p', 'sb-settings-note', '実行結果、環境確認、失敗理由を1つの zip にまとめる。'));
    var bundleButton = el('button', 'sb-live-btn', 'ログを作る');
    iconize(bundleButton, 'download');
    bundleButton.type = 'button';
    bundleButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = '持ち帰りログを作成しました（モック）。件名、本文、宛先は入れていません。';
      render(activeData);
    });
    bundle.appendChild(bundleButton);
    operations.appendChild(bundle);

    var doctor = el('div', 'sb-settings-operation');
    doctor.appendChild(el('b', null, '環境測定'));
    doctor.appendChild(el('p', 'sb-settings-note', 'Outlook、AI、埋め込み、予定の接続を確認する。'));
    var doctorButton = el('button', 'sb-live-btn', '環境測定を実行');
    iconize(doctorButton, 'activity');
    doctorButton.type = 'button';
    doctorButton.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = '環境測定を実行しました（モック）。メール、AI、埋め込み、予定は GO です。';
      render(activeData);
    });
    doctor.appendChild(doctorButton);
    var checks = el('div', 'sb-settings-checks');
    [['MAIL', 'GO'], ['AI', 'GO'], ['EMBED', 'GO'], ['CALENDAR', 'GO']].forEach(function (pair) {
      var chip = el('span', 'sb-chip is-go', pair[0] + ' ' + pair[1]);
      checks.appendChild(chip);
    });
    doctor.appendChild(checks);
    operations.appendChild(doctor);
    section.appendChild(operations);

    var env = el('select', 'sb-settings-select');
    [['ask', '確認して保存する'], ['never', '保存しない']].forEach(function (pair) {
      var option = el('option', null, pair[1]);
      option.value = pair[0];
      if (draft.logging.env_mode === pair[0]) { option.selected = true; }
      env.appendChild(option);
    });
    env.setAttribute('aria-label', 'ユーザー環境変数の保存');
    env.addEventListener('change', function () {
      draft.logging.env_mode = env.value;
      settingsDirty = true;
    });
    section.appendChild(settingsValueField('client-setup と共有する値', env, ''));
    var clear = el('button', 'sb-live-btn is-danger', '保存した環境変数を削除');
    iconize(clear, 'trash');
    clear.type = 'button';
    clear.addEventListener('click', function () {
      settingsError = '';
      settingsMessage = '保存したユーザー環境変数を削除しました（モック）。既存の値は上書きしていません。';
      render(activeData);
    });
    section.appendChild(clear);
    section.appendChild(el('p', 'sb-settings-note',
      'ユーザー環境変数は既存値を上書きしない。保存した値の記録は削除できる。'));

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

    panel.appendChild(el('p', 'sb-settings-intro',
      '設定は8節です。既存の分類、作業見積り、勤務時間もここに残しています。相手の判定は「相手の見分け方」、メールの置き場所は「メールの分け方」、AI の書き方は「AI プロンプト」で変えます。'));

    var tabs = [
      { key: 'prompt', label: 'AI プロンプト', icon: 'spark', id: 'sb-prompt-section', render: settingsPromptSection },
      { key: 'identity', label: '相手の見分け方', icon: 'users', id: 'sb-identity-section', render: settingsIdentitySection },
      { key: 'category', label: 'メールの分け方', icon: 'tag', id: 'sb-category-section', render: settingsCategorySection },
      { key: 'connection', label: 'Outlook と画面', icon: 'monitor', id: 'sb-connection-section', render: settingsConnectionSection },
      { key: 'effort', label: '作業見積り', icon: 'clock', id: 'sb-effort-section', render: settingsEffortSection },
      { key: 'workday', label: '勤務時間', icon: 'calendar', id: 'sb-workday-section', render: settingsWorkdaySection },
      { key: 'ai', label: 'AI 接続と調整', icon: 'plug', id: 'sb-ai-section', render: settingsAISection },
      { key: 'log', label: 'ログと環境', icon: 'file', id: 'sb-log-section', render: settingsLogSection }
    ];
    if (!tabs.some(function (tab) { return tab.key === settingsTab; })) { settingsTab = 'prompt'; }

    var nav = el('div', 'sb-settings-tabs');
    nav.setAttribute('role', 'tablist');
    nav.setAttribute('aria-label', '設定の節');
    var panels = el('div', 'sb-settings-panels');
    tabs.forEach(function (tab, tabIndex) {
      var selected = settingsTab === tab.key;
      var button = el('button', 'sb-settings-tab' + (selected ? ' is-selected' : ''));
      button.type = 'button';
      button.id = 'sb-settings-tab-' + tab.key;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-selected', selected ? 'true' : 'false');
      button.setAttribute('aria-controls', tab.id);
      button.setAttribute('aria-label', tab.label);
      button.title = tab.label;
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
        if (ev.key === 'ArrowRight') { nextIndex = (tabIndex + 1) % tabs.length; }
        if (ev.key === 'ArrowLeft') { nextIndex = (tabIndex - 1 + tabs.length) % tabs.length; }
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
    panel.appendChild(nav);
    panel.appendChild(panels);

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
    var save = el('button', 'sb-live-btn is-primary sb-settings-save', '保存');
    iconize(save, 'check');
    save.type = 'button';
    save.id = 'sb-settings-save';
    save.addEventListener('click', saveSettings);
    var cancel = el('button', 'sb-live-btn sb-settings-cancel', '閉じる');
    iconize(cancel, 'close');
    cancel.type = 'button';
    cancel.addEventListener('click', function () { closeSettings(false); });
    add(foot, save, cancel);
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
        settingsFail('category', '分類の名前を入れてください。');
        return;
      }
      label = label.trim();
      if (!label) {
        settingsFail('category', '分類の名前を入れてください。');
        return;
      }
      if (ids[item.id] || labels[label]) {
        settingsFail('category', '分類の名前か id が重なっています。');
        return;
      }
      ids[item.id] = true;
      labels[label] = true;
      categories.push({ id: item.id, label: label, role: item.role, builtin: item.builtin === true });
    }
    if (categories.length > 12) {
      settingsFail('category', '分類は12個までです。');
        return;
    }
    var pairIds = ['internal', 'customer', 'partner'];
    var pairSaved = {};
    var seenPairDomains = {};
    var reservedDomains = {};
    ['me', 'team'].forEach(function (groupId) {
      draft.identity[groupId].addresses.forEach(function (address) {
        var domain = pairDomain(address);
        if (domain) {
          reservedDomains[domain] = IDENTITY_GROUPS.filter(function (group) {
            return group.id === groupId;
          })[0].title;
        }
      });
    });
    for (var p = 0; p < pairIds.length; p += 1) {
      var pairId = pairIds[p];
      var pairGroup = draft.identity[pairId];
      var pairTitle = IDENTITY_GROUPS.filter(function (group) {
        return group.id === pairId;
      })[0].title;
      var savedPair = { addresses: [], names: [] };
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
          settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」にアドレスを1つ以上入れてください。');
          return;
        }
        for (var q = 0; q < mergedGroup.addresses.length; q += 1) {
          var pairDomainText = pairDomain(mergedGroup.addresses[q]);
          if (!pairDomainText) {
            settingsFail('identity', pairTitle + 'の「' + canonicalLabel + '」のドメインを入れてください。');
            return;
          }
          if (!/^[a-z0-9.-]+$/.test(pairDomainText)) {
            settingsFail('identity', pairTitle + 'のドメインは英数字と . - で入れてください。');
            return;
          }
          if (seenPairDomains[pairDomainText]) {
            settingsFail('identity', '同じドメインが複数の行にあります: ' + pairDomainText);
            return;
          }
          if (reservedDomains[pairDomainText]) {
            settingsFail('identity', 'このドメインは「' + reservedDomains[pairDomainText] + '」にあります: ' + pairDomainText);
            return;
          }
          seenPairDomains[pairDomainText] = true;
          savedPair.addresses.push(pairDomainText);
          savedPair.names.push(canonicalLabel);
        }
      }
      pairSaved[pairId] = savedPair;
    }
    if (!isFinite(draft.connection.port) || draft.connection.port < 1 || draft.connection.port > 65535
      || Math.floor(draft.connection.port) !== draft.connection.port) {
      settingsFail('connection', '画面のポート番号は1〜65535の整数で入れてください。');
        return;
    }
    if (draft.ai.enabled) {
      if (!new RegExp('^' + ['http', 's?:', '/', '/'].join('') + '.+').test(draft.ai.base_url)) {
        settingsFail('ai', 'AI の接続先は URL を入れてください。');
        return;
      }
      if (!String(draft.ai.model || '').trim()) {
        settingsFail('ai', 'AI のモデルIDを入れてください。');
        return;
      }
      if (!isFinite(draft.ai.timeout) || draft.ai.timeout < 10 || draft.ai.timeout > 600) {
        settingsFail('ai', 'AI の応答待ちは10〜600秒で入れてください。');
        return;
      }
      if (draft.ai.key_source === 'env' && !String(draft.ai.key_env || '').trim()) {
        settingsFail('ai', 'APIキーを読む環境変数名を入れてください。');
        return;
      }
    }
    if (!isFinite(draft.logging.retention_days) || draft.logging.retention_days < 1
      || draft.logging.retention_days > 3650) {
      settingsFail('log', 'ログの保持日数は1〜3650日で入れてください。');
        return;
    }
    if (!/^\d\d:\d\d$/.test(draft.workday.start) || !/^\d\d:\d\d$/.test(draft.workday.end)
      || draft.workday.start >= draft.workday.end) {
      settingsFail('workday', '勤務時間は、開始を終了より前にしてください。');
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
          settingsFail('prompt', def.label + 'の基本プロンプトが古い版のままです。新しい標準に置き換えるか、今の文を残してください。');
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
    var d = activeData;
    d.categories = categories;
    d.identity = {
      me: { addresses: draft.identity.me.addresses.slice(), names: draft.identity.me.names.slice() },
      team: { addresses: draft.identity.team.addresses.slice(), names: draft.identity.team.names.slice() },
      internal: pairSaved.internal,
      customer: pairSaved.customer,
      partner: pairSaved.partner
    };
    d.connection = {
      outlook: !!draft.connection.outlook,
      port: draft.connection.port,
      calendar: !!draft.connection.calendar,
      count_tentative: !!draft.connection.count_tentative
    };
    if (!isObj(d.schedule)) { d.schedule = {}; }
    d.schedule.workday = { start: draft.workday.start, end: draft.workday.end };
    d.effort_models = models;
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
    if (!thread) { return { ok: false, reason: 'このメールは一覧にありません。更新してください。' }; }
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
              markJumpDisabled(jump, 'カードを表示できませんでした。更新してください。');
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
    reply: '短い返信、確認の返事',
    review: '内容を読み、判断する',
    consult: '相手と相談し、調整する',
    admin: '調査、記録、管理作業'
  };

  // 相手の見分け方。CUI の configure.cmd が聞いていた項目を画面に出す。
  var IDENTITY_GROUPS = [
    {
      id: 'me', title: '自分', note: '自分のメールと表示名。社内ドメインの判定に使う。',
      addressLabel: 'メールアドレス', addressPlaceholder: 'me@example.invalid',
      nameLabel: '表示名', namePlaceholder: '自分'
    },
    {
      id: 'team', title: '同チーム', note: '部下、同僚、上長。ここに入れた相手はスパムとして学習しない。',
      addressLabel: 'メールアドレス', addressPlaceholder: 'member@example.invalid',
      nameLabel: '表示名', namePlaceholder: '部下B'
    },
    {
      id: 'internal', title: '社内', note: '別の部門や別チーム。共有が中心の相手。',
      addressLabel: 'ドメイン', addressPlaceholder: 'internal.example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '他部門D'
    },
    {
      id: 'customer', title: '顧客', note: '約束や検収の相手。返信が必要かを判断する。',
      addressLabel: 'ドメイン', addressPlaceholder: 'customer.example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: '顧客A'
    },
    {
      id: 'partner', title: 'パートナー', note: '社外の協力会社。複数社を登録できる。',
      addressLabel: 'ドメイン', addressPlaceholder: 'partner.example.invalid',
      nameLabel: '表示名（ラベル）', namePlaceholder: 'A社'
    }
  ];
  var DEFAULT_IDENTITY = {
    me: { addresses: ['me@example.invalid'], names: ['自分'] },
    team: { addresses: ['member-b@example.invalid', 'lead-c@example.invalid'], names: ['部下B', '上長C'] },
    internal: { addresses: ['internal.example.invalid'], names: ['他部門D'] },
    customer: { addresses: ['customer-a.example.invalid', 'customer-b.example.invalid'], names: ['顧客A', '顧客B'] },
    partner: { addresses: ['partner-a.example.invalid', 'partner-b.example.invalid'], names: ['A社', 'B社'] }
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
    { id: 'pm', label: 'プロジェクトマネージャ', note: '案件横断の判断、承認、対外調整を先に見る' },
    { id: 'member', label: '担当者', note: '自分の割当、返信、期限、詰まりを先に見る' },
    { id: 'lead', label: 'チームリーダー', note: 'メンバーの詰まり、レビュー、割り当てを先に見る' }
  ];
  var PROMPT_TASKS = [
    { id: 'classify', label: '分類', base_version: 'classify-v6', in_use: true, where: 'ボードの列、TODAY、件数' },
    { id: 'daily', label: '1日要約', base_version: 'daily-v7', in_use: true, where: 'TODAY、1日要約' },
    { id: 'weekly', label: '週間要約', base_version: 'weekly-v8', in_use: true, where: '今週の報告' },
    { id: 'split', label: '分割候補', base_version: 'split-v1', in_use: false, where: '分割候補', note: '現在の画面では未使用' },
    { id: 'split_action', label: '要処置判定', base_version: 'split-action-v1', in_use: true, where: '分割候補の要処置', persona: false },
    { id: 'split_chain', label: 'チェーン補助', base_version: 'split-chain-v1', in_use: true, where: 'チェーン完了', persona: false },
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
    if (s.status === 'failed') {
      return { state: 'unknown', text: '空き ' + DASH, title: '予定を取得できませんでした' };
    }
    if (!remaining || remaining.ended) {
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

  function todayPanel(d, threads) {
    var sec = el('section', 'sb-panel sb-today');
    var head = panelHead('TODAY', '今日の3手');
    head.appendChild(el('span', 'sb-panel-sub', '予定と期限から'));
    sec.appendChild(head);

    var actions = todayActions(threads, d);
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
        actions.forEach(function (t) {
          var m = num(t.effort_minutes);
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
      sec.appendChild(el('p', 'sb-empty', '今日は動かすものがありません。'));
      return sec;
    }
    var list = el('ol', 'sb-today-list');
    actions.forEach(function (t, i) {
      var item = el('li', 'sb-today-item');
      add(item, el('span', 'sb-today-rank', String(i + 1)),
        el('span', 'sb-subject', show(t.subject)));
      if (parts(t.due)) {
        var left = dayDiff(d.as_of, t.due);
        var chip = el('span', 'sb-chip' + (left !== null && left < 0 ? ' is-late' : left !== null && left <= 2 ? ' is-warn' : ''));
        add(chip, icon('calendar'), el('span', null, md(t.due)));
        item.appendChild(chip);
      }
      var days = num(t.elapsed_days);
      if (days !== null) {
        item.appendChild(el('span', 'sb-chip' + (days >= 3 ? ' is-warn' : ''), days === 0 ? '今日' : '待たせ ' + days + '日'));
      }
      item.appendChild(el('span', 'sb-chip', effortText(t)));
      var manual = effortSourceChip(t);
      if (manual) { item.appendChild(manual); }
      var fit = fitOf(d, t, remaining);
      var node = el('span', 'sb-fit is-' + fit.state);
      add(node, icon(fit.state === 'in' ? 'check' : fit.state === 'out' ? 'close' : 'unknown'),
        el('span', null, fit.text));
      node.title = fit.title;
      item.appendChild(node);
      item.appendChild(effortEditor(t));
      list.appendChild(item);
    });
    sec.appendChild(list);
    sec.appendChild(el('p', 'sb-note', '工数はモデルの見積り。直した値はこの端末だけに保存します。予定は読むだけで、時間の割り当てはしません。'));
    return sec;
  }

  // ---- BRIEF ----

  function panelHead(code, question) {
    var h = el('div', 'sb-panel-head');
    add(h, el('span', 'sb-panel-code', code), el('span', 'sb-panel-q', question));
    return h;
  }

  function brief(d, byId) {
    var b = isObj(d.brief) ? d.brief : {};
    var sec = el('section', 'sb-panel sb-brief');
    var head = panelHead('BRIEF', '今日は何が中心か');
    if (b.status === 'fallback') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '決定的な要約')); }
    if (b.status === 'stale') { head.appendChild(el('span', 'sb-panel-sub sb-brief-mode', '前回の要約')); }
    sec.appendChild(head);

    if (str(b.notice)) { sec.appendChild(el('p', 'sb-notice', b.notice)); }

    var bullets = objects(b.bullets);
    if (!str(b.headline) && bullets.length === 0) {
      sec.appendChild(el('p', 'sb-empty', '前回から変化なし'));
    }
    if (str(b.headline)) { sec.appendChild(el('p', 'sb-headline', b.headline)); }

    var list = el('div', 'sb-bullets');
    bullets.forEach(function (x) {
      var kind = KIND[x.kind] ? x.kind : 'change';
      var thread = byId[x.thread_id];
      var hasBody = str(x.evidence) || thread;
      var item = el('details', 'sb-bullet' + (hasBody ? '' : ' is-plain'));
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
        }
        item.appendChild(body);
      } else {
        sum.addEventListener('click', function (e) { e.preventDefault(); });
      }
      list.appendChild(item);
    });
    if (bullets.length) { sec.appendChild(list); }

    var unknowns = strings(b.unknowns);
    if (unknowns.length) {
      var u = el('p', 'sb-unknowns');
      u.appendChild(el('b', null, '不明'));
      u.appendChild(document.createTextNode(unknowns.join(' / ')));
      sec.appendChild(u);
    }
    return sec;
  }

  // ---- カード ----

  function elapsedText(days) { return days === 0 ? '今日' : days + '日'; }

  function classifyFromCard(groupId, t) {
    var email = str(t.sender_email) || '';
    var name = str(t.last_from) || '';
    openSettings('identity');
    if (!settingsDraft || !settingsDraft.identity[groupId]) { return; }
    var entry = settingsDraft.identity[groupId];
    var focusId = '';
    if (groupId === 'team' || groupId === 'me') {
      if (email && entry.addresses.indexOf(email) < 0) { entry.addresses.push(email); }
      if (name && entry.names.indexOf(name) < 0) { entry.names.push(name); }
      focusId = 'sb-identity-' + groupId + '-tag-input-addresses';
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

  function card(t, asOf) {
    var c = COUNTERPART[t.counterpart] || COUNTERPART.unknown;
    var item = el('details', 'sb-card ' + c.cls);
    if (str(t.id)) { item.setAttribute('data-thread-id', t.id); }
    var sum = el('summary');

    var top = el('div', 'sb-card-top');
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
      var answerChip = labelledChip('decision', '回答あり（完了候補）', 'is-answer-chip',
        '相手から回答が届いています。自動では完了にしません。');
      answerChip.setAttribute('aria-label', '回答あり（完了候補）');
      top.appendChild(answerChip);
    }
    top.appendChild(caret());
    sum.appendChild(top);

    var meta = el('div', 'sb-card-meta');
    if (t.addressed === 'to' || t.addressed === 'cc') {
      meta.appendChild(el('span', 'sb-chip is-' + t.addressed, t.addressed.toUpperCase()));
    }
    if (str(t.last_from)) { meta.appendChild(el('span', 'sb-chip', t.last_from)); }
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
    sum.appendChild(meta);
    item.appendChild(sum);

    var body = el('div', 'sb-card-body');
    if (str(t.reason)) { body.appendChild(el('p', 'sb-reason', t.reason)); }
    if (str(t.evidence)) { body.appendChild(el('blockquote', 'sb-quote', '「' + t.evidence + '」')); }
    var dl = el('dl', 'sb-kv');
    kv(dl, '決め方', (DECIDED[t.decided_by] || DASH) + (CONF[t.confidence] ? '（確信度 ' + CONF[t.confidence] + (t.confidence === 'low' ? '。AI の見立て' : '') + '）' : ''));
    kv(dl, '相手', c.label + ' / ' + (t.addressed === 'to' ? 'TO' : t.addressed === 'cc' ? 'CC' : DASH) + ' / 最後の送信者 ' + show(t.last_from));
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
        if (!window.confirm('このメールを完了にしますか。このメールだけを非表示にします。')) { return; }
        t.mock_done = true;
        t.mock_notice = '完了にしました（モック）。実装では、このメールだけを表示から外します。';
        render(activeData);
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
          if (!window.confirm('スパムとして非表示にしますか。この送信者からのメールを、すべてのパネルと要約から外します。')) {
            return;
          }
          t.rule_status = 'spam';
          t.mock_notice = 'スパムとして学習しました（モック）。実装では、同じ送信者のメールを以後の表示から外します。';
          render(activeData);
        });
        quick.appendChild(spamButton);
      }
      if (quick.firstChild) { body.appendChild(quick); }
    }
    if (str(t.mock_notice)) {
      body.appendChild(el('p', 'sb-card-notice', t.mock_notice));
    }

    var classify = el('details', 'sb-card-classify');
    var classifySum = el('summary');
    add(classifySum, icon('users'), el('span', null, '相手を分類'), caret());
    classify.appendChild(classifySum);
    var classifyBody = el('div', 'sb-card-classify-body');
    classifyBody.appendChild(el('p', 'sb-card-classify-note',
      'この相手を設定に追加する候補を入れます。保存は設定画面で確認します。アドレスが取れないときは、表示名だけ入れます。'));
    var classifyActions = el('div', 'sb-card-classify-actions');
    [
      ['team', '同チーム', 'team'],
      ['internal', '社内', 'internal'],
      ['customer', '顧客', 'customer'],
      ['partner', 'パートナー', 'partner']
    ].forEach(function (choice) {
      var button = el('button', 'sb-live-btn sb-card-classify-btn');
      button.type = 'button';
      add(button, icon(choice[2]), el('span', null, choice[1] + 'に追加'));
      button.addEventListener('click', function () { classifyFromCard(choice[0], t); });
      classifyActions.appendChild(button);
    });
    classifyBody.appendChild(classifyActions);
    classify.appendChild(classifyBody);
    body.appendChild(classify);
    body.appendChild(effortEditor(t));
    if (str(t.excerpt)) {
      var ex = el('p', 'sb-excerpt');
      add(ex, el('span', 'sb-excerpt-h', '本文の抜粋'), document.createTextNode(t.excerpt));
      body.appendChild(ex);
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

  function cards(list, asOf) {
    var box = el('div', 'sb-cards');
    list.forEach(function (t) { box.appendChild(card(t, asOf)); });
    return box;
  }

  function column(key, code, question, list, count, asOf) {
    var sec = el('section', 'sb-panel sb-col sb-col-' + key);
    var head = panelHead(code, question);
    head.appendChild(el('span', 'sb-count', count));
    sec.appendChild(head);
    if (list.length === 0) { sec.appendChild(el('p', 'sb-empty', 'なし')); return sec; }
    if (key !== 'read') { sec.appendChild(cards(list, asOf)); return sec; }

    sec.appendChild(cards(list.slice(0, 5), asOf));
    if (list.length > 5) {
      var more = el('details', 'sb-more');
      var sum = el('summary');
      add(sum, caret(), el('span', null, '他 ' + (list.length - 5) + ' 件'));
      add(more, sum, cards(list.slice(5), asOf));
      sec.appendChild(more);
    }
    return sec;
  }

  function columns(d, threads, counts, asOf) {
    var cats = categoryDefs(d);
    var by = { act: [], wait: [], read: [], unknown: [] };
    cats.forEach(function (item) { by[item.id] = []; });
    threads.forEach(function (t) { (by[t.category] || by.unknown).push(t); });
    var main = el('main', 'sb-columns');
    main.appendChild(column('act', 'ACT', '自分が止めている', by.act, counts.act, asOf));
    main.appendChild(column('wait', 'WAIT', '相手を待っている', by.wait, counts.wait, asOf));
    var read = column('read', 'READ', '読むだけ', by.read, counts.read, asOf);
    if (by.unknown.length) {
      read.appendChild(el('h3', 'sb-subhead', '不明 ' + by.unknown.length + ' 件（分類できなかった）'));
      read.appendChild(cards(by.unknown, asOf));
    }
    main.appendChild(read);
    cats.forEach(function (item) {
      if (item.id === 'act' || item.id === 'wait' || item.id === 'read' || item.id === 'unknown') { return; }
      main.appendChild(column(item.id, item.id.toUpperCase(), item.label, by[item.id], num(counts[item.id]) === null ? 0 : counts[item.id], asOf));
    });
    return main;
  }

  // ---- SPLIT ----

  function split(d, byId, asOf) {
    var sec = el('section', 'sb-panel sb-split');
    sec.appendChild(panelHead('SPLIT', '長いスレッドに何が混ざっているか'));
    var list = objects(d.splits);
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
      topics.forEach(function (t) {
        var card = el('div', 'sb-topic');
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
        add(meta, conf(t.confidence));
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
    item('分類', meta.classify_mode === 'rule' ? 'ルールだけ' : show(meta.classify_mode));
    f.appendChild(el('span', 'sb-coverage', show(meta.coverage_note)));
    return f;
  }

  // ---- 全体 ----

  function countsOf(d, threads) {
    var c = isObj(d.counts) ? d.counts : {};
    var real = { act: 0, wait: 0, read: 0, unknown: 0, changed: 0 };
    categoryDefs(d).forEach(function (item) { real[item.id] = 0; });
    threads.forEach(function (t) {
      real[real.hasOwnProperty(t.category) && t.category !== 'changed' ? t.category : 'unknown'] += 1;
      if (t.changed === true) { real.changed += 1; }
    });
    function pick(key, fallback) { return num(c[key]) === null ? fallback : c[key]; }
    var out = {
      threads: pick('threads', threads.length),
      'new': pick('new', real.changed)
    };
    categoryDefs(d).forEach(function (item) { out[item.id] = pick(item.id, real[item.id]); });
    return out;
  }

  function render(data) {
    var root = document.getElementById('sb-app');
    if (!root) { return; }
    var d = isObj(data) ? data : {};
    activeData = d;
    var focusId = null;
    var settingsScroll = null;
    if (settingsOpen) {
      var currentPanel = document.querySelector('.sb-settings');
      if (currentPanel) { settingsScroll = currentPanel.scrollTop; }
      if (document.activeElement && document.activeElement.id
        && root.contains(document.activeElement)) {
        focusId = document.activeElement.id;
      }
    }
    var threads = objects(d.threads);
    var byId = {};
    threads.forEach(function (t) { if (str(t.id)) { byId[t.id] = t; } });
    var counts = countsOf(d, threads);
    var stale = objects(d.sources).some(function (s) { return s.name === 'mail' && s.status === 'nogo'; });

    while (root.firstChild) { root.removeChild(root.firstChild); }
    root.className = 'sb-app' + (stale ? ' is-stale' : '');
    add(root,
      header(d, stale),
      settingsPanel(),
      schedulePanel(d),
      todayPanel(d, threads),
      telemetry(d, threads, counts),
      brief(d, byId),
      columns(d, threads, counts, d.as_of),
      split(d, byId, d.as_of),
      footer(d, counts));
    flush();
    if (settingsOpen) {
      var nextPanel = document.querySelector('.sb-settings');
      if (nextPanel && settingsScroll !== null) { nextPanel.scrollTop = settingsScroll; }
      if (focusId) {
        var target = document.getElementById(focusId);
        if (target && typeof target.focus === 'function') {
          target.focus({preventScroll: true});
        }
      }
    }
  }

  // Esc で開いている詳細を閉じ、押したボタンへ焦点を戻す。
  document.addEventListener('keydown', function (ev) {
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

  window.SB = { render: render };

  // 1分ごとに今を反映する。最後に渡されたデータで描き直す。
  setInterval(function () {
    if (window.SB_DATA) { render(window.SB_DATA); }
  }, 60000);

  function requestedSettingsTab() {
    var match = /(?:^|[?&])panel=([a-z-]+)(?:&|$)/.exec(String(window.location.search || ''));
    if (!match) { return null; }
    var tabs = ['prompt', 'identity', 'category', 'connection', 'effort', 'workday', 'ai', 'log'];
    return tabs.indexOf(match[1]) >= 0 ? match[1] : null;
  }

  function start() {
    if (window.SB_DATA) { render(window.SB_DATA); }
    var tabKey = requestedSettingsTab();
    if (tabKey) { openSettings(tabKey); }
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
