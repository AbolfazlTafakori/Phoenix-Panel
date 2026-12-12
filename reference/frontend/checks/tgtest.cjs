const fs=require('node:fs');
const program=['unit.cjs','zod.js','schema.js','telegram.js','archive.js','chat.js'].map(x=>fs.readFileSync(x,'utf8')).join('\n')+`
publish(seed());
(async()=>{
validate(state);
const ref=await botReference(sampleKey('archive'));
test.ok(!ref.includes(':')&&!ref.includes('999000101'));
test.equal(ref,await botReference(sampleKey('archive').replace('EXAMPLE','CHANGED')));
test.notEqual(ref,await botReference(sampleKey('sale')));
test.ok(!validOwner('1,2')&&!validOwner('-253')&&!validOwner('0')&&!validOwner('@name')&&!validOwner('4503599627370496'));
test.ok(validOwner('4503599627370495')&&validGroup('-1000000000101'));
for(const [id,type,expected] of [[789,'private',true],[788,'private',false],[789,'group',false],[789,'supergroup',false]]){
 const msg={from:{id,is_bot:false},chat:{id,type}};
 test.equal(canManageBot({message:msg},'789'),expected);
 test.equal(canManageBot({callback_query:{from:msg.from,message:msg}},'789'),expected);
}
test.ok(!canManageBot({message:{chat:{id:789,type:'private'},from:{id:789,is_bot:true}}},'789'));
test.equal(contactValues({phone:'۰۹۱۲۳۴۵۶۷۸۹',handle:'sample_1'}).phone,'09123456789');
test.equal(contactValues({phone:'',handle:'sample_1'}).handle,'@sample_1');
test.throws(()=>contactValues({phone:'',handle:''}));
test.throws(()=>contactValues({phone:'abc',handle:'sample_1'}));
const sample=clone(state);
sample.data.settings.telegram=tgDefaults();
sample.data.settings.telegram.owner='789';
Object.assign(sample.data.settings.telegram.archive,{group:'-1000000000101',bot:ref,enabled:true});
sample.data.settings.lessons=[{id:'one',name:'test',category:'a',steps:['a','b'],dest:'hub',visible:true}];
const archive=validate(sample);test.ok(!JSON.stringify(archive).includes(sampleKey('archive')));
sample.data.settings.telegram.owner='1,2';
test.throws(()=>validate(sample));
console.log('PASS owner identity, group denial, callback, token separation, tutorial data, phone normalization and backups');

const a=tgDefaults().archive,d=tgDefaults().sale,x=Date.parse('2026-12-11T22:29:00Z');
const start=x+60000;
for(const freq of ['day','week','1','3','6','12']){
 const interval=freq==='day'?DAY:freq==='week'?7*DAY:Number(freq)*3600000;
 const opt={...a,freq};
 test.deepEqual(nextSchedule(opt,x),[start,start+interval,start+2*interval]);
 test.equal(nextSchedule(opt,start)[0],start+interval);
}
test.equal(nextSchedule({...a,time:'23:00',zone:'UTC'},x)[0],Date.parse('2026-12-11T23:00:00Z'));
test.deepEqual(nextSchedule({...a,time:'25:61'},x),[]);
test.equal(nextSchedule({...a,weekday:'5',freq:'week'},x)[0],start+6*DAY);
test.ok(!validGroup('1234')&&validGroup('-1000000000001')&&!validGroup('-9999999999999999'));
test.ok(plausibleToken(sampleKey('sale'))&&!plausibleToken('123:serverToken'));
console.log('PASS 6 schedule types, weekly rollover, exact boundary, UTC, Tehran, invalid inputs');
db.settings.telegram={archive:a,sale:d};
const u=members().find(u=>tgOwned(u).length&&u.status==='approved');
const item=tgOwned(u)[0];item.usedGb=item.totalGb;const site=tgAlerts(u,d);
test.ok(site.some(r=>r.id===item.id));
test.deepEqual(tgAlerts(u,d,'tg'),[]);
u.tg={userId:'711000222',at:Date.now(),alerts:[...d.events],quiet:[],bot:d.bot};
test.deepEqual(tgAlerts(u,d,'tg'),site);
u.tg.quiet=[item.id];
test.ok(!tgAlerts(u,d,'tg').some(r=>r.id===item.id));
test.deepEqual(tgAlerts(u,d),site);
test.deepEqual(tgAlerts(u,{...d,enabled:false},'tg'),[]);
test.deepEqual(tgAlerts(u,{...d,events:[]},'tg'),[]);
test.deepEqual(tgAlerts(u,{...d,bot:'ChangedBot'},'tg'),[]);
for(const m of members().filter(x=>x.id!==u.id)){
 test.ok(!tgAlerts(m,d).some(r=>r.id===item.id));
 test.ok(!chatPanel(m,d,{page:'service',key:item.id},true).includes(item.id));
}
test.ok(!tgAlerts(u,d).some(r=>/[۰-۹٠-٩]/.test(r.desc)));
console.log('PASS alert preferences, independent site alerts, per-service mute, ownership check, change of bot');
const copy=validate(state),phrase=crypto.randomUUID();
const one=new Uint8Array(await (await sealArchive(copy,phrase)).arrayBuffer());
const two=new Uint8Array(await (await sealArchive(copy,phrase)).arrayBuffer());
test.notDeepEqual(one,two);
test.deepEqual(validate(await readArchive(one,phrase)),copy);
await test.rejects(readArchive(one,phrase+'!'));
two[54]^=1;await test.rejects(readArchive(two,phrase));await test.rejects(readArchive(one.slice(0,40),phrase));
console.log('PASS old and new schema, authenticated backup round-trip, salt uniqueness, password mismatch and damaged file rejection');
})().catch(err=>{console.error(err);process.exitCode=1});
`;
new Function('require',program)(require);
