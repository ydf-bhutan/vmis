import { chromium } from '@playwright/test';
const b = await chromium.launch(); const p = await b.newPage();
p.on('requestfailed', r => console.log('FAIL', r.url(), r.failure()?.errorText));
p.on('response', r => { if (!r.url().includes('/_next') && r.url().includes(':8000')||r.url().includes('/api')) console.log(r.status(), r.url()); });
p.on('console', m => { if (m.type()==='error') console.log('CONSOLE', m.text().slice(0,200)); });
await p.goto('http://localhost:3000/events', { waitUntil: 'networkidle' }); await p.waitForTimeout(2000); await b.close();
