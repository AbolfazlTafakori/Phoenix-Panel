const fs=require('fs'),text=fs.readFileSync('app.js','utf8');
const range=(start,end)=>{
 const a=text.indexOf(start),b=text.indexOf(end,a+start.length);
 if(a<0||b<=a)throw Error('Missing range '+start+' '+end);
 return text.slice(a,b)
};
const program=[
"const test=require('node:assert/strict');",
range('const icons =','// UI primitives'),
range('const esc =','function toast('),
range('const KEY =','function sampleReceipt()'),
'function sampleReceipt(){return "data:image/jpeg;base64,QQ=="}',
range('function makeService','const Store ='),
range('const modules =','const explorer ='),
range('const members =','function navItem('),
range('let period =','function bindChart()'),
range('function membershipChart','Object.assign(actions,'),
range('const pages =','Object.assign(actions,'),
range('const ownerFilter =','function contextualControls'),
`
publish(seed());
test.equal(members().length,6);
test.equal(waiting().length,3);
test.equal(pendingTx().length,1);
test.equal(sumTx(approvedTx()),6215000);
test.equal(approvedTx().length,5);
test.equal(allTasks(),4);
test.equal(digits('۱۲۳۴۵۶۷۸۹۰ ٠١٢٣٤٥٦٧٨٩'),'1234567890 0123456789');
test.equal(normalized('مهدی ۸'),normalized('مهدي8'));
test.ok(!/[۰-۹٠-٩]/.test(adminViews.admin()));
for(const per of [7,30,90]){
 period=per;
 const data=series();
 test.equal(data.length,2*per);
 test.equal(data.slice(per).reduce((a,d)=>a+d.amount,0),6215000);
 test.equal(data.slice(per).reduce((a,d)=>a+d.count,0),5);
 for(metric of ['amount','count'])for(plotStyle of ['curve','bar']){
  const chart=renderChart();test.ok(!/NaN|undefined|Infinity/.test(chart));test.ok(chart.includes('aria-valuemax="'+per+'"'));
 }
}
console.log('PASS daily rollups, Persian and Arabic normalization, 12 chart modes, six user accounts, administrator excluded');
view='users';
for(const [f,v] of Object.entries({approved:2,pending:3,rejected:1,hasService:1,noService:5})){
 filters.users=f;test.equal(listItems('users').length,v);
}
filters.users='pending';queries.users='سارا';test.equal(listItems('users').length,1);
queries.users='';filters.users='';
const old=clone(db);let model=members()[0];
db.users.push(...Array.from({length:503},(_,i)=>({...model,id:'user-'+i,username:'test'+i,fullName:'مشتری '+i,status:'pending'})));
test.equal(members().length,509);test.equal(waiting().length,506);
pages.users=51;test.ok(results().includes('501 تا 509'));db.users=db.users.slice(0,7);results();test.equal(pages.users,1);
console.log('PASS filtering, 509 members, pagination, shrinking lists');
db.services[0].end=now();db.services[1].status='suspended';db.services[2].usedGb=db.services[2].totalGb;
for(const [f,v] of Object.entries({active:2,expired:1,spent:1,suspended:1})){
 filters.services=f;test.equal(listItems('services').length,v);
}
db=clone(old);db.tx[0].status='approved';db.tx[0].paidAt=now();test.equal(due().length,1);
test.equal(sumTx(approvedTx()),6605000);
db.tx[0].status='revoked';test.equal(sumTx(approvedTx()),6215000);
db.tx[0].status='approved';db.tx[0].paidAt=now()-11*DAY;period=7;metric='amount';test.ok(!renderChart().includes('دوره قبل بدون فروش'));
db.tx=[];db.users=db.users.filter(x=>x.role==='admin');db.services=[];db.logs=[];
test.ok(renderChart().includes('zeroChart'));test.ok(adminViews.admin().includes('درخواست عضویتی در صف نیست'));test.ok(!/NaN|undefined|Infinity/.test(adminViews.admin()));test.ok(bulkButton().includes('disabled'));
db.users.push(model);test.ok(membershipChart().includes('100%'));
db.tx=[{...old.tx[0],status:'approved',paidAt:now(),amount:0}];test.ok(!/NaN|undefined|Infinity/.test(adminViews.admin()));
console.log('PASS empty queues, empty accounts, no sales, free order, revoked payments, pending delivery, expired/spent/suspended services, single category');`
].join('\n');
fs.writeFileSync('unit.cjs',program);
require('./unit.cjs');
const validation=program+'\n'+ [
range('function downloadServices','Object.assign(actions,'),
range('function csv(k)','function pointTable'),
"const report={"+range('  opsReport() {','  logbook() {')+"};",
`let files={};function toast(){}function download(file,str){files[file]=str}
db=clone(old);period=7;metric='amount';view='users';filters.users='pending';csv('users'); view='services';filters.services='soon';downloadServices();view='finance';filters.finance='pending_review';csv('tx');
for(const [k,count] of [['users',3],['services',2],['tx',1]])test.equal(files['Phoenix-'+k+'.csv'].split('\\r\\n').length,count+1);
for(period of [7,30,90]){
 report.opsReport();
 const rows=files['Phoenix-Sales-'+period+'d.csv'].split('\\r\\n');
 test.equal(rows.length,period+1);test.equal(rows.slice(1).map(x=>Number(x.split(',')[2].replaceAll('"',''))).reduce((a,b)=>a+b),6215000)
}
test.ok(!/[۰-۹٠-٩]/.test(Object.values(files).join('')));console.log('PASS CSV outputs, scoped exports and daily totals for all periods')`
].join('\n');
fs.writeFileSync('exports-test.cjs',validation);
require('./exports-test.cjs')
