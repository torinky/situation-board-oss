// 予定パネルの表示規則を、ブラウザの外で確かめる。
// 使い方: node tests/js/check_schedule_display.js <sb.js> [<sb.js> ...]
// 画面の関数を window.SB_SCHEDULE から呼ぶ。DOM は最小のスタブだけを与える。

const fs = require('fs');
const path = require('path');
const vm = require('vm');

function element() {
  return {
    style: {},
    dataset: {},
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    setAttribute() {},
    getAttribute() { return null; },
    appendChild() {},
    addEventListener() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    focus() {},
    remove() {},
    getBoundingClientRect() { return { width: 0, height: 0, top: 0, left: 0 }; },
    textContent: '',
    innerHTML: '',
    children: [],
    isConnected: false,
    scrollIntoView() {}
  };
}

function load(file) {
  const source = fs.readFileSync(file, 'utf8');
  const document = {
    readyState: 'loading',
    addEventListener() {},
    getElementById() { return null; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    createElement() { return element(); },
    createTextNode() { return element(); },
    body: element(),
    head: element(),
    documentElement: element(),
    hidden: false,
    visibilityState: 'visible',
    title: ''
  };
  const noop = () => 0;
  const window = {
    document,
    location: { search: '', href: 'http://localhost/', pathname: '/', hash: '' },
    navigator: { userAgent: 'node' },
    addEventListener() {},
    localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
    history: { replaceState() {} },
    scrollTo() {},
    matchMedia() { return { matches: false, addEventListener() {} }; },
    innerWidth: 1200,
    innerHeight: 800,
    open() {}
  };
  const context = {
    window,
    document,
    console,
    setTimeout: noop,
    clearTimeout: noop,
    setInterval: noop,
    clearInterval: noop,
    requestAnimationFrame: noop,
    getComputedStyle() { return {}; },
    navigator: window.navigator,
    location: window.location,
    localStorage: window.localStorage,
    Date,
    Math,
    JSON,
    parseInt,
    parseFloat,
    isNaN,
    Number,
    String,
    Array,
    Object,
    RegExp,
    Error,
    encodeURIComponent,
    decodeURIComponent
  };
  context.globalThis = context;
  vm.createContext(context);
  vm.runInContext(source, context, { filename: path.basename(file) });
  if (!window.SB_SCHEDULE) {
    throw new Error('window.SB_SCHEDULE がありません: ' + file);
  }
  return window.SB_SCHEDULE;
}

function event(subject, start, end, extra) {
  const base = {
    id: start + '|' + subject,
    subject: subject,
    start_at: '2026-11-11T' + start + ':00+09:00',
    end_at: '2026-11-11T' + end + ':00+09:00',
    all_day: false,
    private: false,
    tentative: false,
    show_as: 'busy',
    categories: []
  };
  return Object.assign(base, extra || {});
}

function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }

