/* 仕事、メール、部品見本に共通のドロワー。大きさは開いているページだけで保持する。 */
(function () {
  'use strict';

  window.SB_DRAWER = function (dialog, onDismiss) {
    var head = dialog.querySelector('.sb-ticket-drawer-head');
    var close = head.querySelector('button');
    var toggle = document.createElement('button');
    var label = document.createElement('span');
    var grip = document.createElement('div');
    var sheet = window.matchMedia('(max-width: 984px)');
    var drag;
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    var path = document.createElementNS(svg.namespaceURI, 'path');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('class', 'sb-ico');
    svg.setAttribute('aria-hidden', 'true');
    svg.append(path);
    toggle.type = 'button';
    toggle.className = 'sb-btn sb-drawer-action sb-drawer-size';
    toggle.append(svg, label);
    close.before(toggle);
    close.autofocus = true;
    grip.className = 'sb-drawer-grip';
    grip.tabIndex = 0;
    grip.setAttribute('role', 'separator');
    if (!dialog.id) { dialog.id = 'sb-ticket-drawer'; }
    grip.setAttribute('aria-controls', dialog.id);
    dialog.append(grip);

    // 左端は左へ、上端は上へ動かすと広がる。切り替え前の軸の値はそのまま残す。
    function range() {
      if (sheet.matches) {
        return { axis: 'height', min: Math.ceil(innerHeight * 0.60), max: Math.floor(innerHeight * 0.96) };
      }
      var rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
      var cap = Math.floor(innerWidth / 2);
      return { axis: 'width', min: Math.min(cap, Math.round(24 * rem)), max: Math.min(cap, Math.round(52 * rem)) };
    }
    function size(bounds) { return Math.round(dialog.getBoundingClientRect()[bounds.axis]); }
    function limit(n, bounds) { return Math.max(bounds.min, Math.min(n, bounds.max)); }
    function sync() { applySize(range()); }
    function applySize(bounds) {
      var prop = '--sb-drawer-user-' + bounds.axis;
      var value = dialog.style.getPropertyValue(prop);
      var changed = !!value;
      var vertical = sheet.matches;
      var dimension = vertical ? '高さ' : '幅';
      if (drag && bounds.axis !== drag.bounds.axis) { stop(); }
      // つまみの移動中は指定した寸法を使い、書き込み直後のレイアウト計測を避ける。
      var n;
      if (value) {
        n = value === 'max' ? bounds.max : limit(parseInt(value, 10), bounds);
        dialog.style.setProperty('--sb-drawer-' + bounds.axis, n + 'px');
      } else {
        dialog.style.removeProperty('--sb-drawer-' + bounds.axis);
        n = size(bounds);
      }
      grip.setAttribute('aria-valuenow', n);
      var action = changed ? '標準に戻す' : '広げる';
      if (label.textContent === action && grip.getAttribute('aria-valuemax') === String(bounds.max)
          && grip.getAttribute('aria-valuemin') === String(bounds.min)
          && grip.getAttribute('aria-orientation') === (vertical ? 'horizontal' : 'vertical')) { return; }
      grip.setAttribute('aria-label', '詳細の' + dimension + 'を調整する');
      grip.setAttribute('aria-orientation', vertical ? 'horizontal' : 'vertical');
      grip.setAttribute('aria-valuemin', bounds.min);
      grip.setAttribute('aria-valuemax', bounds.max);
      grip.title = 'ドラッグか' + (vertical ? '上下' : '左右') + 'キーで' + dimension + 'を調整する';
      label.textContent = action;
      toggle.title = '詳細の' + dimension + 'を' + label.textContent;
      toggle.setAttribute('aria-label', toggle.title);
      path.setAttribute('d', changed ? 'M3 9h6V3M9 9L3 3m18 12h-6v6m0-6 6 6' :
        'M9 3H3v6M3 3l6 6m6 12h6v-6m0 6-6-6');
    }
    function setSize(bounds, value) {
      var prop = '--sb-drawer-user-' + bounds.axis;
      if (value === null) { dialog.style.removeProperty(prop); }
      else { dialog.style.setProperty(prop, value === 'max' ? value : limit(value, bounds) + 'px'); }
      applySize(bounds);
    }
    toggle.addEventListener('click', function () {
      var bounds = range();
      setSize(bounds, dialog.style.getPropertyValue('--sb-drawer-user-' + bounds.axis) ? null : 'max');
    });
    grip.addEventListener('keydown', function (event) {
      var bounds = range(), n = size(bounds);
      if (event.key === 'Home') { n = bounds.min; }
      else if (event.key === 'End') { n = bounds.max; }
      else if (event.key === (sheet.matches ? 'ArrowUp' : 'ArrowLeft')) { n += 16; }
      else if (event.key === (sheet.matches ? 'ArrowDown' : 'ArrowRight')) { n -= 16; }
      else { return; }
      event.preventDefault();
      event.stopPropagation();
      setSize(bounds, n);
    });
    function position(event) { return sheet.matches ? event.clientY : event.clientX; }
    grip.addEventListener('pointerdown', function (event) {
      if (!event.isPrimary || event.button !== 0 || drag) { return; }
      event.preventDefault();
      grip.setPointerCapture(event.pointerId);
      var bounds = range();
      drag = { id: event.pointerId, start: position(event), size: size(bounds), bounds: bounds };
      dialog.classList.add('is-resizing');
    });
    grip.addEventListener('pointermove', function (event) {
      if (!drag || drag.id !== event.pointerId) { return; }
      setSize(drag.bounds, Math.round(drag.size + drag.start - position(event)));
    });
    function stop() {
      if (drag && grip.hasPointerCapture(drag.id)) { grip.releasePointerCapture(drag.id); }
      drag = null;
      dialog.classList.remove('is-resizing');
    }
    grip.addEventListener('lostpointercapture', stop);
    grip.addEventListener('pointercancel', stop);
    grip.addEventListener('pointerup', stop);
    grip.addEventListener('dblclick', function () { setSize(range(), null); });
    dialog.addEventListener('click', function (event) {
      if (event.target !== dialog) { return; }
      var r = dialog.getBoundingClientRect();
      if (event.clientX < r.left || event.clientY < r.top) {
        if (onDismiss) { onDismiss(); } else { dialog.close(); }
      }
    });
    dialog.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') { event.stopPropagation(); }
    });
    dialog.addEventListener('close', function () {
      if (dialog.open) { return; }
      stop();
      window.removeEventListener('resize', sync);
      if (!document.querySelector('.sb-ticket-drawer[open]')) { document.body.classList.remove('is-ticket-drawer'); }
    });
    return function show() {
      if (dialog.open) { return; }
      document.body.classList.add('is-ticket-drawer');
      dialog.showModal();
      sync();
      window.addEventListener('resize', sync);
      close.focus({ preventScroll: true });
    };
  };
})();
