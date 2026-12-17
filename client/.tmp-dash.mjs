import { chromium } from '@playwright/test';
const out = 'C:/Users/User/AppData/Local/Temp/claude/s/367098305727/scratchpad/shots';
const paths = (process.env.PATHS || '/dashboard,/dashboard/volunteer-events,/dashboard/my-participation,/dashboard/profile,/dashboard/my-skills-achievements,/dashboard/volunteer-progress,/dashboard/my-organizations,/dashboard/notifications,/dashboard/announcements,/dashboard/settings,/dashboard/testimonials/mine,/dashboard/feedback,/dashboard/assistant,/dashboard/resources').split(',');
const widths = (process.env.WIDTHS || '360,768,1280').split(',').map(Number);
const perms = ['profile.read','profile.update','hours.read','activities.read','registrations.create','testimonials.read_own','testimonials.create','announcements.read','resources.read','feedback.create','notifications.read','assistant.use'];
const user = { id:'u1', email:'tashi@example.org', username:'tashi', first_name:'Tashi', last_name:'Dorji', full_name:'Tashi Dorji', status:'ACTIVE', permissions: perms, role_codes:['VOLUNTEER'] };
const ev = { id:'e1', title:'Community clean-up drive at Changlimithang', status:'PUBLISHED', start_at:'2026-12-28T03:00:00Z', end_at:'2026-12-28T08:00:00Z', starts_at:'2026-12-28T03:00:00Z', ends_at:'2026-12-28T08:00:00Z', venue:'Changlimithang Stadium, Thimphu', location_name:'Thimphu', capacity:40, registered_count:12, description:'Join volunteers to clean the stadium surroundings.', current_user_registered:false, event_type:{id:'t1',name:'Community service'}, dzongkhag:{id:'d1',name:'Thimphu'} };
const detail = { id:'e1', title:'Community clean-up drive at Changlimithang', description:'Join volunteers to clean the stadium surroundings and sort recyclable waste. Bring a water bottle and wear comfortable shoes. Gloves and bags are provided by the organizers.', event_type_id:'t1', event_type_name:'Community service', created_by_user_id:'c1', start_at:'2026-12-28T03:00:00Z', end_at:'2026-12-28T08:00:00Z', service_hours:5, sessions:[{id:'s1',session_order:1,start_at:'2026-12-28T03:00:00Z',end_at:'2026-12-28T08:00:00Z',starts_at:'2026-12-28T03:00:00Z',ends_at:'2026-12-28T08:00:00Z'}], registration_closes_at:'2026-12-26T12:00:00Z', participation_format:'IN_PERSON', venue_name:'Changlimithang Stadium, Thimphu', meeting_platform:null, meeting_platform_name:null, meeting_link:null, capacity:40, registered_count:12, withdrawn_count:0, participated_count:0, absent_count:0, attendance_review_count:0, min_age:15, max_age:24, allowed_gender:'ALL', allowance_provided:true, allowance_amount:300, allowance_payment_basis:'PER_DAY', visibility_scope:'ALL_VOLUNTEERS', audience_organizations:[], audience_dzongkhags:[], status:'PUBLISHED', approval_status:'APPROVED', approval_comment:null, change_request_pending:false, published_at:'2026-12-01T00:00:00Z', completed_at:null, cancelled_at:null, cancellation_reason:null, archived_at:null, created_at:'2026-12-01T00:00:00Z', updated_at:'2026-12-01T00:00:00Z', required_skills:[{id:'k1',name:'Teamwork'}], focus_areas:[{id:'f1',name:'Environment'}], sdgs:[{id:'g1',name:'Climate action'}], gnh_pillars:[{id:'p1',name:'Ecological diversity and resilience'}], attachments:[], banner_image:null, banner_theme:null, timezone_name:'Asia/Thimphu', participant_avatar_urls:[], current_user_registration_status:null, current_user_waitlist_position:null, current_user_audience_matches:true, current_user_attendance_status:null, current_user_attendance_review_required:false, current_user_has_certificate:false, current_user_withdrawn_at:null, current_user_withdrawal_reason:null, current_user_feedback:null };
const browser = await chromium.launch();
for (const w of widths) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 800 }, isMobile: w < 768, hasTouch: w < 768 });
  await ctx.route(/localhost:8000|127\.0\.0\.1:8000/, async (route) => {
    const url = new URL(route.request().url()); const p = url.pathname;
    const j = (body, status=200) => route.fulfill({ status, contentType:'application/json', headers:{'access-control-allow-origin':'http://localhost:3000','access-control-allow-credentials':'true','access-control-allow-headers':'*','access-control-allow-methods':'*'}, body: JSON.stringify(body) });
    if (route.request().method()==='OPTIONS') return j({});
    if (p.endsWith('/auth/refresh')) return j({ data: { access_token:'x', token_type:'bearer', expires_in:3600 } });
    if (p.endsWith('/auth/me')) return j({ data: user });
    if (p.includes('onboarding-status')) return j({ data: { volunteer: { eligible_for_participation:true, blocking_reasons:[] } } });
    if (p.includes('opportunities') || p.match(/\/events$/) ) return j({ data:[ev, {...ev,id:'e2',title:'Tree planting at Dochula',current_user_registered:true}], meta:{page:1,page_size:12,total:2,has_next:false} });
    if (p.endsWith('/volunteer-view')) return j({ data: detail });
    if (p.endsWith('/me/service-hours')) return j({ data: { verified_hours: 12, pending_hours: 3, badges: [], milestones: [], entries: [], records: [] } });
    if (p.includes('unread') || p.includes('count')) return j({ data: { count: 0, unread: 0 } });
    return j({ data: [], meta: { page:1, page_size:20, total:0, has_next:false } });
  });
  const page = await ctx.newPage();
  const errs = [];
  page.on('pageerror', e => errs.push(e.message.slice(0,120)));
  for (const p of paths) {
    errs.length = 0;
    try { await page.goto('http://localhost:3000' + p, { waitUntil: 'networkidle', timeout: 60000 }); } catch (e) { console.log('ERR', p, w); }
    await page.waitForTimeout(1200);
    const res = await page.evaluate(() => {
      const vw = document.documentElement.clientWidth; const offenders = [];
      for (const el of document.querySelectorAll('body *')) {
        const r = el.getBoundingClientRect(); if (!r.width) continue;
        if (r.right > vw + 1) { let a = el.parentElement, clipped=false; while (a && a!==document.body) { const s=getComputedStyle(a); if (/(hidden|clip|auto|scroll)/.test(s.overflowX)) { const ar=a.getBoundingClientRect(); if (ar.right<=vw+1){clipped=true;break;} } a=a.parentElement; }
          if (!clipped && getComputedStyle(el).position!=='fixed') offenders.push(`${el.tagName.toLowerCase()}.${String(el.className?.baseVal ?? el.className).slice(0,70)} [${Math.round(r.left)}-${Math.round(r.right)}] "${(el.textContent||'').trim().slice(0,30)}"`); }
      }
      return { vw, sw: document.documentElement.scrollWidth, offenders: offenders.slice(0,8), url: location.pathname };
    });
    const name = 'd' + p.replace(/\//g,'_') + `-${w}.png`;
    await page.screenshot({ path: `${out}/${name}`, fullPage: !process.env.VIEWPORT });
    console.log(`${p} @${w} -> ${res.url}: sw=${res.sw}${res.sw>res.vw?' OVERFLOW':''} ${errs.length? 'ERRORS '+errs.join('|'):''}`);
    if (res.offenders.length) console.log('   ' + res.offenders.join('\n   '));
  }
  await ctx.close();
}
await browser.close();
