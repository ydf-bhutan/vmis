// Runs only against the explicitly isolated registration_validation_api helper.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const modules = process.env.PLAYWRIGHT_NODE_MODULES;
if (!modules) throw new Error('Set PLAYWRIGHT_NODE_MODULES to a local Playwright node_modules directory.');
const { chromium } = require(path.join(modules, 'playwright'));
const api = process.env.REGISTRATION_TEST_API || 'http://127.0.0.1:8031';
const web = process.env.REGISTRATION_TEST_WEB || 'http://localhost:3000';
const out = process.env.REGISTRATION_TEST_OUTPUT || path.resolve('../server/tmp/registration-browser');
const pdf = Buffer.from('%PDF-1.7\n1 0 obj <</Type /Catalog>> endobj\n%%EOF\n');
const password = 'registration-browser-password-123';

async function main() {
  const info = await (await fetch(api+'/__validation/info')).json();
  assert(info.prefix?.startsWith('registration-qa-'));
  const terms = (await (await fetch(api+'/api/v1/public/volunteer-terms')).json()).data;
  assert(terms.length, 'Seed a managed volunteer term in the validation database');
  const term = terms[0];
  fs.mkdirSync(out,{recursive:true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless:true});
  const errors = [], results = [];
  async function context(failStorage=false) {
    const ctx = await browser.newContext({viewport:{width:1280,height:900}});
    let fail = failStorage;
    let expireOnce = true;
    await ctx.route('**/api/v1/**', async route => {
      const url = new URL(route.request().url());
      if(expireOnce && url.pathname === '/api/v1/me/profile' && route.request().method() === 'PATCH') {
        expireOnce=false;
        await route.fulfill({status:401,contentType:'application/json',body:JSON.stringify({detail:'Synthetic expired access token'})}); return;
      }
      const headers = {...route.request().headers()};
      delete headers.host;
      const response = await route.fetch({url:api+url.pathname+url.search,headers});
      await route.fulfill({response});
    });
    await ctx.route('https://storage.test/**', async route => {
      assert.equal(route.request().headers().authorization,undefined,'Never send a VMIS bearer token to storage');
      if(fail) {fail=false; await route.fulfill({status:503,body:'synthetic failure'}); return;}
      const url=new URL(route.request().url());
      const response=await route.fetch({url:api+'/__validation/storage'+url.pathname+url.search});
      await route.fulfill({response});
    });
    const page=await ctx.newPage();
    page.on('pageerror',e=>errors.push(e.message));
    return {ctx,page};
  }
  async function select(page,id,label) {
    await page.locator('#'+id).click();
    await page.getByRole('option',{name:label,exact:true}).click();
  }
  async function fillPersonal(page) {
    await page.locator('#firstName').fill('Registration');
    await page.locator('#middleName').fill('Integration');
    await page.locator('#lastName').fill('');
    assert.equal(await page.locator('#middleName').getAttribute('required'),null);
    assert.equal(await page.locator('#lastName').getAttribute('required'),null);
    await select(page,'gender','Other');
    await page.locator('#dateOfBirth').fill('2008-10-07');
    await page.locator('#phone').fill('17234567');
    await select(page,'maritalStatus','Single');
    await select(page,'qualification','Higher secondary education');
  }
  async function next(page,name='Continue') { await page.getByRole('button',{name,exact:true}).last().click(); }
  async function verifyEmail(page) {
    if(await page.getByText('Your email address is verified.',{exact:false}).count()) return;
    const waiting=page.waitForResponse(r=>r.url().includes('/auth/email-verification/request') && r.request().method()==='POST');
    await next(page,'Send verification email');
    const data=(await (await waiting).json()).data;
    assert(data.development_token,'Validation server must explicitly enable development token output');
    await page.locator('#verification-token').fill(data.development_token);
    await next(page,'Verify email');
  }
  async function upload(page,id,multipart=false) {
    const buffer = multipart ? Buffer.concat([pdf,Buffer.alloc(7*1024*1024-pdf.length,32)]) : pdf;
    await page.locator('input#'+id).setInputFiles({name:'registration-test.pdf',mimeType:'application/pdf',buffer});
    await page.getByText('registration-test.pdf',{exact:true}).first().waitFor();
  }
  async function state(username) {
    const response=await fetch(api+'/__validation/state/'+username);
    assert.equal(response.status,200);
    return response.json();
  }
  async function noOverflow(page,label) {
    await page.setViewportSize({width:360,height:800});
    await page.waitForTimeout(150);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),label+' overflows at 360px');
    await page.screenshot({path:path.join(out,label+'-360.png'),fullPage:true});
    await page.setViewportSize({width:1280,height:900});
  }
  const runId=Date.now().toString(36);
  const volUser=info.prefix+'-vol-'+runId;
  const volunteer=await context();
  try {
    const page=volunteer.page;
    await page.goto(web+'/register');
    await page.locator('#firstName').waitFor();
    await fillPersonal(page); await noOverflow(page,'volunteer'); await next(page);
    await select(page,'country','Bhutan');
    await select(page,'dzongkhag',info.district_name);
    await page.getByText(info.organization_name,{exact:true}).click();
    await select(page,'country','India');
    assert.equal(await page.locator('#dzongkhag').count(),0);
    assert.equal(await page.locator('#gewog').count(),0);
    assert.equal(await page.locator('#village').count(),0);
    await noOverflow(page,'foreign-country');
    await select(page,'country','Bhutan');
    assert.match(await page.locator('#dzongkhag').textContent(),/^Select dzongkhag/);
    await select(page,'dzongkhag',info.district_name);
    await page.getByText(info.organization_name,{exact:true}).click();
    await page.locator('#address').fill('Registration QA address'); await next(page);
    await select(page,'volunteerTerm',term.name);
    await page.locator('#motivation').fill('Registration integration test');
    await upload(page,'consent');
    await page.locator('#guardianName').fill('QA Guardian');
    await page.locator('#guardianRelationship').fill('Parent');
    await page.locator('#guardianPhone').fill('17123456'); await next(page);
    await page.locator('#username').fill(volUser);
    await page.locator('#email').fill(volUser+'@example.com');
    await page.locator('#password').fill(password); await page.locator('#confirmPassword').fill(password);
    await next(page,'Review registration');
    await page.getByText('Registration Integration',{exact:true}).waitFor();
    await next(page,'Create account and submit');
    await page.getByRole('button',{name:'Send verification email',exact:true}).waitFor();
    await verifyEmail(page); await next(page,'Finish registration');
    await page.getByRole('heading',{name:'Volunteer registration submitted',exact:true}).waitFor({timeout:30000});
    const record=await state(volUser);
    assert(record.email_verified); assert.deepEqual(record.roles,['VOLUNTEER']);
    assert.equal(record.middle_name,'Integration'); assert.equal(record.last_name,null);
    assert.equal(record.qualification,'Higher secondary education'); assert.equal(record.marital_status,'Single');
    assert.equal(record.address,'Registration QA address'); assert.equal(record.volunteer_term,term.name);
    assert.equal(record.consents[0].guardian_name,'QA Guardian'); assert.equal(record.consents[0].status,'PENDING');
    assert.equal(record.memberships[0].status,'PENDING');
    assert(record.files.every(file=>!file.temporary && file.status==='READY'));
    results.push({scenario:'Volunteer account, verification, profile, membership and private consent',user_id:record.user_id});

    // Existing Volunteer uses the same account for coordinator application.
    await page.goto(web+'/apply/cluster-coordinator');
    await page.getByRole('tab',{name:'I have an account',exact:true}).click();
    await page.locator('#email').fill(volUser+'@example.com'); await page.locator('#password').fill(password);
    await next(page,'Sign in and continue');
    await page.getByText('Your email address is verified.',{exact:false}).waitFor(); await next(page);
    assert.equal(await page.locator('#middleName').inputValue(),'Integration');
    assert.equal(await page.locator('#lastName').inputValue(),'');
    await page.locator('#designation').fill('QA Teacher'); await next(page);
    await select(page,'country','Bhutan');
    await select(page,'dzongkhag',info.district_name);
    await page.getByText(info.organization_name,{exact:true}).click(); await next(page);
    await page.locator('#reason').fill('Existing Volunteer applying to coordinate');
    await next(page,'Review application'); await next(page,'Submit application');
    await page.getByRole('heading',{name:'Application submitted',exact:true}).waitFor({timeout:30000});
    const upgraded=await state(volUser);
    assert.equal(upgraded.user_id,record.user_id); assert.deepEqual(upgraded.roles,['VOLUNTEER']);
    assert.equal(upgraded.applications[0].status,'PENDING');
    results.push({scenario:'Existing Volunteer coordinator application preserves account and roles',user_id:upgraded.user_id});
  } finally { await volunteer.ctx.close(); }

  for(const scenario of ['cluster','dzongkhag','missing-organization','foreign-organization']) {
    const fixture=await context(scenario==='cluster');
    try {
      const {page}=fixture, username=info.prefix+'-'+scenario+'-'+runId;
      await page.goto(web+'/apply/'+(scenario==='dzongkhag'?'dzongkhag':'cluster')+'-coordinator');
      await page.locator('#firstName').fill('Registration'); await page.locator('#middleName').fill('Integration');
      assert.equal(await page.locator('#lastName').getAttribute('required'),null);
      await page.locator('#username').fill(username); await page.locator('#email').fill(username+'@example.com');
      await page.locator('#password').fill(password); await page.locator('#confirmPassword').fill(password);
      await next(page,'Create account and continue');
      await page.getByRole('button',{name:'Send verification email',exact:true}).waitFor();
      const initial=await state(username); assert.equal(initial.middle_name,'Integration'); assert.equal(initial.last_name,null);
      await verifyEmail(page); await page.getByText('Your email address is verified.',{exact:false}).waitFor(); await next(page);
      await fillPersonal(page); await page.locator('#designation').fill('QA Youth Worker'); await next(page);
      await select(page,'country',scenario==='foreign-organization' ? 'India' : 'Bhutan');
      if(scenario!=='foreign-organization') await select(page,'dzongkhag',info.district_name);
      if(scenario==='missing-organization' || scenario==='foreign-organization') {
        await next(page,'Request to add an organization');
        await page.locator('#organizationName').fill('QA proposed '+scenario+' school '+runId);
        await select(page,'organizationType','School');
        await page.locator('#organizationAddress').fill('QA address');
      } else if(scenario==='cluster') await page.getByText(info.organization_name,{exact:true}).click();
      await noOverflow(page,scenario); await next(page);
      await page.locator('#reason').fill('Support local volunteers'); await page.locator('#experience').fill('Synthetic QA experience');
      await upload(page,'expressionOfInterest'); await upload(page,'pseaCertificate',scenario==='cluster');
      await next(page,'Review application');
      await page.getByText('Registration Integration',{exact:true}).waitFor();
      await next(page,'Submit application');
      if(scenario==='cluster') {
        await page.getByRole('alert').filter({hasText:'Your document could not be uploaded'}).waitFor();
        const before=await state(username); assert.deepEqual(before.roles,['APPLICANT']); assert.equal(before.applications.length,0);
        await next(page,'Submit application');
      }
      await page.getByRole('heading',{name:'Application submitted',exact:true}).waitFor({timeout:30000});
      const record=await state(username);
      assert(record.email_verified); assert.deepEqual(record.roles,['APPLICANT']);
      assert.equal(record.middle_name,'Integration'); assert.equal(record.last_name,null);
      assert.equal(record.applications.length,1); assert.equal(record.applications[0].status,'PENDING');
      assert(record.applications[0].supporting_file_id && record.applications[0].psea_file_id);
      assert.notEqual(record.applications[0].supporting_file_id,record.applications[0].psea_file_id);
      if(scenario==='missing-organization' || scenario==='foreign-organization') {assert.equal(record.organization_requests.length,1); assert.equal(record.applications[0].request_id,record.organization_requests[0].id);}
      if(scenario==='foreign-organization') {
        const login = (await (await fetch(api+'/api/v1/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:username+'@example.com',password})})).json()).data;
        const profile = (await (await fetch(api+'/api/v1/me/profile',{headers:{Authorization:'Bearer '+login.access_token}})).json()).data;
        assert(profile.country_id); assert.equal(profile.location_id,null);
        const proposals = (await (await fetch(api+'/api/v1/me/organization-registration-requests',{headers:{Authorization:'Bearer '+login.access_token}})).json()).data;
        assert.equal(proposals[0].country_id,profile.country_id); assert.equal(proposals[0].location_id,null);
      }
      results.push({scenario:scenario+(scenario==='cluster'?' plus failed-upload recovery':''),user_id:record.user_id});
    } finally { await fixture.ctx.close(); }
  }
  assert.deepEqual(errors,[],'No uncaught browser errors');
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({scenarios:results,page_errors:errors},null,2));
  console.log(JSON.stringify({passed:results.length,scenarios:results.map(item=>item.scenario)}));
  await browser.close();
}
main().catch(error=>{console.error(error.message);process.exit(1)});
