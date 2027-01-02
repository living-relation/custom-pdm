// The PC tool in a real browser: every page is opened once, then clicked at random (any button, list, switch or number box, nonsense typed in).
// Fails on an error of the page or in the browser's console. The xUnit tests do not see what only a browser refuses (2027-01-02: a comment
// inside a tag killed the page of every single board).
// Needs Playwright and a running app, best with the simulated boards (never Dan's own on port 5000):
//   python3 ui/tests/sim_bridge.py <so dir> --slcan-tcp 3344 &
//   dotnet run --project ui/dingoConfig/web -- --urls http://localhost:5055 --PdmAutoConnect:Adapter "SLCAN TCP" --PdmAutoConnect:Port localhost:3344 --PdmAutoConnect:BitRate 1000K &
//   node ui/tests/browser_clicks.js [--url http://localhost:5055] [--seed 1] [--minutes 2] [--shots <dir>]     (two at once = two windows; exit 1 on any error)
const { chromium } = require('playwright');
const opt = (n, d) => { const i = process.argv.indexOf('--' + n); return i < 0 ? d : process.argv[i + 1]; };
const URL = opt('url', 'http://localhost:5055'), seed = +opt('seed', 1), minutes = +opt('minutes', 2), shots = opt('shots', '');
if (/:5000\b/.test(URL)) { console.error("port 5000 is Dan's own app: not clicked at random"); process.exit(2); }
let s = seed; const rnd = n => { s = (s * 1103515245 + 12345) & 0x7fffffff; return Math.floor(s / 65536) % n; };
const TYPED = ['0', '-1', '1', '7', '24', '99999', 'abc', '', '12.5', '1e9'];
const THINGS = 'button:not([disabled]), input:not([disabled]), .mud-list-item, .mud-tab, .mud-expand-panel-header';

(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1600, height: 1000 } });
  const log = []; let bad = 0, n = 0;
  const say = (kind, text) => { bad++; console.log(`FAIL ${kind}: ${(text || '').slice(0, 400)}\n   last steps: ${log.slice(-6).join(' > ')}`); };
  p.on('console', m => { if (m.type() === 'error') say('console', m.text()); });
  p.on('pageerror', e => say('script', e.message));
  const dead = () => p.locator('#blazor-error-ui').isVisible().catch(() => false);
  const check = async () => { if (await dead()) { say('the page died', p.url()); if (shots) await p.screenshot({ path: `${shots}/died-${seed}-${n}.png` }); await p.goto(URL + '/pdm'); await p.waitForTimeout(1500); } };
  const attr = (e, f) => e.evaluate(f, null, { timeout: 1000 }).catch(() => '');

  await p.goto(URL + '/pdm'); await p.waitForTimeout(1500);
  if (await p.locator('#pdm-load-car').count()) await p.click('#pdm-load-car').catch(() => {});
  await p.waitForTimeout(3000);
  const pages = [...new Set(await p.locator('a[href]').evaluateAll(x => x.map(a => a.getAttribute('href'))))].filter(h => !/^https?:|^\.$/.test(h));
  for (const h of pages) {
    log.push('open /' + h); await p.goto(`${URL}/${h}`); await p.waitForTimeout(1500); await check();
    const tabs = p.locator('.mud-tab'); for (let i = 0; i < await tabs.count(); i++) { log.push('tab ' + i); await tabs.nth(i).click({ timeout: 1000 }).catch(() => {}); await p.waitForTimeout(400); await check(); }
  }
  console.log(`${pages.length} pages opened with all their tabs`);

  const end = Date.now() + minutes * 60000; await p.goto(URL + '/pdm');
  while (Date.now() < end) {
    n++;
    if (rnd(30) === 0 && !await p.locator('.mud-overlay').count()) { const h = pages[rnd(pages.length)]; log.push('open /' + h); await p.locator(`a[href="${h}"]`).first().click({ timeout: 1500 }).catch(() => {}); await p.waitForTimeout(700); }
    const front = p.locator('.mud-popover-open').locator(THINGS).or(p.locator('.mud-dialog').locator(THINGS)), open = await front.count();   // an open list or question first, as a person has to
    const all = open && rnd(4) ? front : p.locator(THINGS), c = await all.count(); if (!c) continue;
    const e = all.nth(rnd(c)), text = ((await e.textContent({ timeout: 1000 }).catch(() => '')) || '').trim().slice(0, 40);
    const title = await attr(e, x => (x.closest('[title]') || {}).title || x.getAttribute('aria-label') || x.id || '');
    if (/shutdown|save|disconnect/i.test(text + title)) continue;                                         // the app and the files on disk stay
    if (await attr(e, x => x.tagName === 'INPUT' && x.type !== 'checkbox' && !x.readOnly)) {
      const v = TYPED[rnd(TYPED.length)]; log.push(`type ${title} = '${v}'`); await e.fill(v, { timeout: 800 }).catch(() => {}); await p.keyboard.press('Tab');
    } else { log.push(`click ${text || title}`); await e.click({ timeout: 600 }).catch(() => {}); }
    if (n % 20 === 0) { await p.keyboard.press('Escape'); await check(); if (!p.url().startsWith(URL)) await p.goto(URL + '/pdm'); }
  }
  await check(); if (shots) await p.screenshot({ path: `${shots}/end-${seed}.png` });
  console.log(`${bad ? 'FAIL' : 'PASS'}: seed ${seed}, ${n} random steps, ${bad} errors`); await b.close(); process.exit(bad ? 1 : 0);
})();
