const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const modules = process.env.BRUNO_NODE_MODULES;
if (!modules) throw new Error('Set BRUNO_NODE_MODULES to the local Bruno dependency directory.');
const yaml = require(path.join(modules, 'js-yaml'));
const { openCollectionToBruno } = require(path.join(modules, '@usebruno/converters'));
const { collectionSchema } = require(path.join(modules, '@usebruno/schema'));
function readFolder(directory) {
  const folder = yaml.load(fs.readFileSync(path.join(directory, 'folder.yml'), 'utf8'));
  folder.items = fs.readdirSync(directory, {withFileTypes:true}).flatMap(e => {
    const p=path.join(directory,e.name);
    if(e.isDirectory()) return [readFolder(p)];
    if(e.name!=='folder.yml' && e.name.endsWith('.yml')) return [yaml.load(fs.readFileSync(p,'utf8'))];
    return [];
  }).sort((a,b)=>a.info.seq-b.info.seq);
  return folder;
}
function flatten(items) { return items.flatMap(i=>i.items?.length || i.item?.length ? flatten(i.items || i.item) : [i]); }
const source=yaml.load(fs.readFileSync('vmis-api-docs/opencollection.yml','utf8'));
source.items=[readFolder('vmis-api-docs/onboarding')];
source.config={environments:[yaml.load(fs.readFileSync('vmis-api-docs/environments/onboarding local.yml','utf8'))]};
const native=openCollectionToBruno(source);
collectionSchema.validateSync(native);
const requests=flatten(source.items), converted=flatten(native.items);
for(const item of requests) {
  if(typeof item.docs!=='string' || !item.docs.includes('## Security')) throw new Error('Missing scalar docs');
  for(const script of item.runtime?.scripts || []) new vm.Script(script.code);
}
for(const item of converted) if(!item.request.docs) throw new Error('Docs were lost in conversion');
const postman=JSON.parse(fs.readFileSync('postman/VMIS_Files.postman_collection.json','utf8'));
const onboarding=postman.item.find(f=>f.name==='Onboarding');
const postItems=flatten(onboarding.item);
for(const item of postItems) for(const event of item.event||[]) new vm.Script(event.script.exec.join('\n'));
if(requests.length!==postItems.length || requests.length!==converted.length) throw new Error(`Request counts disagree: source=${requests.length}, postman=${postItems.length}, native=${converted.length}`);
process.stdout.write(JSON.stringify({native_requests:converted.length,postman_requests:postItems.length})+'\n');
const emailSource={...source,items:[readFolder('vmis-api-docs/emails')]};
const emailNative=openCollectionToBruno(emailSource);
collectionSchema.validateSync(emailNative);
const emailItems=flatten(emailSource.items);
if(emailItems.length!==4) throw new Error('Expected four Emails requests');
for(const item of emailItems) for(const script of item.runtime?.scripts || []) new vm.Script(script.code);
for(const item of flatten(postman.item.find(f=>f.name==='Emails').item)) for(const event of item.event || []) new vm.Script(event.script.exec.join('\n'));
