// Kiểm tra logic và DOM giả lập; không thay thế test trình duyệt thực.
const fs=require('fs'),vm=require('vm'),path=require('path'),assert=require('assert');
class Element {
  constructor(){this.children=[];this.attrs={};this.style={};this.events={};this.textContent='';this.value=''}
  replaceChildren(){this.children=[]}
  append(...items){this.children.push(...items)}
  setAttribute(k,v){this.attrs[k]=v}
  addEventListener(k,v){this.events[k]=v}
}
const els={};const document={getElementById:(id)=>els[id]??(els[id]=new Element()),createElement:()=>new Element()};
for(const [id,value] of Object.entries({metric:'stress_high_bogo_ops_sec',round:'mean',cw:'cpu',load:'60'}))document.getElementById(id).value=value;
const html=fs.readFileSync(path.join(__dirname,'../demo.html'),'utf8');const code=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const c=vm.createContext({document});vm.runInContext(code,c);
assert.equal(els.table.children.length,4);
assert.equal(els.chart.children[0].children[2].textContent,'624,70');
assert.equal(els.cc.textContent,'0,02216');
assert.equal(els.c1.textContent,'11,1937');assert.equal(els.c2.textContent,'15,3993');
els.metric.value='events_per_second';els.metric.events.change();assert.equal(els.chart.children[0].children[2].textContent,'640,14');
els.round.value='round_01';els.round.events.change();assert.equal(els.chart.children[0].children[2].textContent,'644,46');
els.cw.value='balance';els.cw.events.change();assert.ok(els.cwimg.src.startsWith('data:image/png;base64,'));
els.load.value='20';els.load.events.input();assert.equal(els.t3cost.textContent,'0,0416');
els.load.value='100';els.load.events.input();assert.equal(els.t3cost.textContent,'0,1216');
assert.equal(vm.runInContext('scenario(0)',c),.0416);
assert.throws(()=>vm.runInContext('scenario(101)',c),/CPU/);
assert.throws(()=>vm.runInContext('scenario(-1)',c),/CPU/);
console.log('PASS: 13 assertions (JS core + mock DOM); real browser layout not verified');
