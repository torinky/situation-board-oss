/* 連携設定の見本。値と確認結果はこのページのメモリだけに置く。 */
(function () {
  'use strict';
  var services = { redmine: 'Redmine', gitlab: 'GitLab' };
  // 見本の識別子を保存する。名前や検索中の表示順を選択状態に使わない。
  var projects = [
    { id: 'operations', name: '運用改善' },
    { id: 'migration', name: '基盤移行' },
    { id: 'quality', name: '品質管理' },
    { id: 'support', name: '顧客サポート' }
  ];
  function initial() {
    return {
      page: 'redmine', sync: 'read',
      redmine: { enabled: true, url: 'https://redmine.example.invalid', projects: ['operations', 'migration'], env: 'REDMINE_API_KEY',
        comments: [], scope: 'related', minutes: '30' },
      gitlab: { enabled: true, url: 'https://gitlab.example.invalid', projects: ['operations', 'migration'], env: 'GITLAB_TOKEN',
        comments: [], scope: 'related', minutes: '30' }
    };
  }

  window.SB_CONNECTIONS = function (kit, apply) {
    kit.projects = projects;
    var saved, draft, currentPanel, active, requested;
    var catalogs = {}, restrictions = {};
    var results = {}, remembered = {}, samples = {}, pending = {};
    function reset() {
      saved = initial();
      restrictions = {};
      active = requested = false;
      currentPanel = draft = null;
      results = {}; remembered = {}; samples = {}; pending = {};
    }
    function open(service) {
      requested = Object.hasOwn(services, service) ? service : saved.page;
      window.SB_OPEN_SETTINGS('connection');
    }
    function save(outlook) {
      if (!draft) { return; }
      saved = structuredClone(draft);
      remembered = structuredClone(Object.assign({}, restrictions, results));
      var sources = {};
      Object.keys(services).forEach(function (key) {
        var config = saved[key], result = remembered[key];
        if (!config.enabled) { return; }
        var ids = config.projects.filter(function (id) { return !result || !result.denied.includes(id); });
        sources[key] = {
          ids:ids, scope:config.scope, comments:config.comments.slice(), denied:config.projects.length - ids.length,
          stale:result && result.sample === 'timeout', empty:result && result.sample === 'empty',
          alternate:config.url !== initial()[key].url
        };
      });
      apply(sources, outlook && saved.sync === 'explicit');
    }
    function put(parent, name, cls, text) {
      var node = kit.el(name, cls, text);
      parent.append(node);
      return node;
    }
    function control(parent, label, value, options, onEdit) {
      var wrap = put(parent, 'label', 'sb-link-field');
      put(wrap, 'span', '', label);
      var input = put(wrap, options ? 'select' : 'input', 'sb-settings-input');
      input.setAttribute('aria-label', label);
      if (options) {
        Object.entries(options).forEach(function (pair) { put(input, 'option', '', pair[1]).value = pair[0]; });
      } else {
        input.autocomplete = 'off';
        input.spellcheck = false;
        input.maxLength = 180;
      }
      input.value = value;
      input.addEventListener(options ? 'change' : 'input', function () { onEdit(input.value); });
      return input;
    }
    function invalid(config) {
      if (!config) { return null; }
      try {
        var url = new URL(config.url);
        if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) { throw Error(); }
      } catch (_) {
        return ['url', '接続先は https:// で始めてください。ユーザー名や認証情報は含めません。'];
      }
      if (config.web_url) {
        try {
          var web = new URL(config.web_url);
          if (web.protocol !== 'https:' || !/^https:\/\//i.test(config.web_url) ||
              /[\s\\@?#%]|\/\.\.?(?:\/|$)/.test(config.web_url) || web.port === '0') { throw Error(); }
        } catch (_) {
          return ['web_url', '画面用 URL は https:// で始めてください。認証情報や検索条件を除いてください。'];
        }
      }
      if (!config.projects.length) { return ['projects', 'プロジェクトを1件以上選んでください。候補がない場合は接続先を確認するか、このサービスの表示をオフにしてください。']; }
      if (!/^\d+$/.test(config.minutes) || +config.minutes < 1 || +config.minutes > 1440) {
        return ['minutes', '取得間隔は1〜1440分で指定してください。'];
      }
      return null;
    }
    function statusText(key) {
      if (pending[key]) { return '確認中…'; }
      var result = results[key];
      if (!result) { return '未確認'; }
      return result.message + '　' + result.at;
    }
    function paint(key) {
      if (!currentPanel || (!active && key !== 'outlook')) { return; }
      var block = currentPanel.querySelector('[data-probe="' + key + '"]');
      if (!block) { return; }
      var result = results[key];
      var button = block.querySelector('button');
      button.disabled = !!pending[key];
      block.dataset.tone = pending[key] ? 'busy' : result ? result.tone : 'idle';
      block.querySelector('[role=status]').textContent = statusText(key);
      if (key === 'outlook') { return; }
      var section = block.closest('.sb-link-source');
      section.querySelectorAll('[data-project]').forEach(function (row) {
        var selected = row.querySelector('input').checked;
        var denied = result && result.denied.includes(row.dataset.project);
        var label = pending[key] ? '確認中' : !result ? '未確認'
          : denied && result.label === '確認済み' ? '権限なし' : result.label;
        var state = row.querySelector('.sb-project-state');
        state.textContent = selected ? label : '';
        state.dataset.tone = denied ? 'warn' : result ? result.projectTone : block.dataset.tone;
      });
    }
    function invalidate(key) {
      delete results[key];
      delete pending[key];
      paint(key);
    }
    function showProblem(pair) {
      if (pair[0] === 'projects') {
        var search = currentPanel.querySelector('.sb-project-search input');
        search.value = '';
        search.dispatchEvent(new Event('input'));
      }
      var input = currentPanel.querySelector('[data-connection-field="' + pair[0] + '"]') ||
        currentPanel.querySelector('.sb-link-fetch button');
      if (!input) { return; }
      var warning = currentPanel.querySelector('.sb-link-error');
      warning.hidden = false;
      warning.textContent = pair[1];
      input.setAttribute('aria-invalid', 'true');
      input.setAttribute('aria-describedby', warning.id);
      input.focus();
    }
    function probe(key) {
      if (pending[key]) { return; }
      var problem = invalid(draft[key]);
      if (problem) { showProblem(problem); return; }
      var ticket = {};
      pending[key] = ticket;
      paint(key);
      // 条件を変えた後や閉じた後に、前の確認結果を表示しない。
      window.setTimeout(function () {
        if (pending[key] !== ticket) { return; }
        delete pending[key];
        var sample = samples[key] || 'ok';
        var ids = draft[key] ? draft[key].projects : [];
        var denied = sample === 'partial' ? ids.slice(-1) : sample === 'auth' ? ids : [];
        var messages = {
          ok: key === 'outlook' ? '読み取りを確認しました。フラグは変更していません。'
            : ids.length + '件の読み取りを確認しました。',
          empty: '読み取りを確認しました。担当課題は0件です。',
          auth: '本人を確認できません。認証の設定を確認してください。',
          partial: (ids.length - 1) + ' / ' + ids.length + ' 件を確認しました。'
            + '「権限なし」のプロジェクトの閲覧権限を確認してください。',
          offline: 'Outlook を起動してから、もう一度お試しください。',
          timeout: '時間内に応答がありませんでした。接続先の状態を確認してください。'
        };
        results[key] = { sample:sample, message: messages[sample], denied: denied,
          label: { ok: '確認済み', empty: '担当0件', timeout: '応答なし', partial: '確認済み', auth: '認証失敗' }[sample],
          tone: ['ok', 'empty'].includes(sample) ? 'ok' : 'warn',
          projectTone: ['ok', 'partial', 'empty'].includes(sample) ? 'ok' : 'warn',
          at: new Date().toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' }) };
        paint(key);
        if (key !== 'outlook') {
          if (results[key].tone === 'warn') { restrictions[key] = results[key]; }
          else { delete restrictions[key]; }
          if (active && draft.page === key) { paintPermissions(key); }
        }
      }, 580);
    }
    function addProbe(box, key) {
      var name = services[key] || 'Outlook';
      var bar = put(box, 'div', 'sb-link-check');
      bar.dataset.probe = key;
      var action = put(bar, 'button', 'sb-live-btn');
      action.type = 'button';
      action.append(kit.icon('activity'), kit.el('span', '', '接続を確認'));
      action.setAttribute('aria-label', name + ' の接続を確認');
      action.addEventListener('click', function () { probe(key); });
      put(bar, 'span').setAttribute('role', 'status');
      paint(key);
    }
    function projectPicker(box, key, cfg, edited) {
      var picker = put(box, 'div', 'sb-project-picker');
      picker.setAttribute('role', 'group');
      picker.setAttribute('aria-label', '対象プロジェクト');
      var header = put(picker, 'div', 'sb-project-header');
      var title = put(header, 'strong', '', '対象プロジェクト');
      title.prepend(kit.icon('folder'));
      var count = put(header, 'span', 'sb-project-count');
      count.setAttribute('aria-live', 'polite');
      var tools = put(picker, 'div', 'sb-project-tools');
      var field = put(tools, 'label', 'sb-project-search');
      field.append(kit.icon('search'));
      var search = put(field, 'input');
      search.type = 'search';
      search.placeholder = '名前や識別子で絞り込む';
      search.setAttribute('aria-label', services[key] + ' のプロジェクトを絞り込む');
      var choose = put(tools, 'button', 'sb-live-btn', '表示中をすべて選ぶ');
      var clear = put(tools, 'button', 'sb-live-btn', '選択を解除');
      choose.type = clear.type = 'button';
      var list = put(picker, 'div', 'sb-project-list');
      var state = catalogs[key];
      var entries = (state && state !== 'ok' && state !== 'timeout' ? [] : projects).map(function (p) {
        var row = put(list, 'label', 'sb-project-row');
        row.dataset.project = p.id;
        var checkbox = put(row, 'input');
        checkbox.type = 'checkbox';
        checkbox.checked = cfg.projects.includes(p.id);
        checkbox.setAttribute('aria-label', p.name);
        checkbox.dataset.connectionField = 'projects';
        var label = put(row, 'span', 'sb-project-name');
        put(label, 'b', '', p.name);
        var path = (key === 'gitlab' ? 'team/' : '') + p.id;
        put(label, 'small', '', path);
        var status = put(row, 'span', 'sb-project-state');
        status.id = 'sb-project-state-' + p.id;
        checkbox.setAttribute('aria-describedby', status.id);
        checkbox.addEventListener('change', update);
        return { row: row, check: checkbox, text: p.name + ' ' + path };
      });
      var empty = put(list, 'p', 'sb-project-empty', '該当するプロジェクトはありません。検索語を変えてください。');
      if (!entries.length) { empty.textContent = '候補を取得してから選んでください。'; search.disabled = true; }
      function filter() {
        var term = search.value.trim().toLowerCase();
        var shown = 0, checked = 0;
        entries.forEach(function (entry) {
          entry.row.hidden = !entry.text.toLowerCase().includes(term);
          if (!entry.row.hidden) {
            shown++;
            if (entry.check.checked) { checked++; }
          }
        });
        count.textContent = '表示 ' + shown + '件 ・ 選択 ' + cfg.projects.length + '件';
        empty.hidden = !!shown;
        choose.disabled = checked === shown;
        clear.disabled = !checked;
        clear.textContent = term ? '表示中の選択を解除' : '選択を解除';
      }
      function update() {
        cfg.projects = entries.filter(function (e) { return e.check.checked; })
          .map(function (e) { return e.row.dataset.project; });
        filter();
        edited();
      }
      function toggle(checked) {
        entries.forEach(function (entry) { if (!entry.row.hidden) { entry.check.checked = checked; } });
        update();
      }
      search.addEventListener('input', filter);
      choose.addEventListener('click', function () { toggle(true); });
      clear.addEventListener('click', function () { toggle(false); });
      filter();
    }

    function paintPermissions(key) {
      var box = currentPanel.querySelector('.sb-comment-permits');
      if (!box) { return; }
      var result = results[key] || restrictions[key];
      box.querySelectorAll('[role=switch]').forEach(function (check) {
        var denied = result && result.denied.includes(check.value);
        var changed = saved[key].url !== draft[key].url;
        var reason = denied ? '権限なし' : changed ? '接続先の保存後に設定' :
          !draft[key].enabled ? '連携オフ' : result && result.sample === 'timeout' ? '応答なし' : '';
        check.disabled = !!reason;
        check.closest('label').querySelector('small').textContent = reason || (check.checked ? '確認後に投稿' : '読み取りのみ');
      });
      var allowed = box.querySelectorAll('input:checked:enabled').length;
      box.querySelector('.sb-link-badge').textContent = allowed ? '許可 ' + allowed + '件' : '読み取りのみ';
    }
    function form(panels) {
      panels.replaceChildren();
      var section = put(panels, 'section', 'sb-settings-section sb-link-settings');
      section.id = 'sb-integrations-section';
      section.setAttribute('role', 'tabpanel');
      section.setAttribute('aria-labelledby', 'sb-settings-tab-integrations');
      var header = put(section, 'div', 'sb-link-header');
      put(header, 'h3', '', 'サービス別の設定');
      put(header, 'span', 'sb-link-badge', '接続の見本');
      var group = put(section, 'div', 'sb-link-services');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', '設定するサービス');
      var key = draft.page, name = services[key], cfg = draft[key];
      var badges = {};
      function counts() {
        Object.keys(badges).forEach(function (k) {
          badges[k].textContent = draft[k].enabled ? '利用中 · ' + draft[k].projects.length + '件' : 'オフ';
          badges[k].classList.toggle('is-on', draft[k].enabled);
        });
      }
      Object.entries(services).forEach(function (pair) {
        var btn = put(group, 'button', 'sb-live-btn');
        btn.type = 'button';
        put(btn, 'span', '', pair[1]);
        btn.setAttribute('aria-label', pair[1]);
        badges[pair[0]] = put(btn, 'small', 'sb-source-count');
        btn.setAttribute('aria-pressed', String(pair[0] === key));
        btn.addEventListener('click', function () {
          if (pair[0] === key) { return; }
          draft.page = pair[0];
          form(panels);
          panels.querySelector('[aria-pressed=true]').focus({ preventScroll: true });
        });
      });
      counts();
      if (cfg) {
        var box = put(section, 'div', 'sb-link-source');
        var enable = put(box, 'label', 'sb-comment-permit');
        var use = put(enable, 'input');
        use.type = 'checkbox';
        use.checked = cfg.enabled;
        put(enable, 'strong', '', 'このサービスの課題を表示する');
        var activeService = put(box, 'p', 'sb-link-caption');
        function showActive() {
          activeService.textContent = cfg.enabled ? 'Redmine と GitLab を同時に使えます。課題は一つの仕事一覧に表示します。'
            : name + ' の課題は一覧と登録先から外れます。設定内容は残ります。';
        }
        use.addEventListener('change', function () {
          cfg.enabled = use.checked;
          showActive();
          counts();
          commentSettings();
        });
        showActive();
        var defaults = initial()[key];
        var other = key === 'redmine' ? 'https://team.example.invalid' : 'https://git.example.invalid';
        var fields = put(box, 'div', 'sb-link-fields sb-connection-pair');
        var addresses = { [defaults.url]:defaults.url, [other]:other };
        function changedServer(value) {
          cfg.url = value;
          cfg.web_url = '';
          delete restrictions[key];
          cfg.env = defaults.env + (value === other ? '_ALT' : '');
          cfg.projects = [];
          cfg.comments = [];
          catalogs[key] = 'new';
          invalidate(key);
          form(panels);
          panels.querySelector('[data-connection-field=url]').focus();
        }
        var url = control(fields, name + ' の接続先 URL', cfg.url, addresses, changedServer);
        url.dataset.connectionField = 'url';
        var auth = control(fields, '認証に使う環境変数', cfg.env, null, function () {});
        auth.readOnly = true;
        var web = control(box, name + ' の画面用 URL（任意）', cfg.web_url || '', null, function (value) {
          cfg.web_url = value.trim().replace(/\/+$/, '');
          edited();
        });
        web.type = 'url';
        web.dataset.connectionField = 'web_url';
        web.placeholder = '空欄なら接続先と同じ';
        put(box, 'p', 'sb-link-caption', 'API と画面の URL が違う場合に指定します。履歴と新規作成に使います。空欄なら接続先 URL を使います。');
        var bar = put(box, 'div', 'sb-link-fetch');
        var fetch = put(bar, 'button', 'sb-live-btn', '候補を取得する');
        fetch.type = 'button';
        var info = put(bar, 'span', 'sb-link-caption');
        info.setAttribute('role', 'status');
        info.textContent = {
          new:'接続先を変更しました。候補を取得し直してください。',
          none:'閲覧できるプロジェクトは0件です。権限を確認してください。',
          missing:'接続先が未設定です。管理者に接続先の登録を依頼してください。',
          auth:'本人を確認できません。認証の設定を確認してください。',
          timeout:'候補を取得できません。接続を確認して再度お試しください。',
          ok:'接続ユーザーを確認しました。候補は' + projects.length + '件です。'
        }[catalogs[key]] || '登録済みの接続先と認証情報を使います。';
        fetch.addEventListener('click', function () {
          var sample = samples[key];
          catalogs[key] = ['none','timeout','auth'].includes(sample) ? sample : 'ok';
          if (sample === 'timeout') { restrictions[key] = {sample:sample, denied:[], label:'応答なし', message:'応答がありません。再確認してください。', at:'', tone:'warn'}; }
          if (catalogs[key] === 'none' || catalogs[key] === 'auth') { cfg.projects = []; cfg.comments = []; }
          invalidate(key);
          form(panels);
          panels.querySelector('.sb-link-fetch button').focus();
        });
        var permissions;
        function commentSettings() {
          if (!permissions) { return; }
          cfg.comments = cfg.comments.filter(function (id) { return cfg.projects.includes(id); });
          permissions.replaceChildren();
          var line = put(permissions, 'div', 'sb-link-header');
          put(line, 'strong', '', '回答のコメント投稿');
          var count = put(line, 'span', 'sb-link-badge');
          count.setAttribute('aria-live', 'polite');
          put(permissions, 'p', 'sb-link-caption', '許可したプロジェクトだけで、文面を確認してから回答を投稿できます。保存や接続確認では投稿しません。');
          projects.filter(function (p) { return cfg.projects.includes(p.id); }).forEach(function (p) {
            var label = put(permissions, 'label', 'sb-comment-permit');
            var check = put(label, 'input');
            check.type = 'checkbox';
            check.value = p.id;
            check.setAttribute('role', 'switch');
            check.setAttribute('aria-label', p.name + ' へのコメント投稿を許可');
            check.checked = cfg.comments.includes(p.id);
            put(label, 'span', '', p.name);
            put(label, 'small');
            check.addEventListener('change', function () {
              if (check.checked) { cfg.comments.push(p.id); }
              else { cfg.comments = cfg.comments.filter(function (id) { return id !== p.id; }); }
              paintPermissions(key);
            });
          });
          if (!cfg.projects.length) { put(permissions, 'p', 'sb-link-caption', '対象プロジェクトを選んでください。'); }
          paintPermissions(key);
        }
        function edited() {
          counts();
          invalidate(key);
          commentSettings();
          box.querySelectorAll('[aria-invalid]').forEach(function (n) {
            n.removeAttribute('aria-invalid');
            var status = n.closest('.sb-project-row');
            if (status) { n.setAttribute('aria-describedby', status.querySelector('.sb-project-state').id); }
            else { n.removeAttribute('aria-describedby'); }
          });
          box.querySelector('.sb-link-error').hidden = true;
        }
        projectPicker(box, key, cfg, edited);
        var warning = put(box, 'p', 'sb-link-error');
        warning.id = 'sb-link-error';
        warning.setAttribute('role', 'alert');
        warning.hidden = true;
        addProbe(box, key);
        permissions = put(box, 'div', 'sb-comment-permits');
        commentSettings();
        var schedule = put(box, 'div', 'sb-link-fields');
        function field(label, property, options) {
          var input = control(schedule, label, cfg[property], options, function (value) {
            cfg[property] = value;
            edited();
          });
          input.dataset.connectionField = property;
          return input;
        }
        field('取得する範囲', 'scope', { assigned: '自分の担当のみ', related: '担当と確認依頼', watching: '参照も含める' });
        field('取得間隔（分）', 'minutes').inputMode = 'numeric';
        var missing = catalogs[key] === 'missing';
        if (missing) {
          url.replaceChildren(new Option('未設定', ''));
          auth.value = '';
          box.querySelectorAll('input,select,button').forEach(function (n) { n.disabled = true; });
        }
      }
      var fold = put(section, 'details', 'sb-link-sample');
      fold.dataset.stateKey = 'mock-integration-sample';
      put(fold, 'summary', '', '接続結果の見本を切り替える');
      if (cfg) {
        control(fold, name + ' の確認結果', samples[key] || 'ok',
          { ok:'読み取り成功', empty:'担当0件', none:'候補0件', missing:'接続先なし', auth:'認証失敗', partial:'1件だけ閲覧権限なし', timeout:'応答なし' },
          function (value) {
            samples[key] = value;
            invalidate(key);
            if (missing || value === 'missing' || value === 'none') {
              catalogs[key] = value === 'missing' ? 'missing' : 'new';
              cfg.enabled = value !== 'missing';
              cfg.comments = []; cfg.projects = [];
              form(panels);
              panels.querySelector('.sb-link-sample').open = true;
              panels.querySelector('.sb-link-sample select').focus();
            } else { paintPermissions(key); }
          });
      }
    }

    function flagSettings(section) {
      var outlook = put(section, 'div', 'sb-link-outlook sb-link-settings');
      var line = put(outlook, 'div', 'sb-link-header');
      put(line, 'strong', '', '個人タスク');
      control(line, '期限フラグ', draft.sync, { read: '読み取りのみ', explicit: '自分の操作を反映' },
        function (mode) { draft.sync = mode; invalidate('outlook'); });
      put(outlook, 'p', 'sb-link-caption', '反映するのは本人が指定した期限、完了、取り消しだけです。完了するとフラグを外し、記録はボードに残します。');
      addProbe(outlook, 'outlook');
      var fold = put(outlook, 'details', 'sb-link-sample');
      fold.dataset.stateKey = 'mock-outlook-sample';
      put(fold, 'summary', '', '接続結果の見本を切り替える');
      section.querySelector('.sb-settings-toggle').after(outlook);
      control(fold, 'Outlook の確認結果', samples.outlook || 'ok',
        { ok: '読み取り成功', offline: 'Outlook 停止', timeout: '応答なし' },
        function (value) { samples.outlook = value; invalidate('outlook'); });
    }

    // 本体の設定ダイアログが描き直されても編集中の接続先は保持する。
    function mount(panel) {
      if (panel === currentPanel) { return; }
      currentPanel = panel;
      if (!panel) {
        draft = null;
        active = false;
        catalogs = {};
        pending = {}; samples = {}; results = {};
        return;
      }
      if (!draft) {
        draft = structuredClone(saved);
        results = structuredClone(remembered);
        restrictions = structuredClone(remembered);
      }
      var nav = panel.querySelector('.sb-settings-nav');
      var connection = panel.querySelector('#sb-settings-tab-connection');
      var panels = panel.querySelector('.sb-settings-panels');
      var tab = kit.el('button', 'sb-settings-nav-btn sb-link-tab');
      tab.id = 'sb-settings-tab-integrations';
      tab.type = 'button';
      tab.tabIndex = -1;
      tab.title = '連携（Redmine、GitLab）';
      tab.setAttribute('role', 'tab');
      tab.setAttribute('aria-label', '連携');
      tab.setAttribute('aria-selected', 'false');
      tab.setAttribute('aria-controls', 'sb-integrations-section');
      var label = kit.el('span', '', '連携');
      label.append(kit.el('small', '', 'Redmine / GitLab'));
      tab.append(kit.icon('plug'), label);
      connection.after(tab);
      var button = panel.querySelector('.sb-settings-save');
      function show(focus) {
        active = true;
        Array.from(nav.children).forEach(function (item) {
          item.classList.toggle('is-selected', item === tab);
          item.setAttribute('aria-selected', String(item === tab));
          item.tabIndex = item === tab ? 0 : -1;
        });
        panel.querySelector('.sb-settings-intro').textContent = '選んだ範囲はこのページでのみ有効です。実際の通信は行いません。';
        form(panels);
        panels.scrollTop = 0;
        if (focus) { tab.focus(); }
      }
      nav.addEventListener('click', function (event) {
        var target = event.target.closest('[role=tab]');
        if (!target) { return; }
        if (target === tab) { show(true); } else { active = false; }
      }, true);
      nav.addEventListener('keydown', function (event) {
        var tabs = Array.from(nav.children);
        var i = tabs.indexOf(event.target);
        if (i < 0) { return; }
        if (event.key === 'Home') { i = 0; }
        else if (event.key === 'End') { i = tabs.length - 1; }
        else if (['ArrowRight','ArrowDown'].includes(event.key)) { i = (i + 1) % tabs.length; }
        else if (['ArrowLeft','ArrowUp'].includes(event.key)) { i = (i + tabs.length - 1) % tabs.length; }
        else { return; }
        event.preventDefault();
        event.stopPropagation();
        tabs[i].click();
      }, true);
      button.addEventListener('click', function (event) {
        var key = Object.keys(services).find(function (k) { return draft[k].enabled && invalid(draft[k]); });
        if (!key) { return; }
        event.stopImmediatePropagation();
        event.preventDefault();
        if (!active || draft.page !== key) { draft.page = key; show(false); }
        showProblem(invalid(draft[key]));
      }, true);
      if (panel.querySelector('.sb-settings-error')) { active = false; }
      if (requested || active) {
        if (requested) { draft.page = requested; }
        show(requested);
        if (requested && !button.disabled) {
          // 設定の読み込み後、本体が元のタブに戻すフォーカスだけを補正する。
          requested = false;
          window.setTimeout(function () {
            if (currentPanel === panel && active && document.activeElement === connection) { tab.focus(); }
          }, 0);
        }
      } else {
        // 既存の Outlook 設定からも、チーム側の設定へ直接移動できる。
        var section = panels.querySelector('#sb-connection-section');
        if (section) {
          flagSettings(section);
          var go = kit.el('button', 'sb-live-btn sb-link-jump', 'Redmine・GitLab の連携設定を開く');
          go.type = 'button';
          go.addEventListener('click', function () { show(true); });
          section.querySelector('.sb-settings-h').after(go);
        }
      }
    }
    return { mount: mount, reset: reset, open: open, save: save };
  };
})();
