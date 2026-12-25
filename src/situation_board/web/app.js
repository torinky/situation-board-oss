/* IE11 など、fetch と Promise がないブラウザでも操作を止めない。 */
(function () {
  if (typeof window.Promise !== 'function') {
    function SB_Promise(executor) {
      var self = this;
      self._state = 0;
      self._value = undefined;
      self._queue = [];
      function settle(state, value) {
        if (self._state !== 0) { return; }
        if (state === 1 && value && typeof value.then === 'function') {
          value.then(function (v) { settle(1, v); }, function (e) { settle(2, e); });
          return;
        }
        self._state = state;
        self._value = value;
        setTimeout(function () {
          self._queue.forEach(function (fn) { fn(); });
          self._queue = [];
        }, 0);
      }
      function resolve(value) { settle(1, value); }
      function reject(error) { settle(2, error); }
      try { executor(resolve, reject); } catch (e) { reject(e); }
    }
    SB_Promise.prototype.then = function (onFulfilled, onRejected) {
      var self = this;
      return new SB_Promise(function (resolve, reject) {
        function run() {
          try {
            var fn = self._state === 1 ? onFulfilled : onRejected;
            if (typeof fn !== 'function') {
              (self._state === 1 ? resolve : reject)(self._value);
              return;
            }
            resolve(fn(self._value));
          } catch (e) { reject(e); }
        }
        if (self._state === 0) { self._queue.push(run); } else { setTimeout(run, 0); }
      });
    };
    SB_Promise.prototype.catch = function (onRejected) { return this.then(null, onRejected); };
    window.Promise = SB_Promise;
  }

  if (typeof window.fetch !== 'function') {
    window.fetch = function (url, options) {
      options = options || {};
      return new window.Promise(function (resolve, reject) {
        var xhr = new XMLHttpRequest();
        xhr.open(options.method || 'GET', url, true);
        var headers = options.headers || {};
        Object.keys(headers).forEach(function (key) {
          try { xhr.setRequestHeader(key, headers[key]); } catch (e) { /* 無視 */ }
        });
        xhr.onload = function () {
          var body = xhr.responseText;
          resolve({
            ok: xhr.status >= 200 && xhr.status < 300,
            status: xhr.status,
            text: function () { return window.Promise.resolve(body); },
            json: function () {
              return new window.Promise(function (ok, ng) {
                try { ok(JSON.parse(body)); } catch (e) { ng(e); }
              });
            }
          });
        };
        xhr.onerror = function () { reject(new Error('network')); };
        xhr.ontimeout = function () { reject(new Error('timeout')); };
        xhr.send(options.body || null);
      });
    };
  }
})();

