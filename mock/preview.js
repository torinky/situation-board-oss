/* 本体の sb.js / app.js をそのまま読み、サーバーの応答だけ匿名データで置き換える。
 * index.html の connect-src 'none' と合わせて、未実装の操作も外に出さない。 */
(function () {
  'use strict';

  var kit, source, data, settings, undo, connections, refreshing = false;
  var options = new URLSearchParams(window.location.search);
  var page = 0, size = 3, queue = [], pendingFocus = '';
  var root = document.getElementById('sb-app');
  var drawer, drawerSource, work, mailQueue, revision = 0;

  function copy(value) { return JSON.parse(JSON.stringify(value)); }

  // 本体の優先順位を先頭に残す。期限付きは分類や案件にかかわらずスレッドごとに1回だけ出す。
  function actionsFor(view) {
    var visible = new Map(), used = new Set(), first = [];
    view.threads.forEach(function (t) {
      if (t.id && !t.hidden && t.status !== 'done' && t.status !== 'spam') { visible.set(t.id, t); }
    });
    (view.actions || []).forEach(function (action) {
      if (first.length < size && visible.has(action.thread_id) && !used.has(action.thread_id)) {
        first.push(action);
        used.add(action.thread_id);
      }
    });
    var rest = Array.from(visible.values()).filter(function (t) {
      return !used.has(t.id) && typeof t.due === 'string' && /^\d{4}-\d{2}-\d{2}/.test(t.due) && isFinite(Date.parse(t.due));
    }).sort(function (a, b) {
      return Date.parse(a.due) - Date.parse(b.due) || (b.elapsed_days || 0) - (a.elapsed_days || 0)
        || a.id.localeCompare(b.id);
    });
    // 単独で開くサンプルにはサーバーの順位がない場合もある。
    if (!first.length && rest.length < size && !view.actions) {
      visible.forEach(function (t) {
        if (rest.length < size && t.category === 'act' && rest.indexOf(t) < 0) { rest.push(t); }
      });
    }
    return first.concat(rest.map(function (t) {
      var category = (view.categories || []).find(function (item) { return item.id === t.category; });
      return { thread_id: t.id, title: t.subject, due: t.due, due_source: t.due_source, due_basis: t.due_basis,
        reason: (category ? category.label : t.category) + '・' + (t.due ? '期限を確認する' : '対応を確認する') };
    }));
  }

  function selectPage(view, actions) {
    queue = actions;
    page = Math.max(0, Math.min(page, Math.ceil(queue.length / size) - 1));
    var start = page * size;
    view.actions = queue.slice(start, start + size);
  }

  function refreshToday(flagChanged) {
    if (flagChanged) {
      source.search_revision = 'mock-' + (++revision);
      page = 0;
      window.SB.render(currentView());
      return;
    }
    // 仕事が変わっても、メール側の抽出や優先順の計算はやり直さない。
    var next = work.today(mailQueue);
    if (JSON.stringify(next) === JSON.stringify(queue)) { return; }
    selectPage(data, next);
    window.SB.render(data);
  }

  function currentView() {
    var view = Object.assign({}, source);
    var days = source.meta.display.days;
    var range = (source.mock_ranges || {})[days];
    var ids = range && new Set(range.ids);
    // 組み込みの見本は本体が計算した ID を使う。単独の見本も取得日の0時に合わせる。
    var stamp = source.as_of || source.generated_at || '';
    var zone = (stamp.match(/Z$|[+-]\d\d:\d\d$/) || [''])[0];
    var end = Date.parse(stamp);
    var start = Date.parse(stamp.slice(0, 10) + 'T00:00:00' + zone) - (days - 1) * 86400000;
    view.threads = source.threads.filter(function (t) {
      if (t.hidden) { return false; }
      if (ids) { return ids.has(t.id); }
      var at = t.last_at || '';
      var when = Date.parse(at && !/Z$|[+-]\d\d:\d\d$/.test(at) ? at + zone : at);
      if (!isFinite(when) || !isFinite(start)) { return !Number.isInteger(t.elapsed_days) || t.elapsed_days < days; }
      return start <= when && when <= end;
    });
    if (work) { view.threads = view.threads.map(work.projectMail); }
    var shown = new Set(view.threads.filter(function (t) { return !t.hidden; }).map(function (t) { return t.id; }));
    view.splits = (source.splits || []).filter(function (item) { return shown.has(item.thread_id); });
    if (range) {
      view.period = range.period;
      view.counts = range.counts;
      view.actions = range.actions;
      view.report_lines = range.report_lines;
      if (view.weekly) { view.weekly = Object.assign({}, view.weekly, { report_lines: range.report_lines }); }
    } else if (source.sample_priorities) {
      var priorities = days === 1 ? source.sample_priorities.today : source.sample_priorities.normal;
      view.actions = priorities.filter(function (pair) { return shown.has(pair[0]); }).map(function (pair) {
        var thread = view.threads.find(function (t) { return t.id === pair[0]; });
        return { thread_id: thread.id, title: thread.subject, due: thread.due, reason: pair[1] };
      });
    }
    var hidden = source.threads.filter(function (t) { return t.hidden; });
    if (hidden.length || undo) {
      view.hidden = { count: hidden.length, threads: hidden.map(function (t) {
        return { thread_id: t.id, title: t.subject, status: t.status, subject: t.subject };
      }) };
    }
    if (hidden.length || (!range && view.threads.length !== source.threads.length)) { delete view.counts; }
    mailQueue = actionsFor(view);
    selectPage(view, work ? work.today(mailQueue) : mailQueue);
    data = view;
    window.SB_DATA = view;
    return view;
  }

  function select(fixture) {
    if (work) { work.dispose(); work = null; }
    if (drawer) {
      var open = drawer.querySelector('dialog[open]');
      if (open) { open.close(); }
      drawer.replaceChildren();
      drawerSource = null;
    }
    document.body.classList.remove('is-ticket-drawer');
    source = copy(fixture);
    source.search_revision = 'mock-' + (++revision);
    source.threads = source.threads || [];
    if (source.ticket_demo) {
      drawerSource = source;
      work = window.SB_WORK_PREVIEW(kit, source, drawer, root, refreshToday);
    }
    source.meta = source.meta || {};
    var display = source.meta.display || {};
    display.days = Number(options.get('days')) || display.days || 7;
    source.meta.display = display;
    source.scope = Object.assign({}, source.scope, { days: display.days });
    var total = source.threads.length;
    if (!source.meta.organized && total) {
      var classified = source.threads.filter(function (t) { return t.decided_by === 'llm'; }).length;
      source.meta.organized = { threads: classified, total: total, remaining: total - classified };
    }
    source.threads.forEach(function (t) {
      if (!t.local_action) { t.local_action = { kind: 'open_mail', thread_id: t.id }; }
    });
    var schedule = source.schedule;
    if (schedule) {
      [schedule.today].concat(schedule.week || []).forEach(function (day) {
        ((day || {}).events || []).forEach(function (e) {
          if (!e.local_action) { e.local_action = { kind: 'open_event', event_id: e.id }; }
        });
      });
    }
    settings = kit.settings(source);
    connections.reset();
    settings.connection.count_tentative = !!(schedule && schedule.count_tentative);
    page = 0;
    undo = null;
    currentView();
    if (window.SB) { window.SB.render(data); }
  }

  function setRange(days) {
    if (!(days > 0)) { return; }
    source.meta.display.days = source.scope.days = days;
    options.set('days', days);
    if (/^(file:|https?:)$/.test(location.protocol)) { history.replaceState(null, '', '?' + options + location.hash); }
    page = 0;
    window.SB.render(currentView());
  }

  function effort(body) {
    var t = source.threads.find(function (row) { return row.id === body.thread_id; });
    if (!t) { return; }
    if (!t._base) {
      t._base = { effort_model: t.effort_model, effort_minutes: t.effort_minutes,
        effort_source: t.effort_source, effort_model_label: t.effort_model_label };
    }
    if (body.reset) { Object.assign(t, t._base); return; }
    var model = settings.effort_models.find(function (item) { return item.id === body.model_id; });
    t.effort_minutes = model ? model.minutes : body.minutes;
    t.effort_model = model ? model.id : null;
    t.effort_model_label = model ? model.label : null;
    t.effort_source = 'manual';
  }

  function triage(path, body) {
    var restore = path.endsWith('/undo');
    var ids = restore ? (undo || []) : (body.thread_ids || [body.thread_id]);
    var active = restore || body.status === 'active' || body.kind === 'clear' || path.endsWith('/restore-all');
    var affected = [];
    source.threads.forEach(function (t) {
      if (path.endsWith('/restore-all') ? !t.hidden : ids.indexOf(t.id) < 0) { return; }
      if (!!t.hidden === !active) { return; }
      affected.push(t.id);
      t.hidden = !active;
      t.status = active ? 'active' : (body.status || body.kind || 'done');
    });
    if (affected.length) { source.search_revision = 'mock-' + (++revision); }
    undo = active ? [] : affected;
    return { ok: true, applied: affected.length, restored: active ? affected.length : 0,
      undo_token: undo.length ? 'mock' : null, view: currentView() };
  }

  function reply(url, request) {
    var parts = String(url).split('?'), path = parts[0], params = new URLSearchParams(parts[1]);
    var body = request && request.body ? JSON.parse(request.body) : {};
    var write = request && request.method === 'POST';
    if (path === '/api/search') {
      var result = kit.search(work ? Object.assign({}, source, {threads:source.threads.map(work.projectMail),
        projectIssues:work.searchIssues()}) : source, params);
      return result;
    }
    if (path === '/api/view') { return data; }
    if (path === '/api/effort') { effort(body); return { ok: true, view: currentView() }; }
    if (path.indexOf('/api/triage/') === 0 || path === '/api/sender-rule') { return triage(path, body); }
    if (path === '/api/settings') {
      if (!write) { return copy(settings); }
      Object.assign(settings, body);
      connections.save(settings.connection.outlook);
      if (body.categories) { source.categories = body.categories; }
      if (body.effort_models) { source.effort_models = body.effort_models; }
      if (source.schedule && (body.workday || body.connection)) {
        var s = source.schedule;
        if (body.workday) { s.workday = body.workday; }
        if (body.connection) {
          s.enabled = body.connection.calendar;
          s.count_tentative = body.connection.count_tentative;
        }
        [s.today].concat(s.week || []).forEach(function (day) { if (day) { delete day.free_blocks; } });
      }
      return { ok: true, view: currentView() };
    }
    if (path === '/api/outlook/folders') { return { ok: true, folders: kit.folders }; }
    if (path === '/api/update/status') { return kit.update; }
    if (path === '/api/refresh/start') { refreshing = true; return { ok: true, job_id: 1 }; }
    if (path === '/api/refresh/status') {
      var running = refreshing;
      refreshing = false;
      return { status: running ? 'running' : 'idle', job_id: 1, manual: true, steps: [], detail: '見本を更新しています' };
    }
    if (path === '/api/open-mail' || path === '/api/open-event') {
      kit.toast('モックでは Outlook を開きません。');
      return { ok: true };
    }
    if (['/api/heartbeat', '/api/client-info', '/api/client-event', '/api/client-error',
         '/api/first-run', '/api/archive/status'].indexOf(path) >= 0) { return { ok: true }; }
    kit.toast('外部サービスはモックから操作できません。');
    return { ok: false, error: 'モックでは実行できません。' };
  }

  // 本体用の通信処理を読み込む前に閉じる。未知の要求を実サーバーに転送しない。
  window.fetch = function (url, request) {
    return Promise.resolve().then(function () {
      var value = reply(url, request);
      return { ok: value.ok !== false, json: function () { return Promise.resolve(value); } };
    });
  };
  navigator.sendBeacon = function () { return false; };

  function pager(today) {
    var total = queue.length, start = page * size;
    var head = today.querySelector('.sb-panel-head');
    var count = head.querySelector('.sb-count');
    count.textContent = String(total);
    var rows = today.querySelectorAll('.sb-action');
    rows.forEach(function (row, i) {
      row.querySelector('.sb-action-rank').textContent = String(start + i + 1);
      var form = row.querySelector('.sb-effort-form');
      if (!form) { return; }
      var hint = form.querySelector('.sb-effort-hint'), error = form.querySelector('.sb-effort-error');
      hint.id = 'sb-today-hint-' + i;
      error.id = 'sb-today-error-' + i;
      error.setAttribute('role', 'alert');
      form.querySelector('.sb-effort-number').setAttribute('aria-describedby', hint.id + ' ' + error.id);
    });
    if (work) {
      var foot = today.querySelector('.sb-note:last-child');
      if (foot) {
        foot.textContent = '期限の近いメールと自分が動く課題を、仕事ごとに表示します。見積りの変更はこの端末だけに保存します。';
      }
    }
    if (total <= size) { return; }
    var nav = kit.el('nav', 'sb-pager sb-today-pager');
    nav.setAttribute('aria-label', '今日の3手のページ送り');
    var label = kit.el('span', 'sb-page-label', (start + 1) + '〜' + (start + rows.length) + ' / ' + total + '件');
    label.setAttribute('aria-live', 'polite');
    function arrow(delta, name, text) {
      var button = kit.el('button', 'sb-live-btn sb-page-btn sb-page-' + name);
      button.type = 'button';
      button.id = 'sb-today-' + name;
      button.title = text;
      button.setAttribute('aria-label', text);
      button.appendChild(kit.icon('chevron'));
      button.disabled = delta < 0 ? page === 0 : start + size >= total;
      button.addEventListener('click', function () {
        page += delta;
        pendingFocus = button.id;
        window.SB.render(currentView());
      });
      return button;
    }
    nav.append(arrow(-1, 'prev', '前のページ'), label, arrow(1, 'next', '次のページ'));
    count.remove();
    head.appendChild(nav);
    var line = today.querySelector('.sb-today-line');
    var parts = line.textContent.split('見積りは合計');
    if (parts.length === 2) {
      line.textContent = parts[0];
      line.appendChild(kit.el('span', 'sb-today-estimate', 'このページの見積りは合計' + parts[1]));
    }
    if (start + size < total) {
      // 次のページに進む前に、直近の期限を確認できるようにする。
      var due = queue[start + size].due;
      if (due) {
        var hint = kit.el('span', 'sb-today-more', '次のページの最短期限 ' + due.slice(5, 10).replace('-', '/'));
        head.insertBefore(hint, nav);
      }
    } else if (page) {
      head.insertBefore(kit.el('span', 'sb-today-more', '期限が近い順'), nav);
    }
    if (pendingFocus) {
      window.SB.animateTodayPage(today, pendingFocus === 'sb-today-next' ? 1 : -1);
      var target = document.getElementById(pendingFocus);
      (target.disabled ? nav.querySelector('button:enabled') : target).focus({ preventScroll: true });
      pendingFocus = '';
    }
  }

  // 配置、予定、開閉は本体が描画する。見本は匿名の仕事とメールをつなぐ。
  function arrange(dashboard) {
    var today = dashboard.querySelector('.sb-today');
    kit.setActive(data);
    pager(today);
    if (drawerSource !== source) {
      drawerSource = source;
      drawer.replaceChildren();
      kit.tickets(drawer, {}, source.threads);
    }
    today.querySelectorAll('.sb-action').forEach(function (row, i) {
      var action = data.actions[i];
      kit.todayDetail(row, row.querySelector('.sb-action-title'), action.thread_id || action.work_key);
      if (action.work_key) { row.querySelector('.sb-action-detail').dataset.workKey = action.work_key; }
    });
    if (work) { work.attach(dashboard); }
    else {
      var help = kit.action('使い方を見る', 'sb-w-guide', 'info', function () { window.SB_HELP_ONLY(kit); });
      dashboard.prepend(help);
    }
    if (kit.update && (kit.update.applying || kit.update.dialog)) {
      root.appendChild(kit.updateDialog());
    } else if (kit.update && kit.update.available && !root.querySelector('.sb-update-card')) {
      var card = kit.updateCard();
      if (card) { root.appendChild(card); }
    }
  }

  function openIssue(issue) {
    if (issue.job) { work.searchDetail(issue.key); }
    else { kit.toast('モックでは外部のページを開きません。'); }
  }

  function previewArchive() {
    var state = options.get('example') || 'running';
    var data = {messages:152, running:state === 'running', pending:state === 'retry' ? 1 : 0,
      cursor:{folder_index:30,total_folders:33,item_offset:152}, last:{ok:true, partial:true}};
    if (state === 'error') { data.last = {ok:false, error:'com_timeout'}; }
    if (state === 'done' || state === 'empty') {
      data.last = {ok:true, done:true, folders:33};
      if (state === 'empty') { data.messages = 0; }
    }
    window.SB.renderArchiveStatus(data);
  }

  function install(helpers) {
    kit = helpers;
    connections = window.SB_CONNECTIONS(kit, function (services, flags) {
      page = 0;
      if (work) { work.configure(services, flags); }
    });
    kit.openConnections = connections.open;
    drawer = kit.el('div', 'sb-preview-tickets');
    document.body.appendChild(drawer);
    if (window.SB_DATA) { select(window.SB_DATA); }
    new MutationObserver(function () {
      connections.mount(root.querySelector('.sb-settings'));
    }).observe(root, { childList: true });
    document.addEventListener('click', function (event) {
      var link = event.target.closest('a');
      if (!link) { return; }
      event.preventDefault();
      if (link.classList.contains('sb-range-btn')) {
        setRange(Number(new URLSearchParams(link.getAttribute('href')).get('days')));
      } else { kit.toast('モックでは外部のページを開きません。'); }
      event.stopPropagation();
    }, true);
    document.addEventListener('DOMContentLoaded', function () {
      window.SB_SET_RANGE = setRange;
      if (options.get('panel') === 'archive') { previewArchive(); return; }
      if (options.get('panel') === 'project-search') {
        setTimeout(function () {
          var input = root.querySelector('#sb-search-input');
          input.value = '移行';
          input.dispatchEvent(new Event('input', {bubbles:true}));
        }, 80);
        return;
      }
      if (options.get('panel') === 'outlook') { setTimeout(function () { window.SB_OPEN_SETTINGS('connection'); }, 0); return; }
      if (options.get('panel') === 'integrations') { setTimeout(function () { connections.open(options.get('service')); }, 0); return; }
      if (options.get('panel') === 'tasks') {
        setTimeout(function () { if (work) { work.taskPreview(options.get('example')); } }, 0);
        return;
      }
      if (options.get('panel') === 'share') {
        setTimeout(function () { if (work) { work.sharePreview(); } }, 0);
        return;
      }
      if (options.get('panel') === 'reply-comment') {
        setTimeout(function () { if (work) { work.replyPreview(options.get('example')); } }, 0);
        return;
      }
      if (options.get('panel') === 'flag-progress') {
        setTimeout(function () { if (work) { work.flagPreview(); } }, 0);
        return;
      }
      if (options.get('panel') === 'issue-mail') {
        setTimeout(function () {
          var target = root.querySelector('.sb-action-detail[data-work-key="基盤移行/GITLAB-45"]');
          if (target) { target.click(); }
        }, 0);
        return;
      }
      if (options.get('panel') === 'related') {
        setTimeout(function () { if (work) { work.relatedPreview(options.get('example')); } }, 0);
        return;
      }
      if (options.get('panel') === 'linked-mail') {
        setTimeout(function () {
          var entry = root.querySelector('.sb-col-wait .sb-w-entry[data-ticket-state="linked"]');
          if (entry) { entry.scrollIntoView({block:'center'}); entry.click(); }
        }, 0);
        return;
      }
      if (options.get('panel') === 'help') {
        setTimeout(function () {
          var entry = root.querySelector('.sb-w-guide');
          if (entry) { entry.click(); }
        }, 0);
        return;
      }
      var tab = kit.tab();
      if (tab || options.get('first-run') === '1') {
        setTimeout(function () { window.SB_OPEN_SETTINGS(tab || 'connection'); }, 0);
      }
    });
  }

  window.SB_PREVIEW = { openIssue:openIssue, install: install, select: select, attach: arrange };
})();
