const assert=require('node:assert/strict'),R=require('../src/save-reader.js');
const enc=new TextEncoder();
let j=R.inspect(enc.encode(JSON.stringify({format:'leonida-progress-v1',foundIds:['a','a','bad'],savedIds:['ride','a'],chapter:2,overallPercent:24.4,storyPercent:101})));
assert.deepEqual(j.foundIds,['a','bad']);assert.equal(j.story,null);
let v=R.preview(j,new Set(['a','ride']),{}, {a:true},new Set(['a']));
assert.equal(v.newFound,1);assert.equal(v.newSaved,1);assert.equal(v.unmatched,1);assert.equal(v.chapter,2);
assert.throws(()=>R.inspect(enc.encode('{"foo":1}')),/not recognized/);
assert.throws(()=>R.inspect(enc.encode('not a save')),/Unknown/);
assert.throws(()=>R.inspect(enc.encode('SARC0000')),/packed/);
let header=new Uint8Array(0x180),dv=new DataView(header.buffer);header.set(enc.encode('ASAV'));dv.setUint32(4,2,true);dv.setUint32(8,1,true);header.set(enc.encode('SARC0001'),0x128);dv.setUint32(0x154,((64<<25)|(32<<18))>>>0,true);
let meta=R.inspect(header);assert.equal(meta.overall,50.4);assert.equal(meta.story,25.2);assert.deepEqual(meta.foundIds,[]);
let doc={CodeSaveBlocks:[{a:1}],ScriptSaveBlocks:[{b:2}]};
let body=enc.encode(JSON.stringify(doc));let start=64;let raw=new Uint8Array(start+body.length+4);let z=new DataView(raw.buffer);raw.set(enc.encode('JSAV'));z.setUint32(4,3,true);z.setUint32(8,1,true);z.setUint32(12,1,true);z.setUint32(28,start+20,true);z.setUint32(32,7,true);z.setUint32(48,start+47,true);z.setUint32(52,1,true);raw.set(body,start);
let parsed=R.inspect(raw);assert.equal(parsed.kind,'Decoded JSAV v3');assert.equal(parsed.blockCount,2);assert.deepEqual(parsed.foundIds,[]);
z.setUint32(28,99999,true);assert.throws(()=>R.inspect(raw),/bounds/);
let native=R.inspect(enc.encode(JSON.stringify(doc)));assert.equal(native.blockCount,2);assert.equal(native.overall,null);
let collectibles={CodeSaveBlocks:[{'$0x7a47cb05':{'$0x45a134ec':{'$0xe4fcc5fa':{items:[{hash:'0x123',key:1,stateFlags:1},{hash:'0x124',key:2,stateFlags:0},{hash:'0x125',key:3,stateFlags:1},{stateFlags:1}]}}}},{other:{hash:'0x234',key:1,stateFlags:1}}],ScriptSaveBlocks:[]};
assert.equal(R.inspect(enc.encode(JSON.stringify(collectibles))).nativeFound,2);
assert.equal(R.inspect(enc.encode(JSON.stringify(doc))).nativeFound,null);
// Parallel arrays observed in a real decoded save, with synthetic values.
const arr=$data=>({$data});
const realShape={CodeSaveBlocks:[
 {'$0x7a47cb05':{'$0xe4fcc5fa':{'$0xbc515b02':{'$0x2c99b768':arr([12,13,14,15]),'$0xa7cc5745':arr([0,0,0,1]),'$0xcab27d5f':arr([1,5,0,1])}}}},
 {'$0x7a47cb05':{'$0x0635cbd9':{'$0x50983a95':arr([0xd3526971]),'$0x592f1d24':arr([0,0xae6e9c22]),'$0xe93457ea':arr([0x5b5eeffe]),'$0x0d49085d':{'$0x92f37a48':arr([0,0]),'$0x4d20ff5b':arr([0,1]),'$0x46be9d78':arr([0,0]),'$0x450ce2f0':arr([23.456,60.789])}}}}
],ScriptSaveBlocks:[{'$0x24d043f2':{'$0x5299e475':{'$0x45a134ec':{'$0x7ed0c5af':[{'$0xea0ddfb4':{$data:'0x00000012'},'$0x56a4ee91':1},{'$0xea0ddfb4':{$data:'0x00000013'},'$0x56a4ee91':2}]}}}}]};
const observed=R.inspect(enc.encode(JSON.stringify(realShape)));
assert.equal(observed.overall,23.46);assert.equal(observed.story,60.79);assert.equal(observed.nativeFound,2);assert.equal(observed.nativeFlagged,3);assert.equal(observed.nativeTotal,4);assert.equal(observed.missionRecords,1);assert.deepEqual(observed.nativeHashes,[12]);
const mapping=new Map([[12,'doubloon-001'],[13,'doubloon-002'],[15,'doubloon-003']]);
const known=new Set(mapping.values());
assert.deepEqual(R.preview(observed,known,{}, {},known,mapping).matched,['doubloon-001']);
const dup=realShape.CodeSaveBlocks[0]['$0x7a47cb05']['$0xe4fcc5fa'];
dup['$0xa474d047']={'$0x2c99b768':arr([12]),'$0xa7cc5745':arr([0]),'$0xcab27d5f':arr([1])};
assert.deepEqual(R.inspect(enc.encode(JSON.stringify(realShape))).nativeHashes,[]);
const portable=R.inspect(enc.encode(JSON.stringify({format:'leonida-progress-v1',overallPercent:23.46,storyPercent:60.79,nativeStats:{nativeTotal:4,nativeFlagged:3,nativeFound:2,missionRecords:1}})));
assert.equal(portable.nativeTotal,4);assert.equal(portable.missionRecords,1);
console.log('Save-reader tests passed: exact IDs, invalid inputs, ASAV metadata, decoded JSAV, native JSON, corrupt index.');

