const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
class Node{constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.textContent='';}append(...args){this.children.push(...args);}}
const context={document:{createElement:t=>new Node(t),createTextNode:t=>t}};vm.createContext(context);
const code=fs.readFileSync('web/app.js','utf8').split('async function api')[0];vm.runInContext(code,context);
const result=vm.runInContext('safeMarkdown("## Title\\n* **Bold**\\n<img src=x onerror=alert(1)>\\n[bad](javascript:alert(1))")',context);
assert.equal(result.children[0].tagName,'H3');assert.equal(result.children[1].tagName,'UL');assert.equal(result.children[1].children[0].children[1].tagName,'STRONG');assert.equal(result.children[2].children[0],'<img src=x onerror=alert(1)>');assert.equal(result.children[3].children[0],'[bad](javascript:alert(1))');console.log('Markdown DOM construction smoke test passed (mock DOM).');
