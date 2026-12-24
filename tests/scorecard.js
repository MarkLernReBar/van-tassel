// The scorecard page against a stand-in database that misbehaves. Needs Playwright, so it isn't part of the ordinary tests:
//   node tests/scorecard.js
const {chromium} = require('playwright'), path = require('path'), assert = require('assert');
const R = path.join(__dirname, '../plugin/');
const M = ['lead', 'calm'].map(key => ({key, what: 'Has shown ' + key})), NOW = '2027-01-14T14:00:00Z';
const kit = (n, o = {}) => ({who: 'mo', name: 'Person ' + n, job: 'Dispatcher', iv: 'Talk', at: '2027-01-13 10:00', utc: '2027-01-13T15:00:00Z', minutes: 45, in: false, musts: M, ask: [], others: [], ...o});
const docs = {'meta/team': {name: 'Acme', team: [{id: 'mo', name: 'Mo Bell'}], off: [['age', '\\btoo old\\b']], never: ''}, 'kits/k1': kit(1), 'kits/k2': kit(2), 'kits/k3': kit(3, {utc: '2027-01-14T14:10:00Z'})};
const claude = seed => {
  const S = window.S = {store: new Map(Object.entries(seed.docs)), subs: [], writes: 0, mode: seed.mode || '', cached: !!seed.cached};
  const snap = p => ({id: p.split('/').pop(), exists: S.store.has(p) && !S.cached, metadata: {fromCache: S.cached}, data: () => S.cached ? undefined : S.store.get(p)});
  const merge = (a, b) => { const o = {...a}; for (const k in b) o[k] = b[k] && typeof b[k] == 'object' && !Array.isArray(b[k]) ? merge(o[k] || {}, b[k]) : b[k]; return o };
  S.fire = () => S.subs.forEach(f => f());
  const write = (p, f) => new Promise((yes, no) => {
    S.writes++;
    if (S.mode == 'hang') return;
    if (S.mode == 'once') { S.mode = ''; return no({code: 'unavailable'}) }
    if (S.mode) return no({code: S.mode});
    setTimeout(() => { S.store.set(p, f()); S.fire(); yes() }, 80);
  });
  const doc = p => ({get: async () => snap(p), set: d => write(p, () => d), update: d => write(p, () => merge(S.store.get(p), d)), onSnapshot: f => { const g = () => f(snap(p)); S.subs.push(g); setTimeout(g, 10) }});
  const all = c => ({onSnapshot: f => { const g = () => f({docs: [...S.store.keys()].filter(k => k.startsWith(c + '/')).map(snap), metadata: {fromCache: false}}); S.subs.push(g); setTimeout(g, 10) }});
  window.claude = {use: async n => ({db: {doc, collection: all}, user: {id: async () => 'u1', me: async () => ({name: 'mo bell'})}})[n] || null};
  if (seed.nostore) Object.defineProperty(window, 'localStorage', {get() { throw Error('blocked') }});
};
(async () => {
  const b = await chromium.launch(), errs = [];
  const open = async (seed = {}) => {
    const p = await (await b.newContext({viewport: {width: 390, height: 844}})).newPage();
    p.on('pageerror', e => errs.push(String(e)));
    await p.clock.install({time: new Date(NOW)});
    await p.route('http://x/**', r => r.fulfill(r.request().url().includes('look.css') ? {path: R + 'scripts/look.css', contentType: 'text/css'} : {path: R + 'app/index.html', contentType: 'text/html'}));
    await p.addInitScript(claude, {docs, ...seed});
    await p.goto('http://x/'); await p.waitForSelector('.li');
    return p;
  };
  const fill = async (p, k = 'k1', note = 'Ask for the plan') => {
    await p.click(`[data-k=${k}]`);
    for (const n of [0, 1]) { await p.locator(`label:has(#s${n}-3)`).click(); await p.fill('#w' + n, 'Sat them down twice about it') }
    await p.locator('label:has(#call-yes)').click(); await p.fill('#note', note);
  };
  const left = p => p.innerText('#left'), sub = p => p.innerText('#sub'), cards = p => p.evaluate(() => S.store.get('cards/u1'));
  const T = {
    async 'pressing send twice sends once'() { const p = await open(); await fill(p); await p.evaluate(() => { document.getElementById('send').click(); document.getElementById('send').click() }); await p.waitForFunction(() => S.store.has('cards/u1')); assert.equal(await p.evaluate(() => S.writes), 1) },
    async 'one hiccup is tried again'() { const p = await open({mode: 'once'}); await fill(p); await p.click('#send'); await p.waitForTimeout(50); await p.clock.runFor(2000); await p.waitForFunction(() => /^Sent/.test(document.getElementById('sub').textContent)); assert.equal(await p.evaluate(() => S.writes), 2) },
    async 'no answer at all'() { const p = await open({mode: 'hang'}); await fill(p); await p.click('#send'); assert.match(await left(p), /Sending/); await p.clock.runFor(21000); assert.match(await left(p), /didn’t send.*kept on this device/); await p.reload(); await p.click('[data-k=k1]'); assert.equal(await p.inputValue('#note'), 'Ask for the plan'); await p.evaluate(() => S.mode = ''); await p.click('#send'); await p.clock.runFor(200); await p.waitForFunction(() => S.store.has('cards/u1')) },
    async 'only allowed to look'() { const p = await open({mode: 'invalid_argument'}); await fill(p); await p.click('#send'); await p.waitForTimeout(50); assert.match(await left(p), /Contributor/) },
    async 'page is full'() { const p = await open({mode: 'quota_exceeded'}); await fill(p); await p.click('#send'); await p.waitForTimeout(50); assert.match(await left(p), /full/) },
    async 'too many of their own'() { const p = await open({docs: {...docs, 'cards/u1': {k9: {who: 'mo', note: 'x'.repeat(25e4)}}}}); await fill(p); await p.click('#send'); await p.waitForTimeout(50); assert.match(await left(p), /full/); assert.equal(await p.evaluate(() => S.writes), 0) },
    async 'an unconfirmed empty answer never replaces what is there'() { const p = await open({docs: {...docs, 'cards/u1': {k2: {who: 'mo', at: NOW, ratings: {}, call: 'no'}}}}); await fill(p); await p.evaluate(() => S.cached = true); await p.click('#send'); await p.waitForTimeout(50); assert.match(await left(p), /didn’t send/); assert.ok((await cards(p)).k2); await p.evaluate(() => S.cached = false); await p.click('#send'); await p.clock.runFor(200); await p.waitForFunction(() => S.store.get('cards/u1').k1); assert.ok((await cards(p)).k2) },
    async 'a private window that keeps nothing says so'() { const p = await open({mode: 'unavailable', nostore: 1}); await fill(p); await p.click('#send'); await p.waitForTimeout(50); await p.clock.runFor(3000); await p.waitForTimeout(50); assert.match(await left(p), /Keep this page open/) },
    async 'the job changes while they write'() { const p = await open(); await p.click('[data-k=k1]'); await p.evaluate(m => { S.store.set('kits/k1', {...S.store.get('kits/k1'), musts: m}); S.fire() }, [...M, {key: 'new', what: 'Something new'}]); await p.locator('label:has(#s0-3)').click(); await p.fill('#w0', 'still being written here'); assert.match(await left(p), /2 answers to go/) },
    async 'going on to the next while one is sending'() { const p = await open(); await fill(p); await p.evaluate(() => { document.getElementById('send').click(); document.getElementById('back').click(); document.querySelector('[data-k=k2]').click() }); await p.fill('#w0', 'writing about person two'); await p.clock.runFor(200); await p.waitForFunction(() => S.store.has('cards/u1')); assert.equal(await p.innerText('h1'), 'Person 2'); assert.equal(await p.inputValue('#w0'), 'writing about person two') },
    async 'an old draft does not cover what was sent from another device'() { const p = await open(); await fill(p, 'k1', 'old words'); await p.click('#back'); await p.evaluate(() => { S.store.set('cards/u1', {k1: {who: 'mo', at: '2027-01-14T15:00:00Z', ratings: {lead: {score: 2, why: 'from the laptop'}}, call: 'no', note: 'newer words'}}); S.fire() }); await p.click('[data-k=k1]'); assert.equal(await p.inputValue('#note'), 'newer words') },
    async 'the interview starts while it is open'() { const p = await open(); await p.click('[data-k=k3]'); assert.ok(!await p.isVisible('#send')); await p.clock.runFor(11 * 60000); await p.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); assert.ok(await p.isVisible('#send')) },
    async 'three hundred interviews'() { const d = {...docs}; for (let i = 10; i < 310; i++) d['kits/k' + i] = kit(i); const p = await open({docs: d}); assert.equal(await p.locator('.li').count(), 303); await p.click('[data-k=k250]'); assert.equal(await p.innerText('h1'), 'Person 250') },
  };
  let bad = 0;
  for (const [n, f] of Object.entries(T)) try { await f(); console.log('ok  ', n) } catch (e) { bad++; console.log('FAIL', n, '\n    ', String(e.message).split('\n').slice(0, 8).join('\n     ')) }
  if (errs.length) { bad++; console.log('errors on the page', errs) }
  await b.close(); process.exit(bad ? 1 : 0);
})();
