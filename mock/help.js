(function () {
  'use strict';
  // 仕事の見本がないデータでも、取得失敗時の調べ方を読めるようにする。
  window.SB_HELP_ONLY = function (kit) {
    var dialog = kit.el('dialog', 'sb-ticket-drawer sb-work');
    dialog.id = 'sb-reference-only';
    dialog.setAttribute('aria-label', '総合ヘルプ');
    var header = kit.el('div', 'sb-ticket-drawer-head');
    var body = kit.el('div', 'sb-ticket-drawer-body');
    header.append(kit.el('h2', '', '総合ヘルプ'), kit.action('閉じる', '', 'close', function () { dialog.close(); }));
    dialog.append(header, body);
    document.body.append(dialog);
    var show = window.SB_DRAWER(dialog);
    dialog.addEventListener('close', function () { dialog.remove(); }, { once: true });
    window.SB_HELP(kit, body, function () { body.replaceChildren(); body.scrollTop = 0; show(); }, null,
      function () { dialog.close(); kit.openConnections(); });
  };
})();
