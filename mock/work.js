/* 匿名データだけで動く仕事の見本。メールの分類は変えず、本人が次に動く場所を投影する。 */
(function () {
  'use strict';

  var roles = { mine: '自分が担当', wait: '回答待ち', review: '確認依頼', watch: '参照のみ',
    later: 'あとで見る', done: '完了' };
  var symbols = { mine: 'bolt', wait: 'clock', review: 'decision', watch: 'layers', later: 'pin', done: 'done' };
  var systems = { redmine: 'Redmine', gitlab: 'GitLab' };
  var findLabel = 'チケットを探す';

  function start(kit, source, host, root, refreshToday) {
    var el = kit.el, icon = kit.icon;
    var threads = new Map(source.threads.map(function (t) { return [t.id, t]; }));
    // 外部課題はプロジェクトと番号で1件。各メールからは同じ仕事を参照する。
    var issues = new Map(), records = new Map(), personal = new Map();
    var flags = new Map(), outcome = 'ok', nextUp;
    var latest = 'ok', provider = 'redmine', nextNumber = 10060, readOnly = false, linked = true;
    // 保存前は両方の操作を試せる。保存後はサービスごとに選択と権限を照合する。
    var configured = false, sources, serviceFilter = '';
    var projects = kit.projects.slice(0, 2);
    var dashboard, strip, opener, filter = 'all', projectFilter = '';
    var listState = {text:'', kind:'', page:0, size:10};
    function mailLinks(id) {
      var r = records.get(id);
      return r && r.keys ? r.keys.map(function (k) { return issues.get(k); }).filter(inScope) : [];
    }
    function remember(id, item, replace) {
      var r = record(id);
      r.keys = r.keys || [];
      r.keys.forEach(function (k) { drafts.delete(k); });
      if (replace) {
        issues.get(replace.key).origins.delete(id);
        r.keys.splice(r.keys.indexOf(replace.key), 1, item.key);
      } else if (!r.keys.includes(item.key)) { r.keys.push(item.key); }
      r.key = r.keys[0];
      r.status = 'linked';
      item.origins.add(id);
    }
    function relation(id) {
      var refs = threads.get(id).ticket_refs || [];
      var links = mailLinks(id);
      var candidates = Array.from(issues.values()).filter(function (it) { return inScope(it) && refs.includes(it.ref); });
      var error = latest !== 'ok' && linked && (refs.length || links.length);
      return {id:id, links:links, refs:refs, candidates:candidates,
        status:window.SB.ticketStatus(links, refs, candidates, error ? 'error' : '')};
    }
    function serviceOf(item) { return item.ref.split('-')[0].toLowerCase(); }
    function scopeFor(item) { return item && configured && sources[serviceOf(item)]; }
    function inScope(item) {
      if (!linked || !item) { return false; }
      if (!configured) { return projects.some(function (p) { return p.id === item.projectId; }); }
      var cfg = scopeFor(item);
      return cfg && cfg.ids.includes(item.projectId) && !!cfg.alternate === !!item.alternate &&
        !(cfg.scope === 'assigned' && item.owner !== '自分') && !(cfg.empty && item.owner === '自分' && item.seeded);
    }
    function targets(key) {
      if (!configured || !key) { return projects; }
      return projects.filter(function (p) { return sources[key] && sources[key].ids.includes(p.id); });
    }
    function projectOptions(all, key) {
      var options = { '': all ? 'すべてのプロジェクト' : '登録先を選んでください' };
      targets(key).forEach(function (p) { options[p.id] = p.name; });
      return options;
    }
    function serviceOptions(all) {
      var options = all ? {'':'すべてのサービス'} : {};
      Object.keys(systems).forEach(function (k) {
        if (!configured || (sources[k] && sources[k].ids.length && (all || !sources[k].stale))) { options[k] = systems[k]; }
      });
      return options;
    }
    function sourceWarnings(parent) {
      if (!configured) { return; }
      Object.keys(sources).forEach(function (k) {
        var cfg = sources[k];
        if (cfg.stale) { put(parent, 'span', 'sb-w-stale', systems[k] + ' は応答なし · 前回の取得分のみ（as of 11/10 17:30）'); }
        if (cfg.denied) { put(parent, 'span', 'sb-w-stale', systems[k] + ' の' + cfg.denied + '件を確認できません。連携設定を確認してください。'); }
      });
    }
    function matchesProject(item, id) {
      return !id || item.projectId === id || (item.parent && item.parent.projectId === id);
    }
    var dialog = el('dialog', 'sb-ticket-drawer sb-work');
    dialog.setAttribute('aria-labelledby', 'sb-work-heading');
    var head = el('div', 'sb-ticket-drawer-head'), heading = el('h2');
    heading.id = 'sb-work-heading';
    var body = el('div', 'sb-ticket-drawer-body');
    var title = el('div', 'sb-ticket-drawer-title');
    title.append(icon('layers'), heading);
    head.append(title);
    var close = button(head, '閉じる', requestClose, '', 'close');
    dialog.append(head, body);
    host.append(dialog);
    var showDrawer = window.SB_DRAWER(dialog, requestClose);
    var drafts = new Map(), searches = new Map(), shareChoices = new Map();
    var resumeWork, settingsReturn, helpOrigin, settingsChanged;
    dialog.addEventListener('cancel', function (event) {
      event.preventDefault();
      requestClose();
    });
    function requestClose() {
      if (dialog.getAttribute('aria-busy') === 'true') { return; }
      if (!Array.from(drafts.values()).some(function (d) { return d.dirty; })) {
        dialog.close();
        return;
      }
      var warning = body.querySelector('.sb-w-discard');
      if (!warning) {
        warning = prompt(body, '編集したコメント案を破棄しますか？', '閉じると編集内容は残りません。', 'wait');
        warning.classList.add('sb-w-discard');
        warning.setAttribute('role', 'alert');
        button(warning, '編集を続ける', function () { warning.remove(); (body.querySelector('textarea') || close).focus(); }, '', 'pencil');
        button(warning, '破棄して閉じる', function () { dialog.close(); }, '', 'close');
        body.prepend(warning);
      }
      body.scrollTop = 0;
      warning.querySelector('button').focus();
    }

    function put(parent, type, cls, text) {
      var n = el(type, cls, text);
      parent.append(n);
      return n;
    }
    function button(parent, text, run, style, symbol) {
      var b;
      if (style && style.startsWith('sb-w-')) {
        b = put(parent, 'button', 'sb-w-btn ' + style);
        b.type = 'button';
        if (symbol) { b.append(icon(symbol)); }
        b.append(el('span', '', text));
      } else {
        b = kit.action(text, style || '', symbol || 'chevron');
        parent.append(b);
      }
      b.addEventListener('click', function (event) {
        event.preventDefault();
        event.stopPropagation();
        run(b);
      });
      return b;
    }
    function fold(parent, label, key) {
      var d = put(parent, 'details', 'sb-w-fold');
      d.dataset.stateKey = 'work-' + key;
      put(d, 'summary', '', label);
      return d;
    }
    function select(parent, label, values, current, change) {
      var wrap = put(parent, 'label', 'sb-w-field', label);
      var input = put(wrap, 'select');
      Object.entries(values).forEach(function (pair) {
        put(input, 'option', '', pair[1]).value = pair[0];
      });
      input.value = current;
      if (change) { input.addEventListener('change', function () { change(input.value); }); }
      return input;
    }
    function main(parent, text, run, sym) {
      return button(parent, text, run, 'is-primary', sym || 'chevron');
    }
    function note(parent, text) { return put(parent, 'p', 'sb-w-note', text); }
    function prompt(parent, title, text, tone) {
      var box = put(parent, 'div', 'sb-w-prompt ' + (tone || ''));
      put(box, 'b', '', title);
      if (text) { note(box, text); }
      return box;
    }
    var listOrigin = null;
    function keepListPosition(b) {
      if (heading.textContent !== '仕事一覧') { return; }
      listOrigin = {
        selected: b.dataset.row, top: body.scrollTop,
        parent: b.dataset.parent, index: Array.from(body.querySelectorAll('.sb-w-row')).indexOf(b),
        expanded: Array.from(body.querySelectorAll('.sb-todo-branches[open]'), function (d) { return d.dataset.stateKey; })
      };
    }
    function returnToList() {
      var origin = listOrigin;
      overview(filter);
      if (!origin) { return; }
      body.querySelectorAll('.sb-todo-branches').forEach(function (d) {
        d.open = origin.expanded.includes(d.dataset.stateKey);
      });
      var row = Array.from(body.querySelectorAll('[data-row]')).find(function (n) {
        return n.dataset.row === origin.selected && n.getClientRects().length;
      });
      body.scrollTop = origin.top;
      var rows = Array.from(body.querySelectorAll('.sb-w-row'));
      var next = row || rows.find(function (b) { return b.dataset.row === origin.parent; }) ||
        rows[Math.min(origin.index, rows.length - 1)] || body.querySelector('.sb-w-count[aria-pressed=true]');
      if (next) {
        next.focus({preventScroll:true});
        if (!row) { next.scrollIntoView({block:'nearest'}); }
      }
    }
    function screen(name, resume) {
      resumeWork = resume;
      heading.textContent = name;
      body.replaceChildren();
      body.scrollTop = 0;
      if (listOrigin && ['メールと仕事', '仕事の詳細', 'フラグ付きメール'].includes(name)) {
        var back = kit.backButton(returnToList, '一覧に戻る');
        back.classList.add('sb-w-list-back');
        body.append(back);
      }
      showDrawer();
      (body.querySelector('.sb-w-list-back') || close).focus({ preventScroll: true });
    }
    dialog.addEventListener('close', function () {
      if (dialog.open || !dialog.isConnected || settingsReturn) { return; }
      listOrigin = null;
      helpOrigin = resumeWork = null;
      drafts.clear(); searches.clear(); shareChoices.clear();
      if (opener && !opener.isConnected && dashboard) {
        var id = opener.dataset.ticketOpen;
        opener = id && Array.from(dashboard.querySelectorAll('.sb-action-detail')).find(function (b) {
          return b.dataset.ticketOpen === id;
        }) || strip.querySelector('.all');
      }
      if (opener && opener.isConnected) { opener.focus({ preventScroll: true }); }
    });
    function date(t) { return t.due ? t.due.slice(5, 10).replace('-', '/') : '期限なし'; }
    function issue(ref, name, role, owner, deadline, next, scope) {
      var project = kit.projects.find(function (p) { return p.id === (scope || 'operations'); });
      var alternate = !!(configured && scopeFor({ref:ref}) && scopeFor({ref:ref}).alternate);
      var key = (alternate ? 'alt/' : '') + project.name + '/' + ref;
      var item = { key: key, alternate:alternate, ref: ref, projectId: project.id, project: project.name, title: name, role: role,
        owner: owner, deadline: deadline, due: deadline === null ? '—' : date({ due: deadline }),
        next: next, status: '進行中', origins: new Set() };
      issues.set(key, item);
      return item;
    }
    function record(id) {
      if (!records.has(id)) { records.set(id, { id: id, status: 'unprocessed' }); }
      return records.get(id);
    }
    function own(id, role) {
      var t = threads.get(id);
      if (!flags.has(id)) { flags.set(id, { confirmed: null, local: null }); }
      record(id).status = role === 'later' ? 'later' : 'personal';
      personal.set(id, { id: id, title: t.subject, role: role, owner: '自分', due: date(t),
        status: role === 'later' ? '保留' : '個人タスク',
        next: role === 'later' ? '内容を確認して仕分ける' : '内容を確かめて対応する' });
    }
    function task(id) {
      return mailLinks(id)[0] || personal.get(id);
    }
    function list() {
      var external = latest === 'none' ? [] : Array.from(issues.values()).filter(inScope);
      var tasks = Array.from(personal.values());
      issues.forEach(function (t) { t.children = []; });
      if (taskState === 'ok') {
        demoTasks.forEach(function (t) {
          if (t.role !== 'done' && external.includes(t.parent)) { t.parent.children.push(t); }
          else { tasks.push(t); }
        });
        flags.forEach(function (f, id) {
          if ((f.confirmed === null && !f.closedFromIssue && !f.error) || personal.has(id)) { return; }
          var parent = external.find(function (t) { return t.origins.has(id); });
          var child = {title:threads.get(id).subject, id:id, owner:'自分', role:f.closedFromIssue ? 'done' : 'mine',
            todo:true, isMail:true, parent:parent, flagSource:f,
            next:f.error ? 'Outlook への反映を確認する' : 'フラグ付きメール', due:f.closedFromIssue ? '—' : date({due:f.local})};
          if (parent && !f.closedFromIssue) { parent.children.push(child); } else { tasks.push(child); }
        });
      }
      return tasks.concat(external);
    }
    function seed() {
      records.clear(); issues.clear(); personal.clear(); flags.clear(); outcome = 'ok';
      nextNumber = 10060;
      var first = issue('REDMINE-10001', '顧客との日程調整', 'mine', '自分', '2026-11-13', '回答案を確認する');
      issue('REDMINE-10042', '検証環境の復旧', 'mine', '自分', '2026-11-12', '復旧手順を確認する', 'migration');
      issue('GITLAB-45', '受入条件の見直し', 'mine', '自分', '', 'テスト対象の範囲を決める');
      issue('GITLAB-45', '移行手順のレビュー', 'review', '開発担当', '2026-11-11', '切り戻しの条件を確認する', 'migration');
      issue('REDMINE-10005', '日程の回答確認', 'wait', '設計担当', '2026-11-12', '11/11 15:00 に見通しを聞く');
      issue('REDMINE-10024', '進め方の相談', 'watch', '運用担当', '2026-11-14', '更新を確認する');
      [['10014', '仕様の確認'], ['10031', 'テスト結果の確認'], ['10040', '関係者との調整'],
        ['10010', '仕様書の確認'], ['10050', '回答の取りまとめ']].forEach(function (pair) {
        issue('REDMINE-' + pair[0], pair[1], 'watch', '担当チーム', null, '経過を確認する');
      });
      issue('REDMINE-10052', '検査手順の確認', 'mine', '自分', '2026-11-12', '検査手順の変更点を確認する', 'quality');
      issues.forEach(function (item) { item.seeded = true; });
      issue('REDMINE-10053', '問い合わせの回答案', 'review', '窓口担当', '2026-11-13', '回答案を確認する', 'support');
      issue('GITLAB-46', 'テスト結果の集計', 'mine', '自分', '2026-11-12', '集計結果を共有する', 'quality');
      issue('GITLAB-47', '案内の更新', 'mine', '自分', '2026-11-13', '公開前の文面を確認する', 'support');
      if (threads.has('mail:thread:007')) {
        own('mail:thread:007', 'mine');
        flags.set('mail:thread:007', { confirmed: '2026-11-16', local: '2026-11-16' });
      }
      // 一意な Redmine 番号は確定済み。002 は本人が一度外した場合の見本。
      threads.forEach(function (t, id) {
        var refs = t.ticket_refs || [];
        if (id === 'mail:thread:002' || refs.length !== 1 || !refs[0].startsWith('REDMINE-')) { return; }
        var candidates = Array.from(issues.values()).filter(function (it) { return inScope(it) && it.ref === refs[0]; });
        if (candidates.length === 1) { remember(id, candidates[0]); }
      });
      if (threads.has('mail:thread:014')) { remember('mail:thread:014', first); }
    }
    seed();

    // 確定した関連がある場合だけ、仕事とメールを1行にまとめる。
    function today(actions) {
      var rows = new Map();
      if (latest !== 'none') {
        issues.forEach(function (item) {
          if (!inScope(item)) { return; }
          if (!item.deadline || !['mine', 'review'].includes(item.role)) { return; }
          rows.set(item.key, { work_key: item.key, title: item.title, due: item.deadline,
            reason: item.next });
        });
      }
      actions.forEach(function (action) {
        var id = action.thread_id, r = records.get(id);
        if (r && (r.status === 'ignored' || r.status === 'later')) { return; }
        var taskMail = personal.get(id);
        if (taskMail && taskMail.role === 'done') { return; }
        var mail = projectMail(threads.get(id));
        if (mail !== threads.get(id)) {
          action = Object.assign({}, action, { due: mail.due, due_source: mail.due_source, due_basis: null });
        }
        var links = latest === 'none' ? [] : mailLinks(id);
        if (!links.length) { rows.set(id, action); }
        links.forEach(function (match) {
          var row = rows.get(match.key);
          if (row && !row.thread_id) {
            rows.set(match.key, Object.assign({}, row, {thread_id:id, title:action.title}));
          }
        });
      });
      // 期限が同じときは外部課題、次にメールの元の優先順を保つ。
      var ordered = Array.from(rows.values()).sort(function (a, b) {
        return (a.due || '9999-12-31').localeCompare(b.due || '9999-12-31');
      });
      nextUp = ordered[0];
      return ordered;
    }

    function label(id) {
      var r = records.get(id), item = task(id);
      if (r && r.pending) { return '番号待ち'; }
      if (r && r.status === 'ignored') { return '対象外'; }
      if (!item) { return ''; }
      if (!item.ref) {
        var flag = flags.get(id);
        if (flag && flag.error) { return item.status + ' · Outlook 要確認'; }
        return item.status + (flag && flag.confirmed !== null ? ' · Outlook' : '');
      }
      return item.project + ' / ' + item.ref + ' · ' + (latest === 'none' ? '未取得' : roles[item.role]);
    }
    function openMail(id, trigger) {
      opener = trigger || document.activeElement;
      if (latest !== 'none' && inScope(issues.get(id))) { issueDetail(issues.get(id)); }
      else if (threads.has(id)) { detail(id); }
    }
    window.SB_OPEN_TICKET = openMail;

    function overviewRow(parent, item, run) {
      var b = button(parent, '', run, 'sb-w-row ' + item.role);
      b.replaceChildren();
      var text = put(b, 'span');
      var source = item.todo || (flags.has(item.id) && flags.get(item.id).confirmed !== null) ? 'Outlook To Do' : '個人';
      put(text, 'small', 'sb-w-tag', roles[item.role] + '  /  ' + (item.ref ? item.project + ' / ' + item.ref : source));
      put(text, 'b', '', item.title);
      put(text, 'span', 'sb-w-next', item.todo && item.role === 'done' ? '完了しました' : item.next);
      var meta = put(b, 'span', 'sb-w-meta');
      put(meta, 'span', '', item.owner);
      put(meta, 'small', '', item.due);
      b.append(icon('chevron'));
      return b;
    }
    function boardLine(id, trigger) {
      var name = label(id);
      var item = task(id);
      trigger.className = 'sb-w-entry ' + (item ? item.role : '');
      trigger.replaceChildren(icon(name ? 'layers' : 'decision'), el('span', '', name || '仕分ける'), icon('chevron'));
      var ctx = relation(id);
      trigger.removeAttribute('data-ticket-state');
      if (linked && ctx.status.kind !== 'none' && !record(id).pending) {
        trigger.dataset.ticketState = ctx.status.kind;
        var caption = ctx.links.length ? ctx.links[0].ref + (ctx.links.length > 1 ? ' 他' + (ctx.links.length - 1) + '件' : '') :
          ctx.refs.join(' / ');
        trigger.replaceChildren(icon(ctx.status.icon), el('span', '', caption + ' · ' + ctx.status.label), icon('chevron'));
      }
      trigger.setAttribute('aria-haspopup', 'dialog');
    }
    function decorate(card) {
      if (!dashboard || !card.matches('.sb-card[data-thread-id]') || !threads.has(card.dataset.threadId)) { return; }
      var id = card.dataset.threadId;
      var trigger = card.querySelector('.sb-w-entry');
      if (!trigger) {
        var meta = card.querySelector('.sb-card-meta');
        if (!meta) { return; }
        trigger = button(meta, '', function (b) { openMail(id, b); }, 'sb-w-entry');
      }
      card.querySelectorAll('.sb-card-meta .sb-chip.is-ticket').forEach(function (chip) { if (linked) { chip.remove(); } });
      boardLine(id, trigger);
    }
    // 分類ごとのページ送りではカードだけが作り直される。
    var observer = new MutationObserver(function (changes) {
      changes.forEach(function (change) {
        change.addedNodes.forEach(function (node) {
          if (node.nodeType === 1 && node.classList.contains('sb-card')) { decorate(node); }
        });
      });
    });
    function count(items, role) { return items.filter(function (t) { return t.role === role; }).length; }
    function includeRow(item, group) {
      if (item.children && item.children.length && ['all', 'mine', 'act'].includes(group)) { return true; }
      if (group === 'act') { return item.role === 'mine' || item.role === 'review'; }
      return group === 'all' ? item.role !== 'done' : item.role === group;
    }
    function counter(parent, role, text, items) {
      var n = role === 'all' ? items.filter(function (item) { return includeRow(item, role); }).length : count(items, role);
      var b = button(parent, text, function (trigger) {
        if (!dialog.open) {
          opener = trigger; projectFilter = serviceFilter = '';
          listState.text = listState.kind = '';
        }
        listState.page = 0;
        overview(role);
      }, 'sb-w-count ' + role, symbols[role] || 'layers');
      put(b, 'b', '', latest === 'none' && role !== 'later' ? '—' : n);
      b.dataset.group = role;
      return b;
    }
    function briefing(items) {
      var line = put(strip, 'div', 'sb-w-briefing');
      var pending = items.find(function (t) { return t.id && flags.has(t.id) && flags.get(t.id).error; });
      if (pending) {
        button(line, 'Outlook への反映を確認する', function (b) { openMail(pending.id, b); }, 'sb-w-alert', 'clock');
      }
      if (!linked) {
        put(line, 'span', '', 'チームの連携はオフです。個人の作業とメールを表示しています。');
        return;
      }
      if (latest !== 'ok') {
        put(line, 'span', '', '外部課題の最新の担当と期限は確認できません。');
        return;
      }
      sourceWarnings(line);
      var first = nextUp, wait = items.find(function (t) { return t.role === 'wait'; });
      if (first) {
        var lead = put(line, 'span');
        put(lead, 'b', '', '最初に確認');
        lead.append(date(first) + '　' + first.title);
      }
      if (wait) {
        var follow = put(line, 'span');
        put(follow, 'b', '', '回答待ち');
        follow.append(wait.owner + 'に ' + wait.next);
      }
    }
    function updateBoard(attaching) {
      if (!dashboard) { return; }
      if (!attaching) { refreshToday(); }
      var items = list();
      strip.replaceChildren();
      counter(strip, 'all', '仕事一覧', items);
      Object.keys(roles).forEach(function (role) {
        if (['later', 'done'].includes(role) && !count(items, role)) { return; }
        counter(strip, role, roles[role], items);
      });
      if (latest !== 'ok') { put(strip, 'small', 'sb-w-stale', availability()); }
      button(strip, '使い方を見る', function (b) { opener = b; guide(); }, 'sb-w-guide', 'info');
      briefing(items);
      dashboard.querySelectorAll('.sb-action-detail').forEach(function (b) {
        var id = b.dataset.ticketOpen, row = b.closest('.sb-action');
        var meta = row.querySelector('.sb-action-reason');
        var old = meta.querySelector('.sb-w-mark');
        if (old) { old.remove(); }
        var item = issues.get(b.dataset.workKey) || task(id);
        var name = item && item.ref && latest !== 'none' ? item.project + ' / ' + item.ref + ' · ' + roles[item.role] : label(id);
        if (name) {
          var mark = el('span', 'sb-w-mark ' + (item ? item.role : ''), name);
          if (item && item.ref && latest === 'stale') { mark.textContent += ' · ' + availability(); }
          meta.prepend(mark);
        }
      });
      root.querySelectorAll('.sb-card[data-thread-id]').forEach(decorate);
      // 元のメールの分類と、外部の仕事で本人が動く場所は独立している。
      ['act', 'wait'].forEach(function (key) {
        var lane = root.querySelector('.sb-col-' + key);
        if (!lane) { return; }
        var slot = lane.querySelector('.sb-w-lane');
        if (!slot) { slot = el('div', 'sb-w-lane'); lane.querySelector('.sb-panel-head').after(slot); }
        slot.replaceChildren();
        var selected = items.filter(function (t) {
          return key === 'wait' ? t.role === 'wait' : t.role === 'review' || t.role === 'mine';
        });
        if (!selected.length) { return; }
        var recent = selected.find(function (t) { return t.changed; }) || selected.find(function (t) { return t.role === 'review'; }) || selected[0];
        var b = button(slot, recent.next, function (trigger) {
          opener = trigger;
          showItem(recent);
        },
          'sb-w-shortcut ' + recent.role, symbols[recent.role]);
        b.dataset.ref = recent.ref || '';
        b.dataset.workKey = recent.key || recent.id;
        b.title = recent.title;
        b.append(icon('chevron'));
        var more = button(slot, '仕事 ' + selected.length, function (trigger) {
          opener = trigger; projectFilter = serviceFilter = ''; overview(key);
        }, 'sb-w-more');
        more.setAttribute('aria-label', (key === 'wait' ? '回答待ち' : '自分が担当する仕事と確認依頼') + 'の一覧を見る');
      });
    }
    function attach(node) {
      observer.disconnect();
      dashboard = node;
      if (!node) { return; }
      strip = el('nav', 'sb-work-strip');
      strip.setAttribute('aria-label', '仕事の一覧と使い方');
      node.prepend(strip);
      updateBoard(true);
      var cols = root.querySelector('.sb-columns');
      if (cols) { observer.observe(cols, { subtree: true, childList: true }); }
    }

    function availability() {
      if (!linked) { return '連携なし'; }
      return latest === 'stale' ? '取得失敗 · as of 11/10 17:30' : '外部課題は未取得';
    }
    function blocked() {
      if (!linked) {
        note(body, 'チームの連携を利用しない設定です。設定の「連携」で登録先を選んでください。');
        button(body, '連携設定を開く', goSettings, '', 'plug');
        return true;
      }
      if (!projects.length) {
        note(body, '閲覧できるプロジェクトがありません。連携設定で接続を確認してください。');
        button(body, '連携設定を開く', goSettings, '', 'plug');
        return true;
      }
      if (latest === 'ok') { return false; }
      var alert = prompt(body, availability(), '最新の担当を確認できません。取得状態を「最新」に戻してお試しください。', 'wait');
      button(alert, '最新の見本に戻す', function () { latest = 'ok'; updateBoard(); overview('all'); });
      return true;
    }
    // To Do と外部課題の関係は、確認済みの元メールか明示した対応だけを使う。
    var demoTasks = [], taskState = 'ok';
    function taskPreview(example) {
      if (['conflict', 'unknown', 'failed'].includes(example)) { outcome = example; }
      taskState = ['empty', 'loading', 'error'].includes(example) ? example : 'ok';
      demoTasks = [];
      var samples = [
        ['REDMINE-10001', 'operations', ['候補日を集める', '試験担当の出席を確認する', '顧客に日程を回答する']],
        ['REDMINE-10042', 'migration', ['復旧手順を確認する', '動作を確認する', '復旧を連絡する']],
        ['GITLAB-45', 'operations', ['受入条件を整理する', '試験項目を確認する', '資料を更新する']],
        ['REDMINE-10005', 'operations', ['回答を確認する', '担当者に日程を伝える', '会議室を確保する']]
      ];
      samples.forEach(function (sample, i) {
        var parent = Array.from(issues.values()).find(function (it) {
          return it.ref === sample[0] && it.projectId === sample[1];
        });
        var size = [3, 14, 12, 14][i];
        for (var n = 0; n < size; n++) {
          addTask(n < 3 ? sample[2][n] : '確認依頼 ' + (n + 1), parent);
        }
      });
      ['打ち合わせの準備', '月次資料の確認', '納品日の回答', '議事録の作成', '見積書の確認',
       '報告会の準備', '資料の送付', '申請内容の確認', '連絡先の確認', '次回の打ち合わせ',
       '研修の申し込み', '件名は非表示です', '経費の精算'].forEach(function (label) { addTask(label); });
      function addTask(label, parent) {
        var i = demoTasks.length;
        var isMail = !!parent || i % 2 === 1;
        demoTasks.push({id:'todo-' + i, parent:parent, title:label, due:'期限なし', role:'mine', owner:'自分',
          todo:true, isMail:isMail, masked:label === '件名は非表示です', flagSource:{confirmed:'', local:''},
          next:isMail ? 'フラグ付きメール' : 'タスク', status:'Outlook To Do'});
      }
      updateBoard(true);
      overview('all');
    }
    function branches(parent, item) {
      if (!item.children || !item.children.length) { return; }
      var box = fold(parent, '関連する To Do（' + item.children.length + '件）',
        'todos-' + item.projectId + '-' + item.ref);
      box.classList.add('sb-todo-branches');
      item.children.forEach(function (child) {
        var row = button(box, '', function (btn) {
          keepListPosition(btn);
          showItem(child, parent === body ? item : null);
        }, 'sb-w-child sb-todo-leaf');
        row.dataset.row = child.id;
        row.dataset.parent = item.projectId + '-' + item.ref;
        row.replaceChildren();
        put(row, 'small', '', child.next);
        put(row, 'span', '', child.title);
        row.append(icon('chevron'));
      });
    }
    function openFlagSettings(parent) {
      button(parent, 'Outlook の設定を開く', function () { goSettings('outlook'); }, '', 'plug');
    }
    function readOnlyFlag(parent) {
      prompt(parent, '読み取りのみ', 'メールのフラグを外すには「Outlook と画面」で期限フラグを「自分の操作を反映」に変更してください。');
      openFlagSettings(parent);
    }
    function showItem(item, fromParent) {
      if (item.ref) { issueDetail(item); }
      else if (item.todo) {
        var done = item.role === 'done';
        screen(item.isMail ? 'フラグ付きメール' : '仕事の詳細', function () { showItem(item, fromParent); });
        if (fromParent) {
          var back = kit.backButton(function () { issueDetail(fromParent); }, '親の課題に戻る');
          var listBack = body.querySelector('.sb-w-list-back');
          if (listBack) { listBack.remove(); }
          body.prepend(back);
          back.focus();
        }
        put(body, 'small', 'sb-w-tag', 'Outlook To Do' + (item.parent && inScope(item.parent) ? ' / ' + item.parent.project + ' / ' + item.parent.ref : ''));
        put(body, 'h3', '', item.title);
        if (item.masked) {
          note(body, 'この項目は Outlook で確認してください。');
        } else if (!item.isMail) {
          note(body, 'Outlook で作成したタスクです。完了は Outlook で記録してください。');
        } else {
          if (!item.flagSource.error && !readOnly) {
            var message = done ? '完了をボードに記録し、このメールのフラグを外しました。'
              : 'このメールのフラグを外し、完了はボードに記録します。';
            if (item.parent) { message += ' 外部課題とほかのメールは変更しません。'; }
            prompt(body, done ? '完了しました' : 'このメールだけを完了', message);
          }
          flagEditor(body, item.id, item, function () { showItem(item, fromParent); });
        }
        if (!listOrigin && !fromParent) { button(body, '仕事一覧を見る', function () { overview('all'); }, '', 'layers'); }
        button(body, '使い方を見る', guide, '', 'info');
      } else { detail(item.id); }
    }
    function overview(group) {
      var listControls = window.SB.list.controls, pageRows = window.SB.list.page, matchesList = window.SB.list.matches;
      listOrigin = null;
      filter = group;
      screen('仕事一覧', function () { overview(group); });
      var all = list();
      var nested = all.reduce(function (s, item) { return s + (item.children || []).length; }, 0);
      var total = taskState === 'empty' ? 0 : demoTasks.filter(function (t) { return t.role !== 'done'; }).length +
        Array.from(flags.values()).filter(function (f) { return f.confirmed !== null; }).length;
      var info = put(body, 'div', 'sb-todo-summary');
      info.setAttribute('role', 'status');
      put(info, 'strong', '', 'Outlook To Do ' + (taskState === 'error' || taskState === 'loading' ? '—' : total) + '件');
      if (taskState === 'loading') { info.append(' 読み込み中…'); }
      else if (taskState === 'error') {
        info.append(' Outlook に接続できません。Outlook を開いて再取得してください。');
        button(body, '再取得する', function () { taskPreview('ok'); }, '', 'rotate');
      } else if (nested) { info.append(' うち' + nested + '件は外部課題の下に表示します。'); }
      sourceWarnings(body);
      var controls = listControls(body, listState, kit, function (typing) {
        var pos = controls.querySelector('input').selectionStart;
        if (typing !== true) {
          listState.text = listState.kind = projectFilter = serviceFilter = '';
          listState.page = 0; group = 'all';
        }
        overview(group);
        var field = body.querySelector('.sb-list-query');
        field.focus({preventScroll:true});
        if (typing === true) { field.setSelectionRange(pos, pos); }
      }, '仕事一覧');
      window.SB.list.kind(controls, listState, function (value) {
        serviceFilter = systems[value] ? value : '';
        projectFilter = ''; overview(group); body.querySelector('.sb-list-tools select').focus();
      });
      if (projects.length > 1 && latest !== 'none') {
        select(controls, 'プロジェクト', projectOptions(true, serviceFilter), projectFilter, function (value) {
          projectFilter = value;
          listState.page = 0;
          overview(group);
          body.querySelector('.sb-w-field:last-of-type select').focus();
        });
      }
      var items = all.filter(function (t) {
        var parent = t.parent || t;
        return matchesList(t, listState) && (!serviceFilter || (parent.ref && serviceOf(parent) === serviceFilter && inScope(parent))) && matchesProject(t, projectFilter);
      });
      var isAct = group === 'act';
      var related = items.filter(function (t) { return t.children && t.children.length && t.role !== 'mine'; });
      var choices = put(body, 'div', 'sb-w-choices');
      var keys = ['all', 'mine', 'wait', 'review', 'watch', 'later', 'done'];
      if (isAct) { keys.unshift('act'); }
      keys.forEach(function (key) {
        if ((key === 'done' || key === 'later') && key !== filter && !count(items, key)) { return; }
        var b = counter(choices, key, key === 'all' ? 'すべて' : key === 'act' ? 'ACT' : roles[key], items);
        if (key === 'act') { b.querySelector('b').textContent = count(items, 'mine') + count(items, 'review'); }
        b.setAttribute('aria-pressed', String(group === key));
      });
      if (latest !== 'ok') { blocked(); }
      var guideText = {
        mine:'自分で進める個人タスクと、自分が担当する外部課題です。',
        all:'自分が関わる仕事です。他の人の案件も探すときは、画面上部の全体検索を使います。',
        act:'自分で進める仕事と、自分への確認依頼です。',
        wait:'相手の回答を待っている仕事です。次に確認する日時を表示します。',
        review:'自分に確認が求められています。確認済みにしても外部課題は閉じません。',
        watch:'担当を引き渡した仕事など、進捗だけを確認する課題です。',
        later:'仕分けを保留したメールです。',
        done:'完了した仕事です。メールの完了は詳細から取り消せます。'
      };
      if (group === 'mine' && related.length) {
        note(body, '自分の To Do が残る課題も表示します。他の人が担当する課題は担当件数に含みません。');
      } else { note(body, guideText[group]); }
      var visibleRows = items.filter(function (item) {
        return includeRow(item, group);
      }).sort(function (a, b) {
        return keys.indexOf(a.role) - keys.indexOf(b.role) || Number(!!a.todo) - Number(!!b.todo);
      });
      var pageItems = pageRows(body, listState, visibleRows, kit, function () { overview(group); }, '仕事一覧');
      var rows = put(body, 'div', 'sb-w-rows');
      pageItems.forEach(function (item) {
        var row = overviewRow(rows, item, function (trigger) { keepListPosition(trigger); showItem(item); });
        row.dataset.row = item.ref ? item.projectId + '-' + item.ref : item.id;
        if (group === 'mine' && item.role !== 'mine') {
          row.querySelector('.sb-w-next').textContent = '自分の To Do ' + item.children.length + '件';
        }
        branches(rows, item);
      });
      if (!rows.childElementCount) { note(rows, latest === 'none' ? '外部の件数は未確認です。' : '該当する仕事はありません。'); }
      button(body, '使い方を見る', guide, '', 'info');
    }
    function captureWork() {
      if (!resumeWork) { return null; }
      var restore = resumeWork, top = body.scrollTop, target = document.activeElement;
      var nodes = Array.from(body.childNodes), name = heading.textContent;
      return function () {
        if (settingsChanged) { restore(); return; }
        screen(name, restore);
        body.append.apply(body, nodes);
        body.scrollTop = top;
        if (target && target.isConnected) { target.focus({preventScroll:true}); }
      };
    }
    function goSettings(page) {
      settingsReturn = helpOrigin || captureWork() || function () {};
      helpOrigin = null;
      settingsChanged = false;
      dialog.addEventListener('close', function () {
        if (page === 'outlook') { window.SB_OPEN_SETTINGS('connection'); }
        else { kit.openConnections(page); }
        var watch = new MutationObserver(function () {
          if (root.querySelector('.sb-settings')) { return; }
          watch.disconnect();
          var resume = settingsReturn;
          settingsReturn = null;
          if (dialog.isConnected && resume) { resume(); }
          settingsChanged = false;
        });
        watch.observe(root, {childList:true});
      }, {once:true});
      dialog.close();
    }
    function guide() {
      if (dialog.open && resumeWork) { helpOrigin = captureWork(); }
      function returnToWork() {
        var resume = helpOrigin;
        helpOrigin = null;
        if (resume) { resume(); }
      }
      function topic(title) {
        screen(title);
        queueMicrotask(function () {
          var host = body.querySelector('.sb-help');
          if (!host) { return; }
          var nav = host.querySelector('.sb-help-nav');
          if (nav && helpOrigin) { host.prepend(kit.backButton(returnToWork, '仕事に戻る')); }
          if (host.querySelector('.sb-drawer-action.is-primary')) {
            button(host, 'Outlook の設定を開く', function () { goSettings('outlook'); }, '', 'plug');
          }
          // 本体共通の説明に対し、承認待ちの見本の名称だけを合わせる。
          var nodes = document.createTreeWalker(host, NodeFilter.SHOW_TEXT), text;
          while ((text = nodes.nextNode())) {
            text.data = text.data.replaceAll('自分の仕事', '仕事一覧')
              .replaceAll('「自分の作業」', '「自分が担当」')
              .replace('個人タスクの「期限と完了」を開きます。', '個人タスクか関連する To Do のメールを開きます。');
          }
        });
      }
      window.SB_HELP(kit, body, topic, examples, goSettings, helpOrigin ? returnToWork : null);
    }
    function examples() {
      screen('操作の見本');
      body.append(kit.backButton(guide, '総合ヘルプに戻る'));
      note(body, '通常の見本です。行を選ぶと、ボードと同じ仕事が開きます。実際の登録や送信は行いません。');
      var rows = put(body, 'div', 'sb-w-rows');
      function path(symbol, title, caption, run) {
        var b = button(rows, title, run, 'sb-w-path', symbol);
        put(b.querySelector('span'), 'small', '', caption);
        b.append(icon('chevron'));
      }
      path('bolt', '自分が担当を続ける', 'TODAY の個人タスクから、個人の仕事をチームで共有します。',
        function () { detail('mail:thread:007'); });
      path('users', 'ほかの人に引き渡す', 'ACT の3件目から担当を引き継ぎ、WAIT で回答を追います。',
        function () { detail('mail:thread:003'); });
      path('ticket', '既存の仕事に結び付ける', '候補の担当を確認して、取り消した紐づけをやり直します。',
        function () { detail('mail:thread:002'); });
      path('layers', '担当の仕事を見渡す', '通知のない担当課題と、自分への確認依頼を見分けます。',
        function () { overview('all'); });
      path('ticket', '会話の関連案件を確認する', 'メールに登場する2つの番号から、関連する課題を確認します。', relatedPreview);
      if (!configured) { select(body, '新規登録の見本', systems, provider, function (value) { provider = value; }); }
      select(body, '外部課題の取得状態', { ok: '最新', stale: '取得失敗', none: '未取得' }, latest, function (value) {
        latest = linked ? value : 'none'; updateBoard(); overview('all');
      });
      select(body, '次の Outlook 反映の見本', { ok: '成功', failed: '反映失敗', unknown: '結果不明', conflict: 'Outlook で変更済み' },
        outcome, function (value) { outcome = value; });
      var demoId = 'mail:thread:007', demo = personal.get(demoId);
      if (demo && demo.role === 'mine' && !flags.get(demoId).error && !record(demoId).pending) {
        button(body, 'Outlook 側で期限を変えた例を見る', function () {
          var f = flags.get(demoId);
          f.confirmed = f.confirmed === '2026-11-12' ? '2026-11-16' : '2026-11-12';
          reflect(demoId, f.confirmed, false);
        }, '', 'calendar');
      }
      var reset = fold(body, '見本を最初に戻す', 'reset');
      note(reset, 'この見本で付けた紐づけと確認予定をすべて取り消します。');
      button(reset, '仕事の見本をリセット', function () {
        drafts.clear(); searches.clear(); shareChoices.clear();
        helpOrigin = null;
        var withTasks = demoTasks.length > 0;
        seed(); latest = linked ? 'ok' : 'none'; filter = 'all'; projectFilter = serviceFilter = '';
        if (withTasks) { taskPreview('ok'); }
        refreshToday(true); examples();
      });
    }
    function advice(item) {
      var dl = put(body, 'dl', 'sb-w-facts');
      function field(k, v) { put(dl, 'dt', '', k); put(dl, 'dd', '', v); }
      field('担当', item.owner);
      field('期限', item.due);
      field('状態', item.status);
      if (item.checkAt && item.role === 'wait') { field('自分の確認', item.checkAt); }
      prompt(body, roles[item.role], item.next, item.role);
    }
    function commitChange(item, role, next) {
      issues.forEach(function (i) { i.changed = false; });
      item.changed = true;
      item.role = role;
      item.next = next;
      updateBoard();
    }
    function mailRoute(parent, t, back, linkedMail) {
      var row = put(parent, 'div', 'sb-mail-route');
      var show = function () { detail(t.id, back); };
      if (linkedMail) { button(row, t.subject, show, '', 'mail'); }
      else {
        put(row, 'strong', '', t.subject);
        button(row, 'メール本文を見る', show, '', 'mail');
      }
      var key = t.category.toUpperCase();
      button(row, key + ' で見る', function () {
        if (!window.SB.revealThread(t.id)) {
          note(row, 'メールを表示できません。期間と非表示の設定を確認してください。');
          return;
        }
        opener = window.SB.threadNode(t.id).querySelector('summary');
        dialog.close();
      }, '', 'layers');
    }
    function origins(item, back) {
      var system = item.ref.startsWith('GITLAB-') ? 'GitLab' : 'Redmine';
      button(body, system + ' で履歴を見る', function (trigger) {
        var status = body.querySelector('.sb-w-history');
        if (!status) {
          status = el('p', 'sb-w-note sb-w-history');
          status.setAttribute('role', 'status');
          trigger.after(status);
        }
        status.textContent = '見本のため外部画面は開きません。チームのコメントは ' + system + ' のチケットで確認します。';
      }, '', 'external');
      var candidates = [];
      threads.forEach(function (t, id) {
        if (t.hidden || item.origins.has(id)) { return; }
        var r = records.get(id);
        if ((t.ticket_refs || []).includes(item.ref) || (r && r.related && r.related.refs.has(item.ref))) {
          candidates.push(t);
        }
      });
      if (item.origins.size) {
        var box = fold(body, '自分の関連メール（' + item.origins.size + '件）', 'origins');
        note(box, 'この端末で結び付けた Outlook のメールです。紐づけても ' + system + ' へは送信されません。');
        item.origins.forEach(function (id) { mailRoute(box, threads.get(id), back, true); });
      } else {
        note(body, 'メール未紐づけ · ' + system + ' から取得した課題です。');
      }
      if (candidates.length) {
        var group = put(body, 'section', 'sb-w-actions');
        put(group, 'h4', '', '番号が一致したメール（未紐づけ）');
        note(group, '同じ番号でも別の案件の場合があります。内容を確認してください。');
        candidates.forEach(function (t) { mailRoute(group, t, back, false); });
      }
    }
    function issueDetail(item, mailId, returnPath) {
      function reload() { issueDetail(item, mailId, returnPath); }
      if (!inScope(item)) { overview('all'); return; }
      screen('仕事の詳細', reload);
      if (mailId || returnPath) {
        var fromList = body.querySelector('.sb-w-list-back');
        if (fromList) { fromList.remove(); }
        var previous = kit.backButton(returnPath || function () { detail(mailId); },
          returnPath ? '検索結果に戻る' : record(mailId).related ? '関連案件に戻る' : 'メールに戻る');
        body.append(previous);
        previous.focus({preventScroll:true});
      }
      var name = put(body, 'div', 'sb-w-name');
      put(name, 'small', '', item.project + ' / ' + item.ref);
      put(name, 'h3', '', item.title);
      if (latest === 'none') { blocked(); return; }
      advice(item);
      if (blocked()) { return; }
      if (scopeFor(item).stale) { sourceWarnings(body); origins(item, reload); return; }
      if (item.replyId) { replyActions(body, item, reload, '課題に戻る'); }
      var follow = put(body, 'div', 'sb-w-follow');
      function schedule(label) {
        var toggle = button(follow, label, function () { reminder(item, follow, toggle, reload); },
          item.role === 'wait' ? '' : 'is-primary', 'clock');
        toggle.setAttribute('aria-expanded', 'false');
      }
      if (item.role === 'watch' && item.handoff) {
        note(body, '引き渡しを確認しました。相手の回答を追う場合だけ、自分の確認予定を残せます。');
        schedule('確認予定を決める');
        body.append(kit.backButton(function () { overview('all'); }, '追跡せずに一覧へ戻る'));
      } else if (item.role === 'wait') {
        schedule('確認予定を変更');
        button(follow, '回答の追跡をやめる', function () {
          item.checkAt = '';
          commitChange(item, 'watch', '必要なときに進捗を確認する');
          reload();
        }, '', 'close');
        button(body, '回答が届いた例を見る', function () {
          item.replyId = item.origins.values().next().value;
          commitChange(item, 'review', '届いた回答をチケットの記録と照合する');
          reload();
        }, '', 'mail');
      } else if (item.role === 'review') {
        main(body, '確認済みにする', function () {
          commitChange(item, 'watch', '自分の確認は終わりました。外部の担当は変わりません。');
          item.handoff = false;
          reload();
        }, 'done');
        note(body, '確認の印は自分だけに表示します。外部の課題は完了にしません。');
      } else if (item.role === 'watch') {
        schedule('回答待ちとして追う');
      }
      branches(body, item);
      var key = item.role === 'wait' ? 'wait' : 'act';
      var lane = root.querySelector('.sb-col-' + key + ' .sb-w-shortcut');
      if (item.origins.size && lane && lane.dataset.workKey === item.key) {
        button(body, key.toUpperCase() + ' の仕事欄に移動する', function () {
          opener = lane;
          dialog.close();
          opener.scrollIntoView({block:'center'});
        }, '', 'layers');
      }
      origins(item, reload);
      var example = fold(body, '外部の状態変化を試す', 'external');
      note(example, '外部で変更した結果を次の取得で受け取る見本です。');
      var done = item.role === 'done';
      button(example, done ? '再開した例を見る' : '完了した例を見る', function () {
        if (done) {
          item.status = '再開';
          commitChange(item, item.previous.role, item.previous.next);
        } else {
          item.previous = { role: item.role, next: item.next };
          item.status = '完了';
          commitChange(item, 'done', '外部で完了を確認しました。');
        }
        reload();
      });
      if (!listOrigin) { button(body, '仕事一覧を見る', function () { overview('all'); }, '', 'layers'); }
      button(body, '使い方を見る', guide, '', 'info');
    }
    function reminder(item, host, toggle, reload) {
      var form = put(host, 'div', 'sb-w-reminder');
      toggle.hidden = true;
      toggle.setAttribute('aria-expanded', 'true');
      note(form, '自分の確認日時だけを変えます。相手の期限と Outlook の予定は変わりません。');
      var choices = { '11/11 15:00': '今日 15:00', '11/11 17:00': '今日 17:00', '11/12 09:00': '明日 09:00' };
      var at = select(form, '自分が進捗を確認する時刻', choices, item.checkAt || '11/11 15:00');
      main(form, '確認予定を保存', function () {
        item.checkAt = at.value;
        commitChange(item, 'wait', at.value + ' に' + item.owner + 'へ進捗を確認する');
        reload();
      }, 'clock');
      form.append(kit.backButton(function () {
        form.remove();
        toggle.hidden = false;
        toggle.setAttribute('aria-expanded', 'false');
        toggle.focus();
      }, '変更をやめる'));
      at.focus();
    }

    function mailFor(id) {
      var mail = kit.mailFromThread(threads.get(id));
      mail.status = record(id).status;
      return mail;
    }
    // null は未設定、空文字は日付なしのフラグ。メールの推定期限とは分ける。
    function flagText(value) {
      return value === null ? 'フラグなし' : value === '' ? '期限なし' : date({ due: value });
    }
    function projectMail(t) {
      var flag = flags.get(t.id);
      if (!flag || flag.local === null) { return t; }
      return Object.assign({}, t, { due: flag.local, due_source: flag.error ? 'manual' : 'outlook', due_basis: null });
    }
    function reflect(id, state, done, leaf, reopen) {
      var f = leaf ? leaf.flagSource : flags.get(id), item = leaf || personal.get(id);
      // 端末の記録は、反映に失敗しても残す。
      f.local = state;
      item.role = done ? 'done' : 'mine';
      if (leaf) {
        f.closedFromIssue = done;
        item.due = done ? '—' : date({due:state});
        item.next = f.error ? 'Outlook への反映を確認する' : 'フラグ付きメール';
        var before = records.get(id) && records.get(id).before;
        if (before) { before.role = item.role; }
        updateBoard(true);
        reopen();
        return;
      }
      item.status = done ? '完了' : '個人タスク';
      item.due = done ? '—' : date(projectMail(threads.get(id)));
      item.next = f.error ? 'Outlook への反映を確認する' : done ? '完了しました' : '内容を確かめて対応する';
      refreshToday(true);
      detail(id);
    }
    var pendingFlags = new Set();
    function deferComplete(f, item, trigger, apply) {
      if (pendingFlags.has(f)) { return; }
      pendingFlags.add(f);
      trigger.disabled = true;
      trigger.replaceChildren(el('span', 'sb-busy-spin'), el('span', '', 'Outlook に反映中…'));
      window.SB.flagToast('Outlook に反映中 ' + pendingFlags.size + '件。ほかの作業を続けられます。');
      function finish() {
        pendingFlags.delete(f);
        if (dialog.open && trigger.isConnected) { apply(null, true); }
        else {
          f.before = f.confirmed;
          f.confirmed = f.local = null;
          item.role = 'done';
          item.status = '完了';
          item.next = '完了しました';
          item.due = '—';
          updateBoard(true);
          if (dialog.open && heading.textContent === '仕事一覧') { overview(filter); }
        }
        window.SB.flagToast(f.error ? '未反映 1件。仕事一覧で確認してください。' : 'Outlook に1件反映しました。', !!f.error);
      }
      if (new URLSearchParams(location.search).get('panel') === 'flag-progress') { setTimeout(finish, 3000); }
      else { finish(); }
    }
    function flagEditor(parent, id, leaf, reopen, openPanel) {
      var f = leaf ? leaf.flagSource : flags.get(id), done = (leaf || personal.get(id)).role === 'done';
      if (pendingFlags.has(f)) { note(parent, 'Outlook に反映中…'); return; }
      function applyFlag(value, complete) {
        if (complete && !done) { f.before = f.confirmed; }
        f.error = outcome === 'ok' ? '' : outcome;
        if (f.error === 'conflict') { f.confirmed = value === '2026-11-12' ? '2026-11-13' : '2026-11-12'; }
        if (!f.error) { f.confirmed = value; }
        outcome = 'ok';
        reflect(id, value, complete, leaf, reopen);
      }
      var confirmed = 'Outlook · ' + flagText(f.confirmed);
      if (f.error) {
        var unknown = f.error === 'unknown';
        var why = unknown ? '応答がありません。再送の前にフラグを確認してください。'
          : f.error === 'conflict' ? 'Outlook で変更されました。どちらを使うか選んでください。'
          : '反映できませんでした。接続を確認して、もう一度お試しください。';
        var box = prompt(parent, unknown ? '反映結果が不明です' : 'Outlook に未反映です', why, 'wait');
        box.setAttribute('role', 'status');
        note(box, 'ボード · ' + (done ? '完了（フラグなし）' : flagText(f.local)));
        note(box, (unknown ? '前回の確認値 · ' : '') + confirmed);
        if (unknown) {
          button(box, 'Outlook の状態を再確認する', function () {
            f.error = f.confirmed === f.local ? '' : 'failed';
            reflect(id, f.local, done, leaf, reopen);
          }, '', 'rotate');
        } else if (readOnly) {
          note(box, '読み取りのみです。変更は保留しています。');
          openFlagSettings(box);
        } else {
          button(box, 'ボードの内容を反映する', function () { applyFlag(f.local, done); }, '', 'check');
          button(box, 'Outlook の状態に戻す', function () {
            f.error = '';
            reflect(id, f.confirmed, f.confirmed === null && !!f.undoing, leaf, reopen);
          }, '', 'rotate');
        }
        return;
      }
      if (readOnly) {
        readOnlyFlag(parent);
        return;
      }
      var flagBox = put(parent, 'div', 'sb-w-flag');
      var panel = fold(flagBox, confirmed + (done ? ' · 完了しました' : ' · 期限と完了'), 'flag-' + id);
      panel.open = done || !!openPanel;
      note(panel, '元のメール1通に反映する見本です。実際のメールやチケットは変更しません。');
      if (done) {
        note(panel, '取り消すと、完了前の状態（' + flagText(f.before) + '）に戻ります。');
        button(panel, '完了を取り消す', function () {
          f.undoing = true;
          applyFlag(f.before, false);
        }, '', 'rotate');
        return;
      }
      var duePending = false;
      function saveDue(trigger) {
        if (duePending) { return; }
        duePending = true;
        panel.setAttribute('aria-busy', 'true');
        dateInput.disabled = true;
        set.disabled = true;
        trigger.disabled = true;
        trigger.replaceChildren(el('span', 'sb-busy-spin'), el('span', '', 'Outlook に反映中…'));
        window.SB.flagToast('Outlook に反映中 1件。ほかの作業を続けられます。');
        function finish() {
          duePending = false;
          panel.removeAttribute('aria-busy');
          if (dialog.open && trigger.isConnected) {
            f.undoing = false;
            applyFlag(dateInput.value, false);
          } else {
            f.local = dateInput.value;
            f.error = outcome === 'ok' ? '' : outcome;
            if (!f.error) { f.confirmed = dateInput.value; }
            outcome = 'ok';
            updateBoard(true);
            refreshToday(true);
          }
          window.SB.flagToast(f.error ? '未反映 1件。仕事一覧で確認してください。' : 'Outlook に1件反映しました。', !!f.error);
        }
        if (new URLSearchParams(location.search).get('panel') === 'flag-progress') {
          setTimeout(finish, 3000);
        } else {
          finish();
        }
      }
      var row = put(panel, 'div', 'sb-w-due-row');
      var field = put(row, 'label', 'sb-w-field', '期限');
      var dateInput = put(field, 'input');
      dateInput.type = 'date';
      dateInput.value = f.confirmed || '';
      var set = button(row, 'Outlook に期限を設定する', function (trigger) {
        saveDue(trigger);
      }, '', 'calendar');
      set.title = 'Outlook に期限を設定する';
      set.setAttribute('aria-label', 'Outlook に期限を設定する');
      set.disabled = true;
      dateInput.addEventListener('input', function () {
        set.disabled = !dateInput.value || dateInput.value === f.confirmed || !dateInput.validity.valid;
      });
      button(flagBox, f.confirmed !== null ? '完了してフラグを外す' : '完了する', function (trigger) {
        f.undoing = false;
        deferComplete(f, leaf || personal.get(id), trigger, applyFlag);
      }, '', 'done');
    }

    // 受信した内容の追記案。メールの返信文は作らない。
    function canComment(job) {
      var links = records.get(job.replyId), cfg = scopeFor(job);
      return job.role !== 'done' && latest === 'ok' && inScope(job) &&
        (!configured || (!cfg.stale && cfg.comments.includes(job.projectId))) &&
        links && links.keys && links.keys.length === 1 && links.keys[0] === job.key && job.origins.has(job.replyId) &&
        !links.related;
    }
    function replyActions(parent, job, back, backText) {
      var compare = parent.querySelector('button');
      if (compare) { compare.classList.remove('sb-related-main'); }
      if (job.comment_status || !canComment(job)) {
        if (!job.comment_status && inScope(job) && configured && !scopeFor(job).comments.includes(job.projectId)) {
          note(parent, systems[serviceOf(job)] + ' の「' + job.project + '」は読み取りのみです。');
          button(parent, '連携設定を開く', function () { goSettings(serviceOf(job)); }, '', 'plug');
        }
        if (!compare) { note(parent, job.comment_status === 'posted' ? 'この回答はコメントに追加しました。' :
          job.comment_status === 'unknown' ? '投稿結果を確認できません。外部の履歴を確認してください。' : '外部で履歴を確認してください。'); }
        return;
      }
      var draft = drafts.get(job.key);
      var open = button(parent, draft ? 'コメント案を開く' : 'コメント案を作る', function () {
        replyExample(job, back, 'draft', backText);
      }, compare ? 'is-primary' : '', 'pencil');
      if (compare) { compare.before(open); }
    }
    function replyExample(job, back, stage, backText, sample) {
      var existing = drafts.get(job.key);
      var mode = sample || (existing && existing.mode) || 'ok';
      var original = '検収は11月16日で確定です。前日の15時までに試験結果の一覧を送ってください。よろしくお願いします。';
      var history = mode === 'same' ? original :
        mode === 'similar' ? '11月16日に検収することが決まりました。' : '検収日程の回答を待っています。';
      var addition = '試験結果の一覧は検収前日の15時までに送付が必要。';
      function attribution() {
        return 'メールで受領｜送信者：設計担当' + (draft.includeAddress ? ' <design@example.invalid>' : '') + '｜受信：11/11 10:15';
      }
      var draft = existing || {mode:mode, includeAddress:true, text:mode === 'offline' ? original :
        (mode === 'similar' ? '' : '検収日は11月16日に確定。') + addition};
      function resume() {
        if (!inScope(job)) { drafts.delete(job.key); overview('all'); return; }
        if (!canComment(job)) { back(); return; }
        replyExample(job, back, 'draft', backText);
      }
      screen(stage === 'compare' ? '回答と履歴の比較' : '受信した回答をチケットに記録', resume);
      var nav = put(body, 'div', 'sb-w-nav');
      var exit = kit.backButton(back, backText);
      nav.append(exit);
      var name = put(body, 'div', 'sb-w-name');
      put(name, 'small', '', job.project + ' / ' + job.ref);
      put(name, 'h3', '', job.title);
      var open = kit.action('外部で履歴を見る', '', 'external', function () {
        kit.toast('見本では実際の履歴を開きません。');
      });
      if (stage === 'compare') {
        window.SB.ticketComparison(body, original, Object.assign({}, job, {notes:[history]}), open);
        if (canComment(job) && !job.comment_status) {
          main(body, existing ? 'コメント案を開く' : 'コメント案を作る', resume, 'pencil');
        }
        return;
      }
      if (!canComment(job) || job.comment_status) { back(); return; }
      var state = put(nav, 'strong', 'sb-w-state');
      state.setAttribute('role', 'status');
      var sourceBox = put(body, 'section', 'sb-w-original');
      put(sourceBox, 'b', '', 'メールの回答 · 設計担当から 11/11 10:15 に受信');
      put(sourceBox, 'p', '', original);
      var near = mode === 'similar', same = mode === 'same';
      var check;
      if (same || near) {
        var match = prompt(body, same ? '同じ文面を記録済み' : 'チケットに直接入力されたコメント', '11/11 10:00　' + history, 'wait');
        if (same) {
          state.textContent = '重複のため停止';
          note(match, 'すでに記録されているため追加しません。');
          match.append(open);
        } else {
          note(match, '検収日は記録済みです。試験結果の送付依頼だけを追記します。');
          check = el('input');
          check.type = 'checkbox';
          check.checked = !!draft.checked;
          check.onchange = function () { draft.checked = check.checked; validate(); };
        }
      } else {
        var summary = fold(body, '履歴を照合済み · 重複候補なし', 'checked-history');
        note(summary, '受信前後72時間と直近の履歴を確認しました。');
        note(summary, '11/11 10:00　' + history);
        summary.append(open);
      }
      var editor = put(body, 'div', 'sb-w-editor');
      var footer = put(body, 'div', 'sb-w-submit');
      var input, review, hint;
      function validate() {
        var value = input.value.trim();
        var sameText = value.replace(/\s/g, '') === history.replace(/\s/g, '');
        hint.textContent = sameText ? '同じ文面が履歴にあります。重複を避けるため追加できません。' :
          /[@＠]|^\s*[/／]/m.test(value) ? 'メンションや行頭のコマンドを取り除いてください。' : '';
        hint.hidden = !hint.textContent;
        review.disabled = !value || !!hint.textContent || !!(check && !check.checked);
      }
      function edit() {
        state.textContent = '編集中 · 未投稿';
        editor.replaceChildren();
        footer.replaceChildren();
        if (check) { check.disabled = false; }
        var label = put(editor, 'label', 'sb-w-comment-label', mode === 'offline' ? '追記案 · 原文' : '未記録の内容 · AI による追記案');
        var header = put(label, 'span', 'sb-w-attribution', attribution());
        input = put(label, 'textarea', 'sb-w-reply');
        input.value = draft.text;
        input.maxLength = 1000;
        input.setAttribute('aria-describedby', 'sb-reply-warning sb-reply-hint');
        hint = note(editor, '');
        hint.id = 'sb-reply-hint';
        hint.setAttribute('role', 'alert');
        var address = put(editor, 'label', 'sb-w-confirm');
        var include = put(address, 'input');
        include.type = 'checkbox';
        include.checked = !!draft.includeAddress;
        address.append('送信者のメールアドレスを載せる');
        var caution = note(editor, 'この課題を閲覧できる全員にアドレスが表示されます。');
        caution.hidden = !include.checked;
        include.onchange = function () {
          draft.includeAddress = include.checked;
          draft.dirty = true;
          header.textContent = attribution();
          caution.hidden = !include.checked;
        };
        note(editor, mode === 'offline' ? 'AI を利用できないため原文を表示しています。共有しない情報を除いてください。' :
          'この課題にコメントを1件追加します。メールは送信しません。').id = 'sb-reply-warning';
        if (check) { put(editor, 'label', 'sb-w-confirm').append(check, '未記録の内容だけが含まれています'); }
        input.oninput = function () {
          draft.text = input.value;
          draft.dirty = true;
          if (check) { check.checked = draft.checked = false; }
          validate();
        };
        review = main(footer, '投稿内容を確認する', finalReview, 'check');
        validate();
      }
      function finalReview() {
        validate();
        if (review.disabled) { return; }
        var approved = draft.text.trim();
        if (check) { check.disabled = true; }
        editor.replaceChildren();
        footer.replaceChildren();
        state.textContent = '最終確認 · 未投稿';
        prompt(editor, '投稿するコメント', attribution() + '\n\n' + approved).classList.add('sb-w-final');
        note(footer, job.project + ' / ' + job.ref + ' に通常のコメントを1件追加する見本です。');
        var send = main(footer, 'この内容で投稿する', function () {
          if (send.disabled || !canComment(job) || job.comment_status || approved !== draft.text.trim()) { return; }
          send.disabled = revise.disabled = exit.disabled = close.disabled = true;
          demo.querySelector('select').disabled = true;
          state.textContent = '履歴を再確認中';
          dialog.setAttribute('aria-busy', 'true');
          setTimeout(function () {
            dialog.removeAttribute('aria-busy');
            close.disabled = false;
            exit.disabled = false;
            demo.querySelector('select').disabled = false;
            if (!send.isConnected || !dialog.open) { return; }
            footer.replaceChildren();
            var failed = mode === 'conflict' || !canComment(job);
            var unknown = mode === 'unknown';
            if (!failed) {
              job.comment_status = unknown ? 'unknown' : 'posted';
              drafts.delete(job.key);
            }
            state.textContent = failed ? '未投稿' : unknown ? '結果不明' : '投稿済み';
            var result = prompt(footer, failed ? '履歴が変わったため投稿しませんでした' :
              unknown ? '投稿結果を確認できません' : 'コメントを追加しました',
              failed ? '最新の履歴と案をもう一度確認してください。' :
              unknown ? '再送せず、外部の履歴を確認してください。' : '見本のため実際の投稿はありません。', failed || unknown ? 'wait' : 'mine');
            result.setAttribute('role', 'status');
            footer.append(open);
            if (failed) {
              button(footer, '最新の履歴と照合する', function () {
                draft.mode = 'similar'; draft.checked = false;
                if (!draft.dirty) { draft.text = addition; }
                resume();
              }, '', 'rotate');
            }
            result.scrollIntoView({block:'nearest'});
          }, 440);
        }, 'check');
        var revise = button(footer, '文面を修正する', function () { edit(); input.focus(); }, '', 'pencil');
        revise.focus({preventScroll:true});
        editor.scrollIntoView({block:'nearest'});
      }
      if (!same) {
        drafts.set(job.key, draft);
        edit();
      } else { editor.remove(); footer.remove(); }
      var notification = fold(body, '送信者への通知を確認する', 'comment-notify');
      note(notification, serviceOf(job) === 'redmine' ?
        'Redmine で送信者のアカウントと閲覧権限を確認し、必要なら投稿前にウォッチャーに追加します。' :
        'GitLab では送信者本人がこの課題を購読できます。通知の設定も確認してください。');
      note(notification, 'この画面では購読者を変更しません。通知の配信は未確認です。');
      var demo = fold(body, '見本の切り替え', 'comment-example');
      select(demo, '確認する場面', {ok:'すべて未記録', same:'すべて記録済み', similar:'一部だけ記録済み', offline:'AI 停止', conflict:'直前に更新', unknown:'通信断'}, mode,
        function (v) {
          drafts.delete(job.key);
          delete job.comment_status;
          replyExample(job, back, 'draft', backText, v);
        });
      note(demo, '見本を変えると案を作り直します。実際のコメントは追加しません。');
      button(body, '使い方を見る', guide, '', 'info');
      exit.focus({preventScroll:true});
    }

    function relatedPreview(example) {
      var job = Array.from(issues.values()).find(function (i) { return i.ref === 'REDMINE-10005'; });
      var id = job.origins.values().next().value;
      if (!id) { overview('all'); return; }
      var seen = new Map();
      var parts = [
        ['今回の回答', '検収日は11月16日で確定です。関連する受入条件は [GITLAB-45] を確認してください。'],
        ['前のメール', '[REDMINE-10005] 検収日の確認'],
        ['引用', '日程は [REDMINE-10005]、受入条件は [gitlab-45] の件です。']
      ];
      if (example === 'many') { parts.push(['前のメール', '関連する検証作業は [REDMINE-10042]、仕様は [REDMINE-10014] を参照してください。']); }
      parts.forEach(function (part) {
        var pattern = /[\[［]((?:REDMINE|GITLAB)-[1-9]\d{0,7})[\]］]/gi;
        for (var match of part[1].matchAll(pattern)) {
          var ref = match[1].toUpperCase();
          if (!seen.has(ref)) { seen.set(ref, part[0]); }
        }
      });
      record(id).related = {refs:seen, parts:parts, fromExamples:typeof example !== 'string' && !!example};
      drafts.delete(job.key);
      detail(id);
    }
    function unlink(id, item) {
      var r = record(id);
      r.keys.forEach(function (k) { drafts.delete(k); });
      issues.get(item.key).origins.delete(id);
      r.keys = r.keys.filter(function (key) { return key !== item.key; });
      r.key = r.keys[0];
      if (!r.key) {
        if (r.before) { personal.set(id, r.before); }
        r.status = !r.before ? 'unprocessed' : r.before.role === 'later' ? 'later' : 'personal';
      }
      updateBoard(); detail(id);
    }
    function relatedCases(parent, id, ctx, conversation) {
      var refs = new Map(conversation.refs);
      var box = put(parent, 'section', 'sb-w-actions sb-w-related');
      put(box, 'h3', '', '会話の関連案件');
      var linkedKeys = new Set(ctx.links.map(function (j) { return j.key; }));
      ctx.links.forEach(function (j) { if (!refs.has(j.ref)) { refs.set(j.ref, '手動で追加'); } });
      var choices = Array.from(issues.values()).filter(function (i) { return refs.has(i.ref) && inScope(i); });
      var status = note(box, '紐づけ済み ' + linkedKeys.size + '件 · 候補 ' + (choices.length - linkedKeys.size) + '件');
      status.setAttribute('role', 'status');
      note(box, '関連する課題をすべて選べます。この端末だけに反映されます。');
      refs.forEach(function (origin, ref) {
        var items = choices.filter(function (i) { return i.ref === ref; });
        var group = put(box, 'section', 'sb-w-case-group');
        put(group, 'strong', 'sb-w-tag', ref + ' · ' + origin);
        if (!items.length || scopeFor(items[0]).stale) {
          note(group, '候補を取得できません。サービスとプロジェクトを確認してください。');
          button(group, '連携設定を開く', function () { goSettings(ref.split('-')[0].toLowerCase()); }, '', 'plug');
          return;
        }
        items.forEach(function (item) {
          var linked = linkedKeys.has(item.key);
          var row = window.SB.ticketCaseRow(item, linked, function () {
            conversation.origin = {top:body.scrollTop, key:item.key, title:true};
            issueDetail(item, id);
          }, function () {
            conversation.origin = {top:body.scrollTop, key:item.key};
            if (linked) { unlink(id, item); } else { link(id, item); }
          });
          group.appendChild(row);
          var title = row.querySelector('.sb-w-case-title'), change = row.querySelector('.sb-w-case-action');
          if (conversation.origin && conversation.origin.key === item.key) {
            var origin = conversation.origin;
            conversation.origin = null;
            window.requestAnimationFrame(function () {
              if (change.isConnected) {
                body.scrollTop = origin.top;
                (origin.title ? title : change).focus({preventScroll:true});
              }
            });
          }
        });
      });
      button(box, '別のチケットを探す', function () { lookup(id, null, 'append'); }, '', 'search');
      var evidence = fold(box, '番号が出てきたメールを見る', 'ref-origin');
      conversation.parts.forEach(function (p) { put(evidence, 'strong', '', p[0]); note(evidence, p[1]); });
      note(box, '複数の番号があるため、コメントの投稿先は決めません。');
    }
    function showRelations(actions, id, ctx) {
      ctx.links = ctx.links.map(function (item) {
        return Object.assign({}, item, {mail_reply:item.replyId === id, state:item.status, dueLabel:item.deadline ? '期限 ' + item.due : item.due});
      });
      ctx.button = function (text, run, symbol) {
        return kit.action(text, '', symbol, function (event) { run(event.currentTarget); });
      };
      ctx.detail = function (item) { issueDetail(issues.get(item.key), id); };
      ctx.preview = function (btn, system) {
        var status = btn.parentElement.querySelector('[role="status"]');
        if (!status) { status = note(btn.parentElement, ''); status.setAttribute('role', 'status'); }
        status.textContent = '見本のため ' + system + ' は開きません。実際の画面では課題の履歴を確認できます。';
      };
      ctx.compare = function (job) {
        replyExample(issues.get(job.key), function () { detail(id); }, 'compare', 'メールに戻る');
      };
      ctx.errorText = availability() + '。最新の課題を取得できません。接続を確認してください。';
      ctx.retry = function () { latest = 'ok'; updateBoard(); detail(id); };
      ctx.find = function (mode, previous) { lookup(id, null, mode, previous); };
      ctx.unlink = function (item) { unlink(id, item); };
      window.SB.ticketPanel(actions, ctx);
      actions.querySelectorAll('.sb-related-card').forEach(function (card, index) {
        var notice = card.querySelector('.sb-related-reply');
        if (notice && ctx.links.length === 1) {
          replyActions(notice, issues.get(ctx.links[index].key), function () { detail(id); }, 'メールに戻る');
        }
      });
    }
    function detail(id, back, openFlag) {
      var r = record(id), mail = mailFor(id);
      if (r.related) { mail.body = mail.excerpt = r.related.parts[0][1]; }
      screen('メールと仕事', function () { detail(id, back); });
      if (back) {
        var listBack = body.querySelector('.sb-w-list-back');
        if (listBack) { listBack.remove(); }
        var prev = kit.backButton(back, '仕事の詳細に戻る');
        body.append(prev);
        prev.focus({preventScroll:true});
      } else if (r.related && !listOrigin) {
        var viaExamples = r.related.fromExamples;
        var exit = kit.backButton(viaExamples ? examples : function () { overview('all'); },
          viaExamples ? '見本の一覧に戻る' : '仕事一覧に戻る');
        body.append(exit);
        exit.focus({preventScroll:true});
      }
      var ctx = relation(id);
      if (ctx.status.kind !== 'none' && !r.pending) {
        mail.reasonLabels = mail.reasonLabels.filter(function (label) { return !label.startsWith('番号 '); });
        mail.hideTriage = true;
      }
      var article = kit.mailDetail(mail);
      article.querySelector('.sb-ticket-mail-foot').remove();
      body.append(article);
      var actions = put(body, 'div', 'sb-w-actions');
      button(body, '使い方を見る', guide, '', 'info');
      if (r.related) { relatedCases(actions, id, ctx, r.related); return; }
      if (r.key && !ctx.links.length) {
        note(actions, '結び付けた課題は表示対象外です。連携設定でサービスとプロジェクトを確認してください。');
        button(actions, '連携設定を開く', function () { goSettings(serviceOf(issues.get(r.key))); }, '', 'plug');
        return;
      }
      if (ctx.links.length) { showRelations(actions, id, ctx); return; }
      if (r.pending) {
        prompt(actions, '番号待ち', r.pending.project + ' で登録した番号と担当を確認するまで、自分の仕事に残ります。', 'wait');
        main(actions, '登録したチケットを確認する', function () { lookup(id); }, 'search');
        button(actions, '登録を見送る', function () {
          if (r.pending.before) { personal.set(id, r.pending.before); }
          else { personal.delete(id); }
          r.status = r.pending.status;
          r.pending = null;
          updateBoard(); detail(id);
        }, '', 'close');
        return;
      }
      if (r.status === 'ignored') {
        note(actions, '対象外にしました。メールはそのまま残ります。');
        main(actions, '仕分けに戻す', function () { records.delete(id); updateBoard(); detail(id); });
        return;
      }
      function makePersonal() { own(id, 'mine'); updateBoard(); detail(id, null, true); }
      function find() { lookup(id); }
      function share() { chooseOwner(id); }
      if (mail.number) {
        if (!linked || !projects.length) { blocked(); return; }
        showRelations(actions, id, ctx);
      } else if (r.status === 'personal') {
        flagEditor(actions, id, null, null, openFlag);
        if (personal.get(id).role === 'done' || flags.get(id).error) { return; }
        main(actions, 'チームで共有', share, 'users');
        button(actions, findLabel, find, '', 'search');
        if (!listOrigin) { button(actions, '仕事一覧を見る', function () { overview('all'); }, '', 'layers'); }
      } else {
        var team = mail.suggest === 'team';
        note(actions, team ? 'チームへの依頼を含むため、先に担当と既存の課題を確認します。' : '自分で進める作業は個人タスクに残せます。');
        main(actions, team ? 'チームで共有' : '個人タスクにする', team ? share : makePersonal, team ? 'users' : 'pin');
        button(actions, team ? '個人タスクにする' : 'チームで共有', team ? makePersonal : share, '', team ? 'pin' : 'users');
        var other = fold(actions, 'ほかの方法', 'other');
        button(other, findLabel, find, '', 'search');
      }
      var tools = put(actions, 'div', 'sb-w-tools');
      if (!personal.has(id)) {
        button(tools, 'あとで見る', function () { own(id, 'later'); updateBoard(); detail(id); }, '', 'clock');
        button(tools, '対象外にする', function () { r.status = 'ignored'; updateBoard(); detail(id); }, '', 'close');
      } else if (r.status === 'later') {
        note(tools, '「あとで見る」に残しました。');
        button(tools, '保留を取り消す', function () { personal.delete(id); records.delete(id); updateBoard(); detail(id); }, '', 'close');
      }
    }
    function chooseOwner(id) {
      var mail = mailFor(id);
      var choice = shareChoices.get(id) || { system:provider, handoff:null, project:'' };
      shareChoices.set(id, choice);
      screen('チームで共有', function () { chooseOwner(id); });
      body.append(kit.backButton(function () { detail(id); }, 'メールに戻る'));
      if (blocked()) { return; }
      var context = put(body, 'div', 'sb-w-origin');
      context.append(icon('mail'), el('span', '', mail.title));
      button(body, findLabel, function () { lookup(id, function () { chooseOwner(id); }); }, '', 'search');
      put(body, 'h3', '', '新しく登録する場合の担当');
      var owners = put(body, 'div', 'sb-w-owners');
      var destination = put(body, 'div', 'sb-w-destination');
      var preview = put(body, 'div', 'sb-w-preview');
      button(body, '使い方を見る', guide, '', 'info');
      function owner(text, handoff) {
        var b = button(owners, text, function () {
          choice.handoff = handoff;
          describe();
        }, 'sb-w-path', handoff ? 'users' : 'bolt');
        b.dataset.owner = handoff ? 'other' : 'self';
      }
      owner('自分が担当を続ける', false);
      owner('ほかの人に引き渡す', true);
      var intent = note(owners, '');
      var available = serviceOptions(false);
      var names = Object.keys(available);
      if (!names.length) {
        note(destination, '登録できる接続先がありません。連携設定で接続を確認してください。');
        button(destination, '連携設定を開く', goSettings, '', 'plug');
        return;
      }
      var service = select(destination, '登録先', available, choice.system, function (value) {
        choice.system = value;
        choice.project = '';
        describe();
      });
      service.id = 'ticket-draft-system';
      var project = select(destination, '登録するプロジェクト', {}, '', function (value) {
        choice.project = value;
        describe();
      });
      project.required = true;
      function destinations() {
        var valid = names.filter(function (k) {
          var allowed = !choice.handoff || !configured || sources[k].scope !== 'assigned';
          service.querySelector('option[value="' + k + '"]').disabled = !allowed;
          return allowed;
        });
        if (!valid.includes(choice.system)) { choice.system = ''; choice.project = ''; }
        if (names.length === 1 && valid.length === 1) { choice.system = valid[0]; }
        service.value = choice.system;
        service.disabled = names.length === 1 || !valid.length;
        var options = targets(choice.system);
        if (options.length === 1) { choice.project = options[0].id; }
        project.replaceChildren();
        Object.entries(projectOptions(false, choice.system)).forEach(function (pair) {
          put(project, 'option', '', pair[1]).value = pair[0];
        });
        project.disabled = !valid.length;
        project.value = valid.length ? choice.project : '';
        return valid;
      }
      function describe() {
        var valid = destinations();
        var selected = targets(choice.system).find(function (p) { return p.id === choice.project; });
        var ready = choice.handoff !== null;
        owners.querySelectorAll('button').forEach(function (b) {
          b.setAttribute('aria-pressed', String(ready && b.dataset.owner === (choice.handoff ? 'other' : 'self')));
        });
        intent.textContent = !ready ? '担当と登録先を選ぶと、外部に渡す内容を確認できます。' :
          choice.handoff ? '相手の担当を確認するまで自分の仕事に残ります。' :
          '登録後は同じ仕事にチームの期限と番号を表示します。';
        preview.replaceChildren();
        if (valid.length !== names.length) {
          var excluded = names.filter(function (k) { return !valid.includes(k); });
          note(preview, excluded.map(function (k) { return systems[k]; }).join('・') + ' は「自分の担当のみ」のため引き渡せません。');
          button(preview, '連携設定を開く', function () { goSettings(excluded[0]); }, '', 'plug');
        }
        if (!valid.length || !choice.system) { return; }
        if (!ready || !selected) {
          main(preview, systems[choice.system] + ' の新規作成画面を開く', function () {}, 'external').disabled = true;
          return;
        }
        var owner = choice.handoff ? '運用担当' : '自分';
        var values = { project:selected.name, assignee:owner, due:threads.get(id).due || '2026-11-12',
          tracker:'タスク', priority:'通常', labels:'確認', related:['元メール 1件'] };
        var panel = kit.proposal(mail, choice.system, {create:values}, {
          embedded:true, toast:kit.toast,
          onOpened:function () {
            var r = record(id);
            var before = personal.get(id), status = r.status;
            own(id, 'mine');
            var ref = choice.system.toUpperCase() + '-' + nextNumber++;
            r.pending = {ref:ref, alternate:configured && sources[choice.system].alternate, projectId:selected.id, project:selected.name, title:mail.title, owner:owner,
              handoff:choice.handoff, due:date(values), deadline:values.due, before:before, status:status};
            r.status = 'unlinked';
            personal.get(id).next = systems[choice.system] + ' のチケットを照合する';
            searches.delete(id);
            updateBoard();
            lookup(id);
          }
        });
        var fields = fold(preview, '新規作成画面に渡す内容', 'prefill-' + id);
        var actions = panel.querySelector('.sb-ticket-form-actions');
        note(fields, '実際の内容は登録先で編集します。');
        fields.append(panel);
        note(preview, '見本では外部画面を開かず、登録後の番号と担当の確認に進みます。');
        preview.append(actions);
      }
      describe();
    }
    function link(id, item, previous, returnPath) {
      var r = record(id);
      var pending = r.pending;
      if (!r.key) { r.before = r.pending ? r.pending.before : personal.get(id); }
      personal.delete(id);
      remember(id, item, previous);
      r.pending = null;
      if (pending || previous) { searches.delete(id); }
      shareChoices.delete(id);
      commitChange(item, item.role, item.next);
      if (r.related) { detail(id); return; }
      issueDetail(item, id, !pending && !previous ? returnPath : null);
    }
    function lookup(id, back, mode, previous) {
      var mail = mailFor(id), pending = record(id).pending;
      var last = searches.get(id);
      var searchKey = (pending ? pending.ref : mode || 'lookup') + (previous ? previous.key : '');
      var saved = last && last.key === searchKey ? last : null;
      screen(pending ? '番号と担当の確認' : previous ? '紐づけ先の変更' : 'チケットの検索',
        function () { lookup(id, back, mode, previous); });
      body.append(kit.backButton(back || function () { detail(id); }, back ? '共有に戻る' :
        record(id).related ? '関連案件に戻る' : 'メールに戻る'));
      if (blocked()) { return; }
      var context = put(body, 'div', 'sb-w-origin');
      context.append(icon('mail'), el('span', '', mail.title));
      if (pending && (!inScope(pending) || scopeFor(pending).stale)) {
        note(body, '登録先が表示対象外です。連携設定で対象のプロジェクトを選んでください。');
        button(body, '連携設定を開く', goSettings, '', 'plug');
        return;
      }
      if (pending) {
        prompt(body, '番号待ち · ' + pending.project, '外部で登録した番号と担当を確認します。見本では番号を入力済みです。', 'wait');
      }
      var service = pending ? serviceOf(pending) : saved ? saved.service : '';
      if (configured && !pending && Object.keys(serviceOptions(true)).length > 2) {
        select(body, '検索するサービス', serviceOptions(true), service, function (value) {
          service = value;
          scope.replaceChildren();
          Object.entries(projectOptions(true, service)).forEach(function (pair) { put(scope, 'option', '', pair[1]).value = pair[0]; });
          show();
        });
      }
      var scope = select(body, '検索するプロジェクト', projectOptions(true, service),
        saved ? saved.scope : pending ? pending.projectId : '', show);
      scope.disabled = !!pending;
      var form = put(body, 'form', 'sb-w-lookup');
      var label = put(form, 'label', '', 'チケットの番号または件名');
      label.htmlFor = 'sb-work-query';
      var input = put(form, 'input', 'sb-input');
      input.id = label.htmlFor;
      input.type = 'search';
      var refs = threads.get(id).ticket_refs || [];
      var limitToRefs = mode === 'confirm' && refs.length > 1;
      input.value = saved ? saved.query : pending ? pending.ref : mode === 'append' || previous || limitToRefs ? '' : mail.number || '';
      if (saved) { limitToRefs = saved.limit; }
      if (previous) { note(body, '変更元 ' + previous.project + ' / ' + previous.ref); }
      input.placeholder = '番号または件名';
      input.setAttribute('aria-describedby', 'sb-work-search-note');
      var search = kit.action('探す', '', 'search');
      search.type = 'submit';
      form.append(search);
      note(body, '登録先と担当を確認してください。メールは外部に送信されません。').id = 'sb-work-search-note';
      var results = put(body, 'div', 'sb-w-results');
      results.setAttribute('aria-live', 'polite');
      function show() {
        searches.set(id, {key:searchKey, service:service, scope:scope.value, query:input.value, limit:limitToRefs});
        results.replaceChildren();
        var query = input.value.trim().toUpperCase();
        var candidates = Array.from(issues.values()).filter(inScope);
        if (pending) { candidates.unshift(pending); }
        var rows = candidates.filter(function (it) {
          if ((service && serviceOf(it) !== service) || scopeFor(it).stale) { return false; }
          if (!matchesProject(it, scope.value) || (it.origins && it.origins.has(id))) { return false; }
          if (limitToRefs) { return refs.includes(it.ref); }
          if (!query) { return true; }
          return query === it.ref || it.project.includes(query) || query.replace(/^#/, '') === it.ref.split('-')[1]
            || it.title.toUpperCase().includes(query);
        });
        if (!rows.length) {
          prompt(results, '該当するチケットはありません', '番号か件名を確認して、もう一度探してください。', 'wait');
        }
        rows.forEach(function (item) {
          var card = put(results, 'div', 'sb-w-match');
          put(card, 'small', '', item.project + ' / ' + item.ref);
          put(card, 'b', '', item.title);
          note(card, item.owner + ' · ' + item.due + ' · ' + (item === pending ? '登録後の見本' : item.status));
          if (pending && item !== pending && (item.role === 'done' || (item.owner === '自分') === pending.handoff)) {
            note(card, '登録時の担当か状態が一致しません。登録先で確認して再取得してください。');
            return;
          }
          button(card, previous ? 'このチケットに変更する' : 'このチケットに結び付ける', function () {
            if (item !== pending) {
              link(id, item, previous, function () { lookup(id, back, mode, previous); });
              return;
            }
            var created = issue(item.ref, item.title, item.handoff ? 'watch' : 'mine', item.owner, item.deadline,
              item.handoff ? '引き渡し済み。必要なら回答を追う' : '担当の仕事を進める', item.projectId);
            created.handoff = item.handoff;
            link(id, created);
          }, rows.length === 1 ? 'is-primary' : '', 'ticket');
        });
      }
      input.addEventListener('input', function () { limitToRefs = false; show(); });
      form.addEventListener('submit', function (event) { event.preventDefault(); show(); });
      var footer = put(body, 'div', 'sb-w-lookup-footer');
      if (pending) {
        button(footer, '再取得する', function (btn) {
          btn.disabled = true;
          results.textContent = '登録先を確認しています…';
          setTimeout(function () { if (btn.isConnected) { btn.disabled = false; show(); } }, 350);
        }, '', 'rotate');
        button(footer, '登録を見送る', function () {
          var r = record(id);
          if (pending.before) { personal.set(id, pending.before); } else { personal.delete(id); }
          r.status = pending.status;
          r.pending = null;
          searches.delete(id);
          updateBoard(); detail(id);
        }, '', 'close');
      } else { button(footer, '使い方を見る', guide, '', 'info'); }
      show();
      body.querySelector('.is-back').focus({preventScroll:true});
    }
    return {
      attach: attach, today: today, projectMail: projectMail,
      searchIssues: function () {
        var others = [
          {key:'project-r', ref:'REDMINE-10088', title:'移行手順の承認', project:'基盤移行',
           projectId:'migration', status:'完了', owner:'運用担当'},
          {key:'project-g', ref:'GITLAB-68', title:'移行後の接続確認', project:'運用改善',
           projectId:'operations', status:'進行中', owner:'設計担当'}
        ];
        return Array.from(issues.values()).concat(others).filter(function (item) {
          var cfg = scopeFor(item);
          return linked && targets(serviceOf(item)).some(function (p) { return p.id === item.projectId; })
            && (!cfg || !!cfg.alternate === !!item.alternate);
        }).map(function (item) {
          return {key:item.key, ref:item.ref, project:item.project, title:item.title, state:item.status,
            service:systems[serviceOf(item)], owner:item.owner, job:issues.has(item.key) && !!inScope(item)};
        });
      },
      searchDetail: function (key) { issueDetail(issues.get(key)); },
      taskPreview: taskPreview,
      flagPreview: function () { detail('mail:thread:007'); },
      relatedPreview: relatedPreview,
      sharePreview: function () { chooseOwner('mail:thread:003'); },
      replyPreview: function (example) {
        var job = Array.from(issues.values()).find(function (item) { return item.ref === 'REDMINE-10005'; });
        job.replyId = job.origins.values().next().value;
        commitChange(job, 'review', '届いた回答をチケットの記録と照合する');
        replyExample(job, function () { detail(job.replyId); }, 'draft', 'メールに戻る', example);
      },
      configure: function (services, allowFlag) {
        settingsChanged = !!settingsReturn;
        readOnly = !allowFlag;
        sources = services;
        searches.clear(); shareChoices.clear();
        configured = true;
        var ids = Object.values(sources).flatMap(function (cfg) { return cfg.ids; });
        if (!sources[serviceFilter]) { serviceFilter = ''; }
        if (!ids.includes(projectFilter)) { projectFilter = ''; }
        projects = kit.projects.filter(function (p) { return ids.includes(p.id); });
        provider = Object.keys(serviceOptions(false))[0];
        linked = Object.keys(services).length > 0;
        latest = linked ? 'ok' : 'none';
      },
      dispose: function () {
        observer.disconnect();
        if (dialog.open) { dialog.close(); }
        dialog.remove();
      }
    };
  }
  window.SB_WORK_PREVIEW = start;
})();
