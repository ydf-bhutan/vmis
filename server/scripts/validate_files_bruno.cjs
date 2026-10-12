// Optional native validation/replay harness. Use an installed Bruno dependency directory.
const fs = require('node:fs');
const path = require('node:path');
const readline = require('node:readline');
const vm = require('node:vm');
const modules = process.env.BRUNO_NODE_MODULES;
if (!modules) throw new Error('Set BRUNO_NODE_MODULES to an installed/extracted Bruno node_modules directory.');
const { expect } = require(path.join(modules, 'chai'));
const yaml = require(path.join(modules, 'js-yaml'));
const { openCollectionToBruno } = require(path.join(modules, '@usebruno/converters'));
const { collectionSchema } = require(path.join(modules, '@usebruno/schema'));

function folder(directory) {
  const result = yaml.load(fs.readFileSync(path.join(directory, 'folder.yml'), 'utf8'));
  result.items = fs.readdirSync(directory, { withFileTypes: true }).flatMap(entry => {
    const p = path.join(directory, entry.name);
    if (entry.isDirectory()) return [folder(p)];
    if (entry.name !== 'folder.yml' && entry.name.endsWith('.yml')) return [yaml.load(fs.readFileSync(p, 'utf8'))];
    return [];
  }).sort((a, b) => a.info.seq - b.info.seq);
  return result;
}

function validate() {
  const source = yaml.load(fs.readFileSync('vmis-api-docs/opencollection.yml', 'utf8'));
  source.items = [folder('vmis-api-docs/files')];
  source.config = { environments: [yaml.load(fs.readFileSync('vmis-api-docs/environments/files local.yml', 'utf8'))] };
  const native = openCollectionToBruno(source);
  collectionSchema.validateSync(native);
  const items = source.items[0].items.flatMap(f => f.items);
  const converted = native.items[0].items.flatMap(f => f.items);
  expect(converted.length).to.equal(47);
  for (const item of converted) {
    expect(item.request.docs).to.be.a('string').and.not.empty;
    expect(item.settings.followRedirects).to.equal(false);
    if (item.request.url.startsWith('{{upload_') || item.request.url.startsWith('{{part_') || item.request.url.includes('_download_url}}') || item.request.url === '{{download_url}}') {
      expect(item.request.auth.mode).to.equal('none');
      expect(item.settings.encodeUrl).to.equal(false);
    }
  }
  for (const item of items) for (const script of item.runtime.scripts) new vm.Script(script.code);
  const postman = JSON.parse(fs.readFileSync('postman/VMIS_Files.postman_collection.json', 'utf8'));
  let postmanCount = 0;
  for (const f of postman.item.filter(f => !['Onboarding', 'Emails'].includes(f.name))) for (const item of f.item) {
    postmanCount++;
    for (const event of item.event || []) new vm.Script(event.script.exec.join('\n'));
  }
  expect(postmanCount).to.equal(47);
  return { requests: converted.length, postman: postmanCount };
}

readline.createInterface({ input: process.stdin }).on('line', line => {
  try {
    const message = JSON.parse(line);
    if (message.mode === 'validate') { process.stdout.write(JSON.stringify(validate()) + '\n'); return; }
    const variables = message.variables || {};
    const environment = message.environment || {};
    let body = message.body;
    let headers = message.headers || {};
    let count = 0;
    const bru = {
      getVar: name => variables[name], getEnvVar: name => environment[name],
      setVar: (name, value) => { variables[name] = value; }, deleteVar: name => { delete variables[name]; }
    };
    const req = { setBody: value => { body = value; }, setHeader: (name, value) => { headers[name] = value; } };
    const res = {
      getStatus: () => message.status, getBody: () => message.response,
      getHeader: name => message.response_headers?.[name.toLowerCase()]
    };
    const test = (name, fn) => { fn(); count++; };
    for (const code of message.scripts || []) new Function('bru', 'req', 'res', 'test', 'expect', code)(bru, req, res, test, expect);
    process.stdout.write(JSON.stringify({ variables, headers, body, assertions: count }) + '\n');
  } catch (error) { process.stdout.write(JSON.stringify({ error: error.message }) + '\n'); }
});
