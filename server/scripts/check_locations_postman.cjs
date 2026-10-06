const fs = require("node:fs");
const collection = JSON.parse(fs.readFileSync("postman/VMIS_Locations.postman_collection.json", "utf8"));
let scripts = 0;
for (const folder of collection.item) {
  for (const request of folder.item) {
    for (const event of request.event || []) {
      new Function("pm", event.script.exec.join("\n"));
      scripts++;
    }
  }
}
console.log(`Postman JavaScript syntax valid: ${scripts} test scripts`);
