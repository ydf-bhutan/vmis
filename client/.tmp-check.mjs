import { chromium } from '@playwright/test';
const base = 'http://localhost:3000';
const paths = (process.env.PATHS || '/,/about-us,/events,/resources,/coordinators,/login,/signup,/forgot-password,/privacy,/terms').split(',');
const widths = (process.env.WIDTHS || '360,390,768,1024,1440').split(',').map(Number);
const out = 'C:/Users/User/AppData/Local/Temp/claude/s/367098305727/scratchpad/shots';
const browser = await chromium.launch();
for (const w of widths) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 800 }, isMobile: w < 768, hasTouch: w < 768, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  for (const p of paths) {
    try {
      await page.goto(base + p, { waitUntil: 'networkidle', timeout: 60000 });
    } catch (e) { console.log('ERR', p, w, e.message.split('\n')[0]); continue; }
    await page.waitForTimeout(800);
    const res = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth;
      const sw = document.documentElement.scrollWidth;
      const offenders = [];
      for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect();
        if (r.width === 0) continue;
        if (r.right > vw + 1 || r.left < -1) {
          // skip if an ancestor clips overflow
          let a = el.parentElement, clipped = false;
          while (a && a !== document.body) { const s = getComputedStyle(a); if (/(hidden|clip|auto|scroll)/.test(s.overflowX)) { const ar = a.getBoundingClientRect(); if (ar.right <= vw + 1 && ar.left >= -1) { clipped = true; break; } } a = a.parentElement; }
          if (!clipped && getComputedStyle(el).position !== 'fixed') offenders.push(`${el.tagName.toLowerCase()}.${(el.className?.baseVal ?? el.className ?? '').toString().slice(0,80)} [${Math.round(r.left)}-${Math.round(r.right)}] "${(el.textContent||'').trim().slice(0,40)}"`);
        }
      }
      // small tap targets
      const small = [];
      for (const el of document.querySelectorAll('a,button,[role=button],input,select')) {
        const r = el.getBoundingClientRect();
        if (r.width && r.height && (r.height < 24 || r.width < 24) && getComputedStyle(el).visibility !== 'hidden') small.push(`${el.tagName.toLowerCase()} ${Math.round(r.width)}x${Math.round(r.height)} "${(el.textContent||el.getAttribute('aria-label')||'').trim().slice(0,30)}"`);
      }
      return { vw, sw, offenders: offenders.slice(0, 12), small: small.slice(0, 10) };
    });
    const name = (p === '/' ? 'home' : p.replace(/\//g, '_').replace(/^_/, '')) + `-${w}.png`;
    if (!process.env.NOSHOT) await page.screenshot({ path: `${out}/${name}`, fullPage: true });
    console.log(`${p} @${w}: scrollW=${res.sw} vw=${res.vw}${res.sw > res.vw ? ' OVERFLOW' : ''}`);
    if (res.offenders.length) console.log('  offenders:\n   ' + res.offenders.join('\n   '));
    if (w < 768 && res.small.length && process.env.SMALL) console.log('  small:\n   ' + res.small.join('\n   '));
  }
  await ctx.close();
}
await browser.close();