function run(rules, label) {
  const failures = [];
  let checks = 0;
  function check(name, actual, expected) {
    checks += 1;
    if (!same(actual, expected)) {
      failures.push({ name: name, actual: actual, expected: expected });
    }
  }

  // 1. 数え方。作業場所と空き時間は会議として数えない。終日は数える。
  const day = {
    events: [
      event('D案件 終日', '00:00', '23:59', { all_day: true }),
      event('顧客先で作業', '09:00', '12:00', { show_as: 'working_elsewhere', location: '顧客先' }),
      event('空き', '12:00', '13:00', { show_as: 'free' }),
      event('A案件 定例', '09:30', '10:30'),
      event('B案件 検収', '13:00', '14:00', { tentative: true })
    ]
  };
  check('meetingCount', rules.meetingCount(day), 3);
  check('timed subjects', rules.timed(day).map((e) => e.raw.subject), ['A案件 定例', 'B案件 検収']);
  check('places subjects', rules.places(day).map((e) => e.raw.subject), ['顧客先で作業']);

  // 2. 公開方法。値が無ければ tentative から作り、それも無ければ busy。
  check('showAs explicit', rules.showAs({ show_as: 'out_of_office' }), 'out_of_office');
  check('showAs tentative', rules.showAs({ tentative: true }), 'tentative');
  check('showAs default', rules.showAs({}), 'busy');
  check('showAsLabel busy', rules.showAsLabel({}), '予定あり');
  check('showAsLabel tentative', rules.showAsLabel({ tentative: true }), '仮の予定');
  check('showAsLabel away', rules.showAsLabel({ show_as: 'out_of_office' }), '外出中');
  check('showAsLabel place', rules.showAsLabel({ show_as: 'working_elsewhere' }), '他の場所で作業中');
  check('showAsLabel free', rules.showAsLabel({ show_as: 'free' }), '空き時間');

  // 3. 件名の正規化。番号、括弧書き、大小の違いを落とす。
  check(
    'normSubject',
    rules.normSubject({ subject: 'A案件 定例（第2回） REDMINE-10001' }),
    'a案件 定例'
  );
  check('normSubject empty', rules.normSubject({ subject: '  ' }), null);

  // 4. 重なりの3分類。
  const sameA = event('A案件 定例', '09:30', '10:30');
  const sameB = event('A案件 定例（控え） REDMINE-9', '09:30', '10:30');
  const series = event('A案件 定例', '11:00', '12:00');
  const time = event('別の会議', '09:30', '10:30');
  check('sameEvent', rules.sameEvent(sameA, sameB), true);
  check('sameEvent different time', rules.sameEvent(sameA, series), false);
  check('sameSeries', rules.sameSeries(sameA, series), true);
  check('sameSeries different name', rules.sameSeries(sameA, time), false);
  check('private is never same', rules.sameEvent(sameA, Object.assign({}, sameB, { private: true })), false);
  check('relation same', rules.relationLabel(
    rules.relationOfCluster({ events: [{ raw: sameA }, { raw: sameB }] })
  ), '同じ予定?');
  check('relation series', rules.relationLabel(
    rules.relationOfCluster({ events: [{ raw: sameA }, { raw: series }] })
  ), '同じシリーズ');
  check('relation time', rules.relationLabel(
    rules.relationOfCluster({ events: [{ raw: sameA }, { raw: time }] })
  ), '同時刻');
  check('relationTitle same', rules.relationTitle('same'), '同じ予定の可能性');
  check('relationTitle series', rules.relationTitle('series'), '同じシリーズの予定');
  check('relationTitle time', rules.relationTitle('time'), '同時刻の予定');

  // 5. 数は自分を除く。連鎖した塊でも、直接重なる相手だけを数える。
  const clusters = rules.clusters({
    events: [
      event('A案件 定例', '09:30', '10:30'),
      event('B案件 検収', '10:00', '11:00'),
      event('C案件 週次', '10:30', '11:30')
    ]
  });
  const group = clusters.clusters[0];
  check('cluster size', group.events.length, 3);
  check('direct overlap first', rules.directOverlapCount(group, group.events[0]), 1);
  check('direct overlap middle', rules.directOverlapCount(group, group.events[1]), 2);
  check('direct overlap last', rules.directOverlapCount(group, group.events[2]), 1);
  check('relation of chain', rules.relationOfCluster(group), 'time');

  // 6. 作業場所だけの日は、重なりの組を作らない。
  check('place only clusters', rules.clusters({
    events: [
      event('顧客先で作業', '09:00', '12:00', { show_as: 'working_elsewhere' })
    ]
  }).clusters.length, 0);

  // 7. 分類は予定の categories から先頭の1つを出す。古い形の category も読む。
  check('eventCategory list', rules.eventCategory({ categories: ['顧客', '社内'] }), '顧客');
  check('eventCategory legacy', rules.eventCategory({ category: '顧客' }), '顧客');
  check('eventCategory empty', rules.eventCategory({ categories: [] }), '');
  check('eventCategory skips blanks', rules.eventCategory({ categories: ['', '社内'] }), '社内');

  return { label: label, checks: checks, failures: failures };
}

const files = process.argv.slice(2);
if (!files.length) {
  console.error('sb.js のパスを1つ以上指定する');
  process.exit(2);
}
let failed = 0;
files.forEach((file) => {
  let outcome;
  try {
    outcome = run(load(file), file);
  } catch (error) {
    console.error(JSON.stringify({ label: file, error: String(error && error.message) }));
    process.exit(1);
  }
  if (outcome.failures.length) {
    failed += 1;
    console.error(JSON.stringify(outcome, null, 2));
  } else {
    console.log(JSON.stringify({ label: outcome.label, checks: outcome.checks, ok: true }));
  }
});
process.exit(failed ? 1 : 0);