// Known native scan state versus an unclassified timestamped state. Synthetic records only.
const crosswalk=require('../src/native-pin-crosswalk.json');
assert.equal(crosswalk.length,159);
assert.equal(new Set(crosswalk.map(r=>r.hash)).size,159);
const scan=crosswalk.find(r=>r.type==='scan'),coin=crosswalk.find(r=>r.type==='doubloon');
const collect=(hashes,keys,flags,x1,x2)=>({'$0x2c99b768':arr(hashes),'$0xa7cc5745':arr(keys),'$0xcab27d5f':arr(flags),'$0x69e24cfe':arr(x1),'$0x9607f9af':arr(x2)});
const scanBlock={'$0xbc515b02':collect([scan.hash,coin.hash,44],[100,150,200],[5,5,5],[0,1,0],[0,0,0])};
const scanDoc={CodeSaveBlocks:[{'$0x7a47cb05':{'$0xe4fcc5fa':scanBlock}}],ScriptSaveBlocks:[]};
const read=o=>R.inspect(enc.encode(JSON.stringify(o)));
const observedScan=read(scanDoc);
assert.equal(observedScan.scanFound,1);
assert.deepEqual(observedScan.nativeScanHashes,[scan.hash]);assert.deepEqual(observedScan.nativeDoubloonHashes,[coin.hash]);
const map2=new Map([[scan.hash,{id:scan.id,type:'scan'}],[coin.hash,{id:coin.id,type:'doubloon'}],[44,{id:'unknown',type:'scan'}]]);
const known2=new Set([scan.id,coin.id,'unknown']);
assert.deepEqual(new Set(R.preview(observedScan,known2,{}, {},known2,map2).matched),new Set([scan.id,coin.id]));
scanBlock['$0xa474d047']=collect([scan.hash],[100],[5],[0],[0]);
assert.deepEqual(read(scanDoc).nativeScanHashes,[]);
scanBlock['$0xbc515b02']=collect([scan.hash,coin.hash],[0,100],[5,5],[0,0],[0,0]);
delete scanBlock['$0xa474d047'];
assert.deepEqual(read(scanDoc).nativeScanHashes,[]);assert.deepEqual(read(scanDoc).nativeDoubloonHashes,[]);
// Native Stats_2 checklist and safe portable summary validation.
assert.deepEqual(observed.checklist,[{key:'story',percent:60.79,count:null,counterSource:'none'}]);
const normalized=read({format:'leonida-progress-v1',nativeStats:{checklist:[{key:'story',percent:60.785},{key:'banks',percent:101},{key:'unknown_other',percent:20},{key:'gangs',percent:25},{key:'gangs',percent:25},{key:'weapons',percent:100,count:52,counterSource:'saved'}]}});
assert.deepEqual(normalized.checklist,[{key:'story',percent:60.79,count:null,counterSource:'none'},{key:'weapons',percent:100,count:52,counterSource:'saved'}]);
console.log('V2.2 tests passed: category-specific scan and doubloon matches, duplicates, missing time/tuple, full schema and portable filtering.');
