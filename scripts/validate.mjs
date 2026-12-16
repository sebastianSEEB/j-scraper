import fs from 'node:fs';import assert from 'node:assert/strict';
const file=process.argv[2]||'dist/jobs.json';
const d=JSON.parse(fs.readFileSync(file));assert.ok(Number.isFinite(Date.parse(d.updatedAt)));assert.ok(Array.isArray(d.sources));assert.ok(d.jobs.length<=2000,'too many jobs');
const ids=new Set(),urls=new Set(),date=/^\d{4}-\d{2}-\d{2}$/;
for(const j of d.jobs){
 for(const f of ['id','title','company','location','type','source','summary','requirements','verifiedAt','firstSeen'])assert.ok(typeof j[f]==='string'&&j[f].length,`${j.id}: ${f}`);
 assert.ok(!ids.has(j.id),'duplicate ID '+j.id);ids.add(j.id);assert.ok(!urls.has(j.url),'duplicate URL '+j.url);urls.add(j.url);
 assert.equal(new URL(j.url).protocol,'https:');assert.ok(['potential','stretch'].includes(j.fit));assert.ok(['open','closed','unverified'].includes(j.status));
 assert.ok(Array.isArray(j.categories)&&j.categories.length);assert.ok(!j.deadline||date.test(j.deadline));assert.ok(!j.published||date.test(j.published));
 if(j.pay){assert.ok(Number.isInteger(j.pay.annual)&&j.pay.annual>=0&&j.pay.annual<5e6,`${j.id}: pay`);assert.ok(['year','month','hour'].includes(j.pay.unit));assert.ok(['stated','estimated'].includes(j.pay.basis));}
 for(const f of ['title','company','summary','requirements'])assert.ok(j[f].length<=10000);
}
console.log(`Validated ${d.jobs.length} sourced listings in ${file}.`);