/* 実アプリの操作。モックの描画には触らず、更新と環境確認だけを足す。 */
(function () {
  'use strict';

  function queryValue(name) {
    var match = new RegExp('[?&]' + name + '=([^&]*)').exec(window.location.search || '');
    return match ? decodeURIComponent(match[1]) : null;
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined && text !== null) { e.textContent = String(text); }
    return e;
  }

  function post(url, body, options) {
    options = options || {};
    var controller = options.timeoutMs && window.AbortController ? new window.AbortController() : null;
    var timer = null;
    var init = {
      method: 'POST',
      keepalive: !!body && body.action === 'complete_batch',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    };
    if (controller) { init.signal = controller.signal; }
    function done() {
      if (timer !== null) { clearTimeout(timer); timer = null; }
    }
    try {
      var request = fetch(url, init);
      if (controller) {
        timer = setTimeout(function () { controller.abort(); }, options.timeoutMs);
      }
      return request.then(function (r) {
        return r.json().then(function (v) { return { ok: r.ok, value: v }; });
      }).then(function (result) { done(); return result; }, function (error) { done(); throw error; });
    } catch (e) {
      done();
      return window.Promise.reject(e);
    }
  }

  function get(url) {
    try {
      return fetch(url, { headers: { 'Accept': 'application/json' } }).then(function (r) {
        return r.json().then(function (v) { return { ok: r.ok, value: v }; });
      });
    } catch (e) {
      return window.Promise.reject(e);
    }
  }

  function notice(text, duration) {
    var box = el('div', 'sb-toast', text);
    document.body.appendChild(box);
    setTimeout(function () { box.remove(); }, duration || 4200);
  }

  var actionBusy = null;
  var actionBusyCount = 0;
  var actionBusyTimer = null;

  function actionStart(text) {
    actionBusyCount += 1;
    if (!actionBusy) {
      actionBusy = el('div', 'sb-busy');
      actionBusy.setAttribute('role', 'status');
      actionBusy.setAttribute('aria-live', 'polite');
      actionBusy.appendChild(el('span', 'sb-busy-spin'));
      actionBusy.appendChild(el('span', 'sb-busy-text', text || '更新中…'));
      document.body.appendChild(actionBusy);
    } else {
      actionBusy.querySelector('.sb-busy-text').textContent = text || '更新中…';
    }
    document.body.classList.add('is-busy');
    if (actionBusyTimer) { clearTimeout(actionBusyTimer); }
    actionBusyTimer = setTimeout(function () {
      actionBusyCount = 0;
      actionEnd();
    }, 30000);
  }

  function actionEnd() {
    actionBusyCount = Math.max(0, actionBusyCount - 1);
    if (actionBusyCount > 0) { return; }
    if (actionBusyTimer) { clearTimeout(actionBusyTimer); actionBusyTimer = null; }
    if (actionBusy) { actionBusy.remove(); actionBusy = null; }
    document.body.classList.remove('is-busy');
  }

  function syncSoon() {
    // 操作の直後は返ってきた view で描く。その後の AI 再整理も拾う。
    setTimeout(pollView, 1200);
    setTimeout(pollView, 6000);
  }

  function progressPanel() {
    var existing = document.getElementById('sb-progress');
    if (existing) { return existing; }
    var panel = el('div', 'sb-progress');
    panel.id = 'sb-progress';
    var head = el('div', 'sb-progress-head');
    head.appendChild(el('span', 'sb-progress-title', '更新の進み具合'));
    head.appendChild(el('span', 'sb-progress-state', '実行中'));
    panel.appendChild(head);

    var body = el('div', 'sb-progress-body');
    var ring = el('div', 'sb-progress-ring');
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 56 56');
    svg.setAttribute('aria-hidden', 'true');
    var track = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    track.setAttribute('cx', '28');
    track.setAttribute('cy', '28');
    track.setAttribute('r', '24');
    track.setAttribute('class', 'track');
    var fill = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    fill.setAttribute('cx', '28');
    fill.setAttribute('cy', '28');
    fill.setAttribute('r', '24');
    fill.setAttribute('class', 'fill');
    fill.setAttribute('stroke-dasharray', '150.8');
    fill.setAttribute('stroke-dashoffset', '150.8');
    svg.appendChild(track);
    svg.appendChild(fill);
    ring.appendChild(svg);
    ring.appendChild(el('b', 'sb-progress-pct', '0%'));

    var main = el('div', 'sb-progress-main');
    main.appendChild(el('div', 'sb-progress-segments'));
    main.appendChild(el('p', 'sb-progress-now', ''));
    main.appendChild(el('p', 'sb-progress-detail', ''));
    body.appendChild(ring);
    body.appendChild(main);
    panel.appendChild(body);
    panel.appendChild(el('p', 'sb-progress-lock'));
    document.body.appendChild(panel);
    return panel;
  }

  function ensureBackgroundStatus() {
    if (backgroundStatus) { return backgroundStatus; }
    backgroundStatus = el('div', 'sb-bg-status');
    backgroundStatus.id = 'sb-bg-status';
    backgroundStatus.setAttribute('role', 'status');
    backgroundStatus.setAttribute('aria-live', 'polite');
    var top = el('span', 'sb-bg-top');
    top.appendChild(el('span', 'sb-bg-label', ''));
    top.appendChild(el('b', 'sb-bg-pct', '0%'));
    var bar = el('span', 'sb-bg-bar');
    bar.appendChild(el('i'));
    backgroundStatus.appendChild(top);
    backgroundStatus.appendChild(bar);
    backgroundStatus.appendChild(el('span', 'sb-bg-detail'));
    document.body.appendChild(backgroundStatus);
    return backgroundStatus;
  }

  // 背景処理は同じ枠を使う。操作中の退避は CSS、処理間の優先順位はここだけで決める。
  var backgroundTasks = new Map();
  function showBackground(owner, value) {
    if (value) { backgroundTasks.set(owner, value); }
    else { backgroundTasks.delete(owner); }
    var next = Array.from(backgroundTasks.keys()).sort(function (a, b) {
      return backgroundTasks.get(b).priority - backgroundTasks.get(a).priority;
    })[0];
    if (!next) { if (backgroundStatus) { backgroundStatus.hidden = true; } return; }
    var panel = ensureBackgroundStatus(), task = backgroundTasks.get(next);
    panel.dataset.owner = next;
    panel.classList.toggle('sb-archive-progress', next === 'archive');
    function set(selector, text) {
      var node = panel.querySelector(selector);
      if (node.textContent !== text) { node.textContent = text; }
    }
    set('.sb-bg-label', task.label); set('.sb-bg-pct', task.count);
    set('.sb-bg-detail', task.detail || '');
    panel.querySelector('.sb-bg-bar').hidden = task.percent == null;
    panel.querySelector('.sb-bg-bar i').style.width = (task.percent || 0) + '%';
    panel.title = task.title || task.detail || task.label;
    panel.hidden = false;
  }

  var archiveDoneAt = 0;
  function renderArchiveStatus(data) {
    var running = data.running === true, cursor = data.cursor || {}, last = data.last || {};
    var total = Number(cursor.total_folders || last.folders || 0), index = Number(cursor.folder_index || 0);
    var pending = Number(data.pending || 0);
    var complete = !pending && !running && last.ok === true && last.done === true;
    if (!complete) { archiveDoneAt = 0; }
    else if (!archiveDoneAt) { archiveDoneAt = Date.now(); }
    function show(label, count, detail, percent) {
      showBackground('archive', {priority:1,label:label,count:count,detail:detail,percent:percent});
    }
    if (pending && (index >= total || (!running && last.ok === false))) {
      show('過去メールの一部を保留', '保留 ' + pending + '件', '未取得分は自動で再試行します。');
    } else if (data.state === 'error' || (!running && last.ok === false && last.error !== 'busy')) {
      show('過去メールを取得できません', '再試行待ち', 'Outlook の起動を確認してください。');
    } else if (complete && Date.now() - archiveDoneAt < 12000) {
      if (data.messages) { show('過去メールの取り込み完了', total + ' / ' + total + ' フォルダ', '保留はありません。', 100); }
      else { show('過去メールの取り込み', '0件', '対象のメールはありません。'); }
    } else if (!complete && (running || last.partial || index || cursor.item_offset || pending)) {
      var detail = total && index < total ? (index + 1) + '番目のフォルダ · ' + (cursor.item_offset || 0) + '件確認済み' : '';
      if (pending) { detail += ' · 保留 ' + pending + '件'; }
      show(running ? '過去メールを取り込み中' : '次の取り込みまで待機中',
        total ? index + ' / ' + total + ' フォルダ' : '準備中', detail,
        total && index < total ? Math.min(99, Math.round(index * 100 / total)) : null);
    } else { showBackground('archive', null); }
  }
  if (window.SB_PREVIEW) { window.SB.renderArchiveStatus = renderArchiveStatus; }

  function maybeOpenFolderSetup() {
    if (typeof window.SB_OPEN_SETTINGS !== 'function') { return; }
    get('/api/settings').then(function (r) {
      var connection = r && r.value && r.value.connection;
      if (connection && connection.folder_setup_done === false) {
        window.SB_OPEN_SETTINGS('connection', 'first_run');
      }
    }).catch(function () {
      // 設定を読めないときは、画面を止めない。
    });
  }

  function pollArchive() {
    fetch('/api/archive/status').then(function (r) { return r.json(); }).then(function (data) {
      if (data && (data.running || data.last || data.state || data.cursor)) {
        renderArchiveStatus(data);
      }
    }).catch(function () {
      // 保管の状態が読めなくても、画面の更新は止めない。
    }).then(function () {
      setTimeout(pollArchive, 5000);
    });
  }

  function renderProgress(data) {
    var panel = progressPanel();
    var steps = (data && data.steps) || [];
    var total = steps.length || 1;
    var done = 0;
    steps.forEach(function (step) {
      if (step.status === 'done' || step.status === 'warn' || step.status === 'skip') { done += 1; }
    });
    var status = (data && data.status) || 'running';
    var hasWarn = steps.some(function (step) { return step.status === 'warn'; });
    var shown = status === 'done' && hasWarn ? 'warn' : status;
    var percent = status === 'done' ? 100 : Math.round((done / total) * 100);
    if (status === 'running' && percent < 4) { percent = 4; }

    panel.querySelector('.sb-progress-title').textContent =
      data && data.manual === false ? '自動整理の進み具合' : '更新の進み具合';
    var state = panel.querySelector('.sb-progress-state');
    state.textContent = shown === 'done' ? '完了' : (shown === 'error' ? '失敗' : (shown === 'warn' ? '注意' : '実行中'));
    state.className = 'sb-progress-state is-' + shown;

    var fill = panel.querySelector('.sb-progress-ring .fill');
    if (fill) { fill.setAttribute('stroke-dashoffset', String(150.8 * (1 - percent / 100))); }
    panel.querySelector('.sb-progress-pct').textContent = percent + '%';

    var list = panel.querySelector('.sb-progress-segments');
    while (list.firstChild) { list.removeChild(list.firstChild); }
    var marks = { done: '✓', running: '▶', warn: '!', error: '×', skip: '–', pending: '·' };
    var count = steps.length || 7;
    for (var i = 0; i < count; i += 1) {
      var step = steps[i] || { status: 'pending', label: '' };
      var seg = el('span', 'is-' + (step.status || 'pending'));
      seg.title = (step.label || '') + (step.detail ? ': ' + step.detail : '') +
        (marks[step.status] ? ' ' + marks[step.status] : '');
      list.appendChild(seg);
    }

    var running = null;
    steps.forEach(function (step) {
      if (!running && step.status === 'running') { running = step; }
    });
    var now = panel.querySelector('.sb-progress-now');
    if (shown === 'error') {
      now.textContent = '更新できませんでした';
    } else if (shown === 'warn') {
      now.textContent = '確認が必要な項目があります';
    } else if (shown === 'done') {
      now.textContent = '表示を新しくしました';
    } else if (running) {
      now.textContent = (running.label || '更新') + 'を進めています';
    } else {
      now.textContent = '準備しています';
    }

    var detail = panel.querySelector('.sb-progress-detail');
    var parts = [];
    if (running && running.detail) { parts.push(running.detail); }
    else if (data && data.detail) { parts.push(data.detail); }
    if (status === 'running' && data && data.started_at) {
      var started = Date.parse(data.started_at);
      if (!isNaN(started)) { parts.push(Math.max(0, Math.round((Date.now() - started) / 1000)) + '秒経過'); }
    }
    detail.textContent = parts.join(' ・ ');

    var lockLine = panel.querySelector('.sb-progress-lock');
    var locks = data && data.locks;
    var lockWarn = locks && (
      Number(locks.state_max_wait_ms || 0) >= 2000 ||
      Number(locks.build_max_wait_ms || 0) >= 5000
    );
    if (lockLine) {
      lockLine.hidden = !lockWarn;
      if (lockWarn) {
        lockLine.textContent = 'ロック待ち: 状態 ' + Number(locks.state_max_wait_ms || 0) +
          'ms / ビルド ' + Number(locks.build_max_wait_ms || 0) + 'ms';
      }
    }
    panel.classList.add('is-active');
  }

  function hideProgress() {
    var panel = document.getElementById('sb-progress');
    if (panel) { panel.classList.remove('is-active'); }
  }

  function finishRefreshButton(button) {
    if (!button) { return; }
    button.disabled = false;
    button.classList.remove('is-busy');
    button.setAttribute('aria-busy', 'false');
    button.title = 'メールと要約を更新する';
  }

  function pollRefresh(button, jobId) {
    fetch('/api/refresh/status').then(function (r) { return r.json(); }).then(function (data) {
      var mine = jobId === undefined || jobId === null ||
        Number(data.job_id) === Number(jobId);
      if (data.status === 'running' && mine) {
        renderProgress(data);
        setTimeout(function () { pollRefresh(button, jobId); }, 1500);
        return;
      }
      // この画面が始めた更新は、完了か別ジョブへの交代で終わり。
      // パネルを残すと、終わったあともロックしたままに見える。
      finishRefreshButton(button);
      hideProgress();
      if (mine && data.status === 'error') {
        notice('更新できませんでした。もう一度お試しください。');
      }
      setTimeout(function () { pollView(); }, 650);
    }).catch(function (e) {
      finishRefreshButton(button);
      hideProgress();
      notice('更新の状態を取得できません: ' + e.message);
    });
  }

  function startRefresh(button) {
    if (button) {
      button.disabled = true;
      button.classList.add('is-busy');
      button.setAttribute('aria-busy', 'true');
      button.title = '更新中…';
    }
    var panel = progressPanel();
    panel.classList.add('is-active');
    renderProgress({ status: 'running', steps: [], detail: '開始', manual: true });
    post('/api/refresh/start').then(function (r) {
      if (!r.ok) { throw new Error((r.value && r.value.error) || 'refresh'); }
      var jobId = r.value && r.value.job_id;
      pollRefresh(button, jobId);
    }).catch(function (e) {
      finishRefreshButton(button);
      panel.classList.remove('is-active');
      notice('更新を開始できません: ' + e.message);
    });
  }

  function modal(title) {
    var back = el('div', 'sb-modal-back');
    var box = el('section', 'sb-modal');
    var head = el('div', 'sb-modal-head');
    head.appendChild(el('h2', null, title));
    var close = el('button', 'sb-live-btn', '閉じる');
    close.type = 'button';
    close.addEventListener('click', function () { back.remove(); });
    head.appendChild(close);
    box.appendChild(head);
    back.appendChild(box);
    document.body.appendChild(back);
    return { back: back, box: box, head: head, close: close };
  }

  function copyPath(path) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(path).then(function () { notice('パスをコピーしました'); });
    } else {
      notice(path);
    }
  }

  function showLogs() {
    var m = modal('持ち帰りログ');
    m.box.appendChild(el('p', 'sb-empty', 'ログをまとめています…'));
    post('/api/logs/bundle').then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'logs'); }
      var v = r.value;
      m.box.appendChild(el('p', 'sb-modal-summary',
        'この zip を共有してください。メール本文・件名・宛先は入りません。'));
      var path = el('code', 'sb-logpath', v.path || '');
      m.box.appendChild(path);
      var actions = el('div', 'sb-modal-actions');
      var copy = el('button', 'sb-live-btn', 'パスをコピー');
      copy.type = 'button';
      copy.addEventListener('click', function () { copyPath(v.path || ''); });
      actions.appendChild(copy);
      m.box.appendChild(actions);
      var list = el('div', 'sb-doctor-list');
      (v.files || []).forEach(function (name) {
        var row = el('div', 'sb-doctor-row is-go');
        row.appendChild(el('span', 'sb-doctor-mark', 'IN'));
        var body = el('div', 'sb-doctor-body');
        body.appendChild(el('b', null, name));
        row.appendChild(body);
        list.appendChild(row);
      });
      m.box.appendChild(list);
      m.box.appendChild(el('p', 'sb-modal-foot',
        (v.size ? v.size + ' bytes / ' : '') + (v.sha256 || '')));
    }).catch(function (e) {
      m.box.appendChild(el('p', 'sb-notice', 'ログを作れません: ' + e.message));
    });
  }

  function firstRunBanner() {
    fetch('/api/first-run').then(function (r) { return r.json(); }).then(function (data) {
      var bundle = data && data.bundle;
      var path = bundle && bundle.path;
      if (!path) { return; }
      try {
        if (window.localStorage && localStorage.getItem('sb-firstrun-dismissed') === path) { return; }
      } catch (e) { /* localStorage が使えなくても表示する */ }
      var bar = el('div', 'sb-firstrun');
      var text = el('div', 'sb-firstrun-text');
      text.appendChild(el('b', null, '初回ログを作成しました。'));
      text.appendChild(el('span', null, ' 持ち帰るファイル: '));
      text.appendChild(el('code', null, path));
      bar.appendChild(text);
      var open = el('button', 'sb-live-btn', 'ログを見る');
      open.type = 'button';
      open.addEventListener('click', showLogs);
      bar.appendChild(open);
      var close = el('button', 'sb-live-btn', '閉じる');
      close.type = 'button';
      close.addEventListener('click', function () {
        bar.remove();
        try { localStorage.setItem('sb-firstrun-dismissed', path); } catch (e) { /* ignore */ }
      });
      bar.appendChild(close);
      document.body.appendChild(bar);
    }).catch(function () {});
  }

  function showDoctor() {
    var back = el('div', 'sb-modal-back');
    var modal = el('section', 'sb-modal');
    var head = el('div', 'sb-modal-head');
    head.appendChild(el('h2', null, '環境確認'));
    var close = el('button', 'sb-live-btn', '閉じる');
    close.type = 'button';
    close.addEventListener('click', function () { back.remove(); });
    head.appendChild(close);
    modal.appendChild(head);
    modal.appendChild(el('p', 'sb-empty', '確認中…'));
    back.appendChild(modal);
    document.body.appendChild(back);

    fetch('/api/doctor').then(function (r) { return r.json(); }).then(function (data) {
      while (modal.firstChild) { modal.removeChild(modal.firstChild); }
      modal.appendChild(head);
      var sum = data.summary || {};
      var line = el('p', 'sb-modal-summary',
        'GO ' + (sum.go || 0) + ' / WARN ' + (sum.warn || 0) +
        ' / NO-GO ' + (sum.nogo || 0) + ' / SKIP ' + (sum.skip || 0));
      modal.appendChild(line);
      if (data.quick) {
        modal.appendChild(el('p', 'sb-modal-foot',
          '簡易確認。COM、MCP、AI、共有フォルダ、PowerShell、管理者権限は確認していない。'));
      }
      var list = el('div', 'sb-doctor-list');
      (data.checks || []).forEach(function (c) {
        var status = c.status || 'skip';
        var row = el('div', 'sb-doctor-row is-' + status);
        var mark = el('span', 'sb-doctor-mark sb-src is-' + (status === 'skip' ? 'na' : status));
        mark.appendChild(el('b', null, String(status).toUpperCase()));
        row.appendChild(mark);
        var body = el('div', 'sb-doctor-body');
        body.appendChild(el('b', null, c.label || c.id || ''));
        body.appendChild(el('span', null, c.detail || ''));
        row.appendChild(body);
        list.appendChild(row);
      });
      modal.appendChild(list);
      modal.appendChild(el('p', 'sb-modal-foot', data.generated_at || ''));
    }).catch(function (e) {
      while (modal.firstChild) { modal.removeChild(modal.firstChild); }
      modal.appendChild(head);
      modal.appendChild(el('p', 'sb-notice', '環境確認を取得できません: ' + e.message));
    });
  }

  function showAITune() {
    var m = modal('AI の検査・調整');
    m.box.appendChild(el('p', 'sb-modal-summary',
      'モデルのコンテキスト長、トークンの数え方、thinking、JSON モード、速度を調べ、設定値を計算します。'));
    m.box.appendChild(el('p', 'sb-tune-help',
      '検査で送るのは固定の短い文だけです。メールの件名・本文・宛先は送りません。適用すると site/config.json の ai.* だけを書き換え、元のファイルをバックアップします。'));
    m.box.appendChild(el('p', 'sb-tune-help',
      '起動後にも裏で自動的に検査します。設定は自動では書き換えません。適用するときだけ下のボタンを押します。'));
    var body = el('div');
    m.box.appendChild(body);
    var actions = el('div', 'sb-modal-actions');
    var run = el('button', 'sb-live-btn', '検査');
    run.type = 'button';
    var apply = el('button', 'sb-live-btn', '設定に適用');
    apply.type = 'button';
    apply.disabled = true;
    actions.appendChild(run);
    actions.appendChild(apply);
    m.box.appendChild(actions);
    var foot = el('p', 'sb-modal-foot', '');
    m.box.appendChild(foot);

    var state = null;
    var labels = {
      context_window: 'コンテキスト長',
      context_margin_tokens: '余白',
      max_tokens_classify: '分類の出力上限',
      max_tokens_daily: '日次の出力上限',
      max_tokens_weekly: '週次の出力上限',
      max_tokens_split: '分割の出力上限',
      classify_batch_size: '分類のバッチ',
      max_threads_per_run: '1回の対象スレッド',
      max_excerpt_chars: '抜粋の長さ',
      timeout_seconds: 'タイムアウト',
      json_mode: 'JSON モード',
      chat_template_kwargs: 'thinking の指定'
    };

    function formatValue(value) {
      if (value === null || value === undefined || value === '') { return '—'; }
      if (typeof value === 'object') { return JSON.stringify(value); }
      return String(value);
    }

    function mark(status) {
      var marks = { pending: '—', running: 'RUN', go: 'GO', warn: 'WARN', nogo: 'NO-GO', skip: 'SKIP' };
      return marks[status] || String(status || '').toUpperCase();
    }

    function renderSteps(steps) {
      var list = el('div', 'sb-doctor-list');
      (steps || []).forEach(function (step) {
        var row = el('div', 'sb-doctor-row is-' + (step.status || 'pending'));
        row.appendChild(el('span', 'sb-doctor-mark', mark(step.status)));
        var cell = el('div', 'sb-doctor-body');
        cell.appendChild(el('b', null, step.label || step.id || ''));
        if (step.detail) { cell.appendChild(el('span', null, step.detail)); }
        if (step.why) { cell.appendChild(el('span', 'sb-tune-why', step.why)); }
        row.appendChild(cell);
        list.appendChild(row);
      });
      body.appendChild(list);
    }

    function renderLearned(learned) {
      if (!learned) { return; }
      var ok = Number(learned.items_ok || 0);
      var text;
      if (ok > 0 && learned.updated_at) {
        text = '分類の実測（' + learned.updated_at + '）: 1回 ' + ok + ' 件まで成功'
          + ' / 1件あたり 入力 ' + Number(learned.in_per_item || 0)
          + '・出力 ' + Number(learned.out_per_item || 0) + ' tokens';
        if (learned.items_ceiling) {
          text += ' / ' + learned.items_ceiling + ' 件で切れた';
        }
      } else {
        text = '分類の実測はまだありません。次の更新で自動的に記録します。';
      }
      body.appendChild(el('p', 'sb-tune-help', text));
    }

    function renderResult(result) {
      var grid = el('div', 'sb-tune-grid');
      var items = [
        ['モデル', result.model || '—'],
        ['コンテキスト', result.context_window ? Number(result.context_window).toLocaleString() + ' tokens' : '—'],
        ['出所', result.context_source || '—'],
        ['トークン計測', result.exact_tokenizer ? 'サーバの /tokenize' : '文字種から概算'],
        ['thinking', result.thinking ? (result.thinking_control === 'chat_template_kwargs' ? 'あり（切る設定を追加）' : 'あり（出力予算を増やす）') : 'なし'],
        ['JSON モード', result.json_mode ? '対応' : 'プロンプトで指定'],
        ['速度', result.tok_per_s ? result.tok_per_s + ' tokens/秒' : '未測定'],
        ['所要', (result.probe_ms || 0) + ' ms']
      ];
      items.forEach(function (item) {
        var box = el('div', 'sb-tune-item');
        box.appendChild(el('span', 'sb-tune-key', item[0]));
        box.appendChild(el('b', null, item[1]));
        grid.appendChild(box);
      });
      body.appendChild(grid);
      if (result.formula) { body.appendChild(el('code', 'sb-tune-formula', result.formula)); }

      body.appendChild(el('h3', 'sb-tune-title', '変更候補'));
      var changes = result.changes || [];
      if (!changes.length) {
        body.appendChild(el('p', 'sb-empty', 'この設定で最適です。変更はありません。'));
        return;
      }
      var list = el('div', 'sb-tune-changes');
      changes.forEach(function (change) {
        var row = el('div', 'sb-tune-change');
        var head = el('div', 'sb-tune-change-head');
        head.appendChild(el('code', null, labels[change.key] || change.key));
        head.appendChild(el('span', null, formatValue(change.current) + ' → ' + formatValue(change.suggested)));
        row.appendChild(head);
        if (change.why) { row.appendChild(el('span', 'sb-tune-why', change.why)); }
        list.appendChild(row);
      });
      body.appendChild(list);
    }

    function render(data) {
      state = data;
      while (body.firstChild) { body.removeChild(body.firstChild); }
      var job = (data && data.status) || 'idle';
      var result = data && data.result;
      var profile = (data && data.profile) || {};
      if (job === 'running') {
        body.appendChild(el('p', 'sb-modal-summary', (data && data.auto)
          ? '起動後に自動で検査しています。結果はこの画面に反映されます。'
          : '検査中です。1秒ごとに結果を更新します。'));
      } else if (job === 'error') {
        body.appendChild(el('p', 'sb-notice', '検査できませんでした。もう一度お試しください。'));
      } else if (result) {
        var summary = result.status === 'warn' ? '検査が終わりました（注意あり）。' : '検査が終わりました。';
        if (data && data.auto) {
          summary = (result.status === 'warn' ? '起動後の自動検査が終わりました（注意あり）。' : '起動後の自動検査が終わりました。')
            + '内容を確認し、必要なら設定に適用してください。';
        }
        body.appendChild(el('p', 'sb-modal-summary', summary));
      } else {
        body.appendChild(el('p', 'sb-modal-summary', 'まだ検査していません。起動後に自動で検査します。'));
      }
      renderSteps((data && data.steps) || []);
      renderLearned(data && data.learned);
      if (result) {
        renderResult(result);
      } else if (profile && profile.profile) {
        var last = profile.profile;
        body.appendChild(el('p', 'sb-tune-help',
          '前回の検査: ' + (last.probed_at || '—') + ' / ' +
          (last.context_window ? Number(last.context_window).toLocaleString() + ' tokens' : 'コンテキスト未確認')));
        if (profile.needs_tune) {
          var reason = profile.status === 'stale'
            ? '前回の検査結果は古いため使っていません。起動後に自動で再検査します。'
            : 'モデルまたは接続先が変わっています。起動後に自動で再検査します。';
          body.appendChild(el('p', 'sb-notice', reason));
        }
      }
      run.disabled = job === 'running';
      run.textContent = job === 'running' ? '検査中…' : (result ? '再検査' : '検査');
      apply.disabled = !(result && result.changes && result.changes.length);
      apply.textContent = result && result.changes && result.changes.length ? '設定に適用' : '変更なし';
      foot.textContent = result && result.probed_at
        ? '検査日時 ' + result.probed_at + ' / 設定は再起動なしで次回の更新から使われます。'
        : '';
    }

    function poll() {
      fetch('/api/ai/calibration').then(function (r) { return r.json(); }).then(function (data) {
        render(data);
        if (data.status === 'running') { setTimeout(poll, 1000); }
      }).catch(function (e) {
        body.appendChild(el('p', 'sb-notice', '状態を取得できません: ' + e.message));
      });
    }

    run.addEventListener('click', function () {
      run.disabled = true;
      run.textContent = '検査中…';
      post('/api/ai/calibration/start').then(function (r) {
        if (!r.ok) { throw new Error((r.value && r.value.error) || 'start'); }
        poll();
      }).catch(function (e) {
        run.disabled = false;
        run.textContent = '検査';
        notice('検査を開始できません: ' + e.message);
      });
    });

    apply.addEventListener('click', function () {
      if (!state || !state.result) { return; }
      apply.disabled = true;
      apply.textContent = '保存中…';
      post('/api/ai/calibration/apply', { suggestions: state.result.suggestions }).then(function (r) {
        if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'apply'); }
        notice('設定を保存しました。次回の更新から反映されます。');
        apply.textContent = '適用しました';
        run.disabled = false;
      }).catch(function (e) {
        apply.disabled = false;
        apply.textContent = '設定に適用';
        notice('適用できません: ' + e.message);
      });
    });

    fetch('/api/ai/calibration').then(function (r) { return r.json(); }).then(render).catch(function (e) {
      body.appendChild(el('p', 'sb-notice', '状態を取得できません: ' + e.message));
    });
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

  function useView(data, completed) {
    if (!data || !window.SB || typeof window.SB.render !== 'function') { return false; }
    if (data.scope && data.scope.days && Number(data.scope.days) !== displayDays) {
      pollView();
      return true;
    }
    if (requestedDays === null) { viewSequence += 1; }
    lastViewStamp = viewStamp(data);
    window.SB.render(data, completed);
    return true;
  }

  window.SB_REFRESH_SPLIT = function () {
    startRefresh(null);
  };

  window.SB_TRIAGE = function (caseId, status) {
    post('/api/triage/case', { case_id: caseId, status: status, days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'triage'); }
      if (!useView(r.value.view)) { notice('画面を更新できませんでした。もう一度お試しください。'); return; }
      syncSoon();
      notice(status === 'active' ? '案件を戻しました。最新の表示を確認しています' : '案件を非表示にしました。最新の表示を確認しています');
    }).catch(function (e) {
      notice('案件を更新できません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_THREAD_TRIAGE = function (threadId, status, options) {
    var opts = options || {};
    post('/api/triage/thread', { thread_id: threadId, status: status, days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'thread_triage'); }
      var prepared = typeof opts.prepare === 'function' ? opts.prepare(r.value) : null;
      return Promise.resolve(prepared).then(function () {
        if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
        syncSoon();
        notice(status === 'active' ? 'メールを戻しました。最新の表示を確認しています' : 'メールを非表示にしました。最新の表示を確認しています');
      });
    }).catch(function (e) {
      if (typeof opts.fail === 'function') { opts.fail(e); return; }
      notice('メールを更新できません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_BULK_TRIAGE = function (threadIds, options) {
    var opts = options || {};
    actionStart();
    post('/api/triage/threads', {
      thread_ids: Array.isArray(threadIds) ? threadIds : [],
      status: 'done',
      days: displayDays
    }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'triage_bulk'); }
      var prepared = typeof opts.prepare === 'function' ? opts.prepare(r.value) : null;
      return Promise.resolve(prepared).then(function () {
        if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
        syncSoon();
      });
    }).catch(function (e) {
      if (typeof opts.fail === 'function') { opts.fail(e); return; }
      notice('完了にできませんでした: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_BULK_UNDO = function (token, options) {
    var opts = options || {};
    actionStart();
    post('/api/triage/threads/undo', { token: token, days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'triage_bulk_undo'); }
      var prepared = typeof opts.prepare === 'function' ? opts.prepare(r.value) : null;
      return Promise.resolve(prepared).then(function () {
        if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
        syncSoon();
      });
    }).catch(function (e) {
      if (typeof opts.fail === 'function') { opts.fail(e); return; }
      notice('完了を取り消せませんでした: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_THREAD_SPLIT = function (threadId, messageIds) {
    actionStart();
    post('/api/thread/split', {
      thread_id: threadId,
      message_ids: messageIds,
      days: displayDays
    }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'thread_split'); }
      window.SB_MANUAL_UNDO_AVAILABLE = true;
      if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
      syncSoon();
      notice(r.value.notice || 'スレッドを分けました。取り消せます。');
    }).catch(function (e) {
      notice('スレッドを分けられません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_THREAD_MERGE = function (sourceId, targetId) {
    actionStart();
    post('/api/thread/merge', {
      source_id: sourceId,
      target_id: targetId,
      days: displayDays
    }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'thread_merge'); }
      window.SB_MANUAL_UNDO_AVAILABLE = true;
      if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
      syncSoon();
      notice(r.value.notice || 'スレッドを統合しました。取り消せます。');
    }).catch(function (e) {
      notice('スレッドを統合できません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_THREAD_MANUAL_UNDO = function () {
    actionStart();
    post('/api/thread/undo', { days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'thread_undo'); }
      window.SB_MANUAL_UNDO_AVAILABLE = false;
      if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
      syncSoon();
      notice(r.value.notice || '分割・統合を取り消しました。');
    }).catch(function (e) {
      notice('分割・統合を取り消せません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_ADDRESS_ALIAS = function (alias, canonical) {
    actionStart();
    post('/api/address-alias', {
      alias: alias,
      canonical: canonical,
      days: displayDays
    }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'address_alias'); }
      if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
      syncSoon();
      notice(r.value.notice || '別アドレスを登録しました。');
    }).catch(function (e) {
      notice('別アドレスを登録できません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_TRIAGE_ALL = function () {
    post('/api/triage/restore-all', { days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'triage'); }
      if (!useView(r.value.view)) { notice('画面を更新できませんでした。もう一度お試しください。'); return; }
      syncSoon();
      notice('非表示をすべて戻しました。最新の表示を確認しています');
    }).catch(function (e) {
      notice('非表示を戻せません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_SENDER_RULE = function (threadId, kind, options) {
    var opts = options || {};
    post('/api/sender-rule', { thread_id: threadId, kind: kind, days: displayDays }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'sender_rule'); }
      var prepared = typeof opts.prepare === 'function' ? opts.prepare(r.value) : null;
      return Promise.resolve(prepared).then(function () {
        if (!useView(r.value.view)) { throw new Error('view_unavailable'); }
        syncSoon();
        notice(kind === 'partner' ? 'この送信者をパートナーとして扱います。最新の表示を確認しています' : kind === 'spam' ? 'スパムとして非表示にしました。すべてのパネルから外しています' : '送信者の指定を解除しました。最新の表示を確認しています');
      });
    }).catch(function (e) {
      if (typeof opts.fail === 'function') { opts.fail(e); return; }
      notice('送信者の指定を変更できません: ' + e.message);
    }).then(actionEnd);
  };

  window.SB_RECHECK_TICKETS = function () {
    return post('/api/work/recheck', {}).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error('work'); }
      notice('チケットを再確認しています。取得後に一覧を更新します。');
      window.setTimeout(pollView, 1500);
    });
  };

  window.SB_REPLY_COMMENT = function (action, fields) {
    return post('/api/work/comment/' + action, fields).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error('comment'); }
      return r.value.result;
    });
  };

  window.SB_INSPECT_WORK = function (kind, fields) {
    return post(kind === 'compare' ? '/api/work/compare' : '/api/work/proposal', fields).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error('work'); }
      return r.value.result;
    });
  };

  window.SB_CHANGE_WORK = function (action, threadId, key, previousKey, fields) {
    var payload = Object.assign({}, fields, {action:action, thread_id:threadId, key:key, previous_key:previousKey, days:displayDays});
    return post('/api/work', payload).then(function (r) {
      if (!r.ok || !r.value.ok || !useView(r.value.view)) { throw new Error('work'); }
      return r.value.url;
    });
  };

  window.SB_CHECK_FLAG = function () {
    return post('/api/settings/flag-probe', {}).then(function (r) {
      if (!r.ok || !r.value) { throw new Error('probe'); }
      return r.value;
    });
  };

  window.SB_READ_TODOS = function () {
    return post('/api/work/todos', {}).then(function (response) {
      if (!response.ok || !response.value || response.value.status !== 'ok') { throw new Error('todo_view'); }
      return response.value;
    });
  };

  window.SB_COMPLETE_FLAGS = function (items, received) {
    return post('/api/work/flag', {action:'complete_batch', items:items, days:displayDays}).then(function (r) {
      if (!r.ok || !r.value.ok || !Array.isArray(r.value.statuses) || r.value.statuses.length !== items.length) {
        throw new Error('flag');
      }
      received();
      var results = items.map(function (item, i) { return {key:item.key, status:r.value.statuses[i]}; });
      if (!useView(r.value.view, results)) { throw new Error('flag_view'); }
      return results;
    });
  };

  window.SB_CHANGE_FLAG = function (job, action, due) {
    return post('/api/work/flag', {action:action, key:job.key, version:job.flag_sync.version,
      due:due, days:displayDays}, { timeoutMs: 25000 }).then(function (r) {
      if (!r.ok || !r.value.ok || !useView(r.value.view)) { throw new Error('flag'); }
      return r.value.view;
    });
  };

  window.SB_CHECK_TICKETS = function (options) {
    return post('/api/settings/tickets', options).then(function (r) {
      if (!r.ok || !r.value || !r.value.ok) { throw new Error((r.value || {}).error || 'ticket_response'); }
      return r.value.projects;
    });
  };

  window.SB_LOAD_SETTINGS = function () {
    return get('/api/settings').then(function (r) {
      if (!r.ok) { throw new Error((r.value && r.value.error) || 'settings'); }
      return r.value;
    });
  };

  // 更新の状態は読むだけ。実行は update.cmd に任せる。
  window.SB_UPDATE_STATUS = function (force) {
    return get('/api/update/status' + (force ? '?force=1' : '')).then(function (r) {
      if (!r.ok) { throw new Error((r.value && r.value.error) || 'update_status'); }
      return r.value;
    });
  };

  window.SB_UPDATE_APPLY = function () {
    return post('/api/update/apply', { confirm: true }).then(function (r) {
      if (!r.ok || !r.value.ok) {
        throw new Error((r.value && r.value.error) || 'update_apply');
      }
      return r.value;
    });
  };

  window.SB_SHOW_DOCTOR = showDoctor;
  window.SB_SHOW_LOGS = showLogs;
  window.SB_SHOW_TUNE = showAITune;

  window.SB_DETECT_OUTLOOK = function () {
    return post('/api/settings/account', {}).then(function (r) {
      if (!r.ok || !r.value.ok) {
        throw new Error((r.value && r.value.error) || 'outlook_account');
      }
      return r.value;
    });
  };

  window.SB_FETCH_TRACKER_LOGIN = function (tool) {
    return post('/api/settings/tracker-account', { tool: tool || 'redmine' }).then(function (r) {
      if (!r.ok || !r.value.ok) {
        throw new Error((r.value && r.value.error) || 'tracker_account');
      }
      return r.value;
    });
  };

  window.SB_RESET_DISPLAY = function () {
    return post('/api/settings/reset-display', { confirm: true }).then(function (r) {
      if (!r.ok || !r.value.ok) {
        throw new Error((r.value && r.value.error) || 'reset_display');
      }
      return r.value;
    });
  };

  window.SB_SETTINGS = function (payload) {
    actionStart('設定を保存しています');
    var chain = post('/api/settings', Object.assign({}, payload || {}, { days: displayDays })).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'settings'); }
      if (!useView(r.value.view)) { notice('画面を更新できませんでした。もう一度お試しください。'); return true; }
      syncSoon();
      if (r.value.applied_immediately === false) {
        notice('設定を保存しました。分類は次回の更新で反映されます。', 6000);
      } else if (r.value.summary_refresh === 'started' && r.value.refresh_started === false) {
        notice('設定を保存しました。分類は反映しました。AI 要約は後で更新します。', 6000);
      } else if (r.value.summary_refresh === 'started') {
        notice('設定を保存しました。AI 要約を更新しています。', 6000);
      } else if (r.value.summary_refresh === 'unavailable') {
        notice('設定を保存しました。AI を使わない要約を表示しています。', 6000);
      } else if (r.value.restart_required) {
        notice('設定を保存しました。ポートの変更は再起動後に反映されます。', 6000);
      } else {
        notice('設定を保存しました', 6000);
      }
      return true;
    });
    return chain.then(function (value) {
      actionEnd();
      return value;
    }, function (error) {
      actionEnd();
      throw error;
    });
  };

  window.SB_EFFORT = function (threadId, value) {
    value = value || {};
    actionStart('工数を保存しています');
    post('/api/effort', {
      thread_id: threadId,
      model_id: value.model_id || '',
      minutes: value.minutes,
      reset: value.reset === true,
      days: displayDays
    }).then(function (r) {
      if (!r.ok || !r.value.ok) { throw new Error((r.value && r.value.error) || 'effort'); }
      if (!useView(r.value.view)) { notice('画面を更新できませんでした。もう一度お試しください。'); return; }
      syncSoon();
      notice(value.reset === true ? '工数を既定に戻しました' : '工数を保存しました');
    }).catch(function (e) {
      notice('工数を保存できません: ' + e.message);
    }).then(actionEnd);
  };

  var OPEN_MAIL_MESSAGES = {
    unsupported_platform: 'この環境では Outlook を開けません。Windows のデスクトップで開いてください。',
    dummy_data: 'デモデータのメールは Outlook で開けません。実データの画面で開いてください。',
    bad_request: 'メールの指定が足りないため開けません。画面を更新して、もう一度開いてください。',
    worker_start: 'Outlook を開く処理を開始できませんでした。少し待って、もう一度開いてください。',
    worker_timeout: 'Outlook の応答が時間内に返りませんでした。Outlook の状態を確認して、もう一度開いてください。',
    worker_output: 'Outlook の応答を読めませんでした。もう一度開いてください。',
    outlook_not_running: 'Outlook を認識できませんでした。Outlook が起動しているか確認して、もう一度開いてください。',
    item_not_found: 'このメールが見つかりません。削除または移動された可能性があります。一覧を更新して、もう一度開いてください。',
    store_mismatch: 'このメールの保存場所が変わりました。一覧を更新して、もう一度開いてください。',
    display_denied: 'Outlook がこのメールの表示を許可しませんでした。Outlook のセキュリティ設定を確認して、もう一度開いてください。',
    com_error: 'Outlook とのやり取りでエラーが起きました。Outlook の状態を確認して、もう一度開いてください。',
    unknown: 'Outlook で開けませんでした。原因は分かりません。Outlook の状態を確認して、もう一度開いてください。'
  };

  function openMailMessage(code, serverMessage) {
    if (typeof serverMessage === 'string' && serverMessage) { return serverMessage; }
    return OPEN_MAIL_MESSAGES[code] || OPEN_MAIL_MESSAGES.unknown;
  }

  window.SB_OPEN_MAIL = function (action) {
    post('/api/open-mail', action).then(function (r) {
      if (!r.ok || !r.value || !r.value.ok) {
        var value = r.value || {};
        var error = new Error(value.error || 'unknown');
        if (typeof value.message === 'string' && value.message) {
          error.serverMessage = value.message;
        }
        throw error;
      }
    }).catch(function (e) {
      notice(openMailMessage(e && e.message, e && e.serverMessage));
    });
  };

  var OPEN_EVENT_MESSAGES = {
    unsupported_platform: 'この環境では Outlook を開けません。Windows のデスクトップで開いてください。',
    dummy_data: 'デモデータの予定は Outlook で開けません。実データの画面で開いてください。',
    bad_request: '予定の指定が足りないため開けません。画面を更新して、もう一度開いてください。',
    worker_start: 'Outlook を開く処理を開始できませんでした。少し待って、もう一度予定を開いてください。',
    worker_timeout: 'Outlook の応答が時間内に返りませんでした。Outlook の状態を確認して、もう一度予定を開いてください。',
    worker_output: 'Outlook の応答を読めませんでした。もう一度予定を開いてください。',
    outlook_not_running: 'Outlook を認識できませんでした。Outlook が起動しているか確認して、もう一度予定を開いてください。',
    item_not_found: 'この予定が見つかりません。削除または移動された可能性があります。カレンダーを更新して、もう一度開いてください。',
    store_mismatch: 'この予定の保存場所が変わりました。カレンダーを更新して、もう一度開いてください。',
    display_denied: 'Outlook がこの予定の表示を許可しませんでした。Outlook のセキュリティ設定を確認して、もう一度予定を開いてください。',
    com_error: 'Outlook とのやり取りでエラーが起きました。Outlook の状態を確認して、もう一度予定を開いてください。',
    unknown: 'Outlook で予定を開けませんでした。原因は分かりません。Outlook の状態を確認して、もう一度予定を開いてください。'
  };

  function openEventMessage(code, serverMessage) {
    if (typeof serverMessage === 'string' && serverMessage) { return serverMessage; }
    return OPEN_EVENT_MESSAGES[code] || OPEN_EVENT_MESSAGES.unknown;
  }

  window.SB_OPEN_EVENT = function (action) {
    post('/api/open-event', action).then(function (r) {
      if (!r.ok || !r.value || !r.value.ok) {
        var value = r.value || {};
        var error = new Error(value.error || 'unknown');
        if (typeof value.message === 'string' && value.message) {
          error.serverMessage = value.message;
        }
        throw error;
      }
    }).catch(function (e) {
      notice(openEventMessage(e && e.message, e && e.serverMessage));
    });
  };

  function resumeProgress() {
    fetch('/api/refresh/status').then(function (r) { return r.json(); }).then(function (data) {
      // 大きなパネルは、利用者が始めた更新のときだけ出す。
      if (!data || data.status !== 'running' || !data.manual) { return; }
      renderProgress(data);
      pollRefresh(null, data.job_id);
    }).catch(function () {});
  }

  var backgroundStatus = null;
  var lastAutoRunning = false;
  var autoPanelJob = null;

  function renderBackground(data) {
    var display = (data && data.display) || 'compact';
    var running = !!(data && data.status === 'running' && !data.manual);
    if (!running || display !== 'compact') { showBackground('auto', null); return; }
    var steps = data.steps || [];
    var done = 0;
    steps.forEach(function (step) {
      if (step.status === 'done' || step.status === 'warn' || step.status === 'skip') { done += 1; }
    });
    var percent = steps.length ? Math.round((done / steps.length) * 100) : 0;
    showBackground('auto', {priority:2,label:'自動整理中',count:percent + '%',percent:percent,
      title:'自動整理の進み具合。設定で表示方法を変えられる。'});
  }

  function pollBackground() {
    fetch('/api/refresh/status').then(function (r) { return r.json(); }).then(function (data) {
      var running = !!(data && data.status === 'running' && !data.manual);
      var display = (data && data.display) || 'compact';
      renderBackground(data);
      if (display === 'panel' && running) {
        // 大きなパネルは、自動整理でも一度だけ開いて通常の確認に任せる。
        if (autoPanelJob !== data.job_id) {
          autoPanelJob = data.job_id;
          renderProgress(data);
          pollRefresh(null, data.job_id);
        }
      } else {
        autoPanelJob = null;
      }
      if (lastAutoRunning && !running && data && data.status !== 'running') {
        setTimeout(pollView, 650);
      }
      lastAutoRunning = running;
    }).catch(function () {});
  }

  function startBackgroundPoll() {
    pollBackground();
    window.setInterval(pollBackground, 15000);
  }

  var lastViewStamp = null;
  var displayDays = null;
  var viewSequence = 0;
  var requestedDays = null;

  function viewStamp(data) {
    return [data.generated_at, data.search_revision, data.scope && data.scope.days, data.work && data.work.revision].join('|');
  }

  function initialDisplayDays() {
    var fromUrl = parseInt(queryValue('days') || '', 10);
    if (fromUrl > 0) { return fromUrl; }
    var data = window.SB_DATA || {};
    var meta = data.meta && typeof data.meta === 'object' ? data.meta : {};
    var display = meta.display && typeof meta.display === 'object' ? meta.display : {};
    var fromMeta = parseInt(display.days || '', 10);
    return fromMeta > 0 ? fromMeta : 7;
  }

  function fetchView(days) {
    return fetch('/api/view?days=' + encodeURIComponent(days)).then(function (r) {
      if (!r.ok) { throw new Error('view'); }
      return r.json();
    }).then(function (data) {
      if (!data || !data.generated_at || (data.scope && Number(data.scope.days) !== days)) {
        throw new Error('range');
      }
      return data;
    });
  }

  function pollView() {
    if (requestedDays !== null) { return; }
    var seq = ++viewSequence;
    fetchView(displayDays).then(function (data) {
      if (seq !== viewSequence) { return; }
      if (viewStamp(data) === lastViewStamp) {
        if (window.SB && window.SB.updateArchive) { window.SB.updateArchive(data.archive_revision); }
        return;
      }
      useView(data);
    }).catch(function () {});
  }

  window.SB_SET_RANGE = function (days) {
    var target = Math.min(90, Math.max(1, parseInt(days, 10) || 7));
    var seq = ++viewSequence;
    requestedDays = target;
    fetchView(target).then(function (data) {
      if (seq !== viewSequence) { return; }
      requestedDays = null;
      displayDays = target;
      post('/api/client-event', {event:'activity', name:'range', days:target}).catch(function () {});
      window.history.replaceState(null, '', window.location.pathname + '?days=' + displayDays);
      useView(data);
    }).catch(function () {
      if (seq !== viewSequence) { return; }
      requestedDays = null;
      post('/api/client-event', {event:'activity', name:'range_error', days:target}).catch(function () {});
      notice('表示期間を取得できませんでした。もう一度選んでください。');
    });
  };

  function startViewPoll() {
    var initial = window.SB_DATA || {};
    displayDays = Number(initial.scope && initial.scope.days) || initialDisplayDays();
    lastViewStamp = viewStamp(initial);
    window.setInterval(pollView, 30000);
  }

  window.addEventListener('unhandledrejection', function (event) {
    var reason = event && event.reason;
    try {
      post('/api/client-error', {
        message: String((reason && reason.message) || reason || 'unhandled rejection').slice(0, 240),
        source: 'unhandledrejection',
        line: 0,
        column: 0
      }).catch(function () {});
    } catch (e) { /* 記録できないときは画面を止めない */ }
  });

  window.onerror = function (message, source, line, column) {
    try {
      post('/api/client-error', {
        message: String(message || '').slice(0, 240),
        source: String(source || '').slice(0, 120),
        line: Number(line || 0),
        column: Number(column || 0)
      }).catch(function () {});
    } catch (e) { /* 記録できないときは画面を止めない */ }
  };

  function reportBrowser() {
    // どのブラウザで操作が失敗したかを、次のログで分かるようにする。
    var reduceMotion = false;
    try {
      reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
    } catch (e) { reduceMotion = false; }
    var info = {
      user_agent: String(navigator.userAgent || '').slice(0, 240),
      fetch: typeof window.fetch === 'function',
      promise: typeof window.Promise === 'function',
      url_search_params: typeof window.URLSearchParams === 'function',
      reduced_motion: reduceMotion,
      animations_enabled: document.documentElement.getAttribute('data-sb-motion') !== 'reduce'
    };
    post('/api/client-info', info).catch(function () {});
  }

  function start() {
    reportBrowser();
    window.addEventListener('sb-motion-change', reportBrowser);
    window.SB_REFRESH = startRefresh;
    firstRunBanner();
    startViewPoll();
    startBackgroundPoll();
    if (queryValue('days')) {
      window.SB_SET_RANGE(initialDisplayDays());
    }
    resumeProgress();
    pollArchive();
    setTimeout(maybeOpenFolderSetup, 600);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
