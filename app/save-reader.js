/* Local, read-only save inspector. No decrypting, uploads or save modification.
 * Format references: https://projects.ethanaldrich.net/gta6-save-editor/FORMAT.txt.html
 * https://github.com/luizwidmer/palmetto/blob/main/docs/saves.md
 * Checklist field identifiers and scan-family research: Save Garage (NotHGM) and Chockfreak, issue 505.
 * This is an independent read-only implementation. No Save Garage code or assets are included.
 */
(function(root){
  'use strict';
  const MAX=32*1024*1024, MAX_IDS=30000;
  const decoder=new TextDecoder('utf-8',{fatal:true});
  const ascii=(a,n)=>String.fromCharCode(...a.subarray(0,n));
  const percent=(x)=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=100?x:null;
  const cleanName=s=>String(s??'').replace(/[\x00-\x1f\x7f]/g,'').slice(0,100);
  const ids=x=>Array.isArray(x)?[...new Set(x.filter(v=>typeof v==='string'&&v.length<180).slice(0,MAX_IDS))]:[];
  // Documented case-sensitive Jenkins one-at-a-time field names.
  function hashName(s,seed=0){
    let h=seed>>>0;for(const c of s){h=(h+c.charCodeAt(0))>>>0;h=(h+(h<<10))>>>0;h=(h^(h>>>6))>>>0}
    h=(h+(h<<3))>>>0;h=(h^(h>>>11))>>>0;h=(h+(h<<15))>>>0;return '$0x'+h.toString(16).padStart(8,'0')
  }
  const uint32=x=>Number.isInteger(x)&&x>=-2147483648&&x<=4294967295?x>>>0:null;
  const countVal=x=>Number.isInteger(x)&&x>=0&&x<=1000000?x:null;
  const roundPercent=x=>percent(x)==null?null:Math.round(x*100)/100;
  const list=(o,k)=>Array.isArray(o?.[k]?.$data)?o[k].$data:null;
  function block(array,tag,wrapper){
    const hits=array.map(o=>o?.[wrapper]?.[tag]).filter(x=>x&&typeof x==='object');
    return hits.length===1?hits[0]:null;
  }
  // BEGIN CHECKLIST SCHEMA — generated from checklist-fields.json
  const CHECKLIST=[{"key":"story","subject":"story","label":"Story progress","group":"Story","target":null},{"key":"optional","subject":"optionaltasks","label":"Optional tasks","group":"Story","target":100,"counter":["sidetaskscompleted",0,"story000"]},{"key":"gangs","subject":"allgangs","label":"Gang operations","group":"Operations","target":39,"counter":["ganglocationscleared","allgangs","story000"]},{"key":"banks","subject":"bankrobbery","label":"Bank jobs","group":"Operations","target":22,"counter":[2233506915,"bankrobbery","story000"]},{"key":"payday","subject":"paydayloanrobbery","label":"Payday loan jobs","group":"Operations","target":7,"counter":[2233506915,"paydayloanrobbery","story000"]},{"key":"smash","subject":"smashngrabsrobbery","label":"Smash 'n' grabs","group":"Operations","target":34,"counter":[2233506915,"smashngrabsrobbery","story000"]},{"key":"stickups","subject":"holdupsrobbery","label":"Stickups","group":"Operations","target":50,"counter":[2233506915,"holdupsrobbery","story000"]},{"key":"narcotics","subject":"solddrugs","label":"Narcotics fenced","group":"Operations","target":100000,"unit":"usd","counter":["lifetimemoneyearned","solddrugs","story000"]},{"key":"jewelry","subject":"soldjewelry","label":"Jewelry fenced","group":"Operations","target":100000,"unit":"usd","counter":["lifetimemoneyearned","soldjewelry","story000"]},{"key":"bills","subject":"soldcash","label":"Marked bills fenced","group":"Operations","target":250000,"unit":"usd","counter":["lifetimemoneyearned","soldcash","story000"]},{"key":"vaults","subject":"bankvaultrobbed","label":"Vaults hit","group":"Operations","target":8,"counter":["robbedvaultsunique",0,"story000"]},{"key":"vehiclesfenced","subject":"soldvehicles","label":"Vehicles fenced","group":"Operations","target":200000,"unit":"usd","counter":["lifetimemoneyearned","soldvehicles","story000"]},{"key":"kenton","subject":"soldkentontreasures","label":"Kenton treasure sets","group":"Collections","target":5,"counter":["numcollected","collectiblesetscompleted","story000"]},{"key":"cards","subject":"soldsportscards","label":"Collectible card sets","group":"Collections","target":15},{"key":"waink","subject":"wainklocations","label":"WAiNK scans","group":"Collections","target":100},{"key":"underwater","subject":1008727698,"label":"Underwater discoveries","group":"Collections","target":33},{"key":"books","subject":"booksandmagazines","label":"Magazines, books and comics","group":"Collections","target":30},{"key":"meditation","subject":"uniquemeditations","label":"Meditations","group":"Activities","target":15,"counter":["uniquemeditations",0,"story000"]},{"key":"unknown_a","subject":1725413853,"label":"Flamingos / playlists (line A)","group":"Collections","target":null},{"key":"unknown_b","subject":1777167035,"label":"Flamingos / playlists (line B)","group":"Collections","target":null},{"key":"styles","subject":"styles","label":"Discovered styles","group":"Collections","target":70},{"key":"races","subject":"uniqueraceswon","label":"Unique races won","group":"Activities","target":30,"counter":["uniqueraceswon",0,"story000"]},{"key":"racechallenges","subject":"racechallenges","label":"Race challenge golds","group":"Activities","target":10,"counter":["numgoldmedals","racechallenges","story000"]},{"key":"ranges","subject":"shootingrangegoldmedals","label":"Shooting range golds","group":"Activities","target":42,"counter":["shootingrangegoldmedals",0,"story000"]},{"key":"arcade","subject":"arcadegameany","label":"Video games played","group":"Activities","target":4,"counter":[1085247178,0,"arcadegameany"]},{"key":"pool","subject":"pool","label":"Pool opponents beaten","group":"Activities","target":5,"counter":["opponentsdefeated","pool","story000"]},{"key":"minigolf","subject":"golfcoursescompleted","label":"Mini golf courses","group":"Activities","target":2,"counter":["golfcoursescompleted",0,"story000"]},{"key":"hoops","subject":"basketballhoopalllocations","label":"Basketball hoops","group":"Activities","target":90,"counter":["hoopscored","basketballhoopalllocations","story000"]},{"key":"drones","subject":"droneracesroutescompleted","label":"Drone time trials","group":"Activities","target":42,"counter":["droneracesroutescompleted",0,"story000"]},{"key":"stunts","subject":"totalstunts","label":"Stunts","group":"Activities","target":300,"counter":["uniquestuntscompleted","totalstunts","story000"]},{"key":"challenges","subject":"challengescompleted","label":"Challenges","group":"Activities","target":70,"counter":["challengescompleted",0,"story000"]},{"key":"bret","subject":2761897259,"label":"Bret target decks","group":"Activities","target":15,"counter":[2761897259,"cs_bret_vogel","story000"]},{"key":"vehicles","subject":"vehiclesdiscovered","label":"Base model vehicles","group":"Compendium","target":200,"counter":["studied",722622767,"story000"]},{"key":"weapons","subject":"weaponsdiscovered","label":"Standard weapons","group":"Compendium","target":50,"counter":["studied",2378744099,"story000"]},{"key":"animals","subject":"animalsdiscovered","label":"Animals","group":"Compendium","target":100,"counter":["studied","animals","story000"]}];
  // END CHECKLIST SCHEMA
  const hashId=x=>typeof x==='string'?parseInt(hashName(x).slice(3),16):uint32(x);
  const SCAN_HASHES=new Set(Array.from({length:146},(_,i)=>parseInt(hashName(String(i+1).padStart(3,'0'),0x73eb3813).slice(3),16)));
  const schemaKeys=new Set(CHECKLIST.map(x=>x.key));
  const validCounter=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=1000000000?x:null;
  function normalizeChecklist(rows){
    if(!Array.isArray(rows))return [];
    const counts=new Map();for(const r of rows)if(r&&schemaKeys.has(r.key))counts.set(r.key,(counts.get(r.key)||0)+1);
    return rows.filter(r=>r&&schemaKeys.has(r.key)&&counts.get(r.key)===1&&percent(r.percent)!=null).map(r=>({key:r.key,percent:Math.round(r.percent*100)/100,count:validCounter(r.count),counterSource:r.counterSource==='saved'?'saved':'none'}));
  }
  function completionStats(code){
    // Inspect Stats_2 directly. Parallel name tables and value columns; no save writes.
    const b=block(code,'$0x0635cbd9','$0x7a47cb05');
    const m=list(b,'$0x50983a95'),s=list(b,'$0x592f1d24'),scope=list(b,'$0xe93457ea');
    if(![m,s,scope].every(Array.isArray))return {overall:null,story:null,checklist:[]};
    const readRows=[];
    for(const [k,f] of Object.entries(b)){
      if(!f||typeof f!=='object'||Array.isArray(f))continue;
      const mi=list(f,'$0x92f37a48'),si=list(f,'$0x4d20ff5b'),sc=list(f,'$0x46be9d78'),v=list(f,'$0x450ce2f0');
      if(![mi,si,sc,v].every(Array.isArray)||![mi,si,sc].every(x=>x.length===v.length))continue;
      for(let i=0;i<v.length;i++){
        const metric=uint32(m[mi[i]]),subject=uint32(s[si[i]]),owner=uint32(scope[sc[i]]);
        if(metric==null||subject==null||owner==null||typeof v[i]!=='number'||!Number.isFinite(v[i]))continue;
        readRows.push({metric,subject,owner,value:v[i],isFloat:k==='$0x0d49085d'});
      }
    }
    const value=(metric,subject,owner,asFloat=false)=>{
      const a=hashId(metric),b=hashId(subject),c=hashId(owner);
      const rows=readRows.filter(r=>r.metric===a&&r.subject===b&&r.owner===c&&(!asFloat||r.isFloat));
      return rows.length===1?rows[0].value:null;
    };
    const overall=roundPercent(value(0xd3526971,0,0x5b5eeffe,true));
    const checklist=CHECKLIST.map(d=>{
      const pct=roundPercent(value(0xd3526971,d.subject,0x5b5eeffe,true));
      if(pct==null)return null;
      const count=d.counter?validCounter(value(...d.counter)):null;
      return {key:d.key,percent:pct,count,counterSource:count!=null?'saved':'none'}
    }).filter(Boolean);
    return {overall,story:checklist.find(r=>r.key==='story')?.percent??null,checklist};
  }
  function missionEntries(script){
    const b=block(script,'$0x5299e475','$0x24d043f2');
    const rows=b?.['$0x45a134ec']?.['$0x7ed0c5af'];
    if(!Array.isArray(rows))return null;
    const found=new Set();
    for(const r of rows)if(r?.['$0x56a4ee91']===1){
      const h=r['$0xea0ddfb4']?.$data;
      if(typeof h!=='string'||!/^0x[0-9a-f]{1,8}$/i.test(h))return null;
      found.add(parseInt(h,16)>>>0);
    }
    return found.size;
  }
  function collectedEntries(code){
    const empty={nativeFound:null,nativeFlagged:null,nativeTotal:null,nativeHashes:[],nativeScanHashes:[],nativeDoubloonHashes:[],scanFound:null};
    const native=block(code,'$0xe4fcc5fa','$0x7a47cb05');
    const groupKeys=['$0xbc515b02','$0xa474d047'];
    if(native&&groupKeys.some(k=>native[k]!=null)){
      const records=[];
      for(const k of groupKeys){
        if(native[k]==null)continue;
        const g=native[k],hashes=list(g,'$0x2c99b768'),keys=list(g,'$0xa7cc5745'),flags=list(g,'$0xcab27d5f');
        if(![hashes,keys,flags].every(Array.isArray)||hashes.length!==flags.length||keys.length!==flags.length)return empty;
        for(let i=0;i<flags.length;i++){
          const hash=uint32(hashes[i]),flag=flags[i];if(hash==null||!Number.isInteger(flag)||flag< -128||flag>255)return empty;
          records.push({hash,key:keys[i],flag,extra1:list(g,'$0x69e24cfe')?.[i],extra2:list(g,'$0x9607f9af')?.[i]});
        }
      }
      const counts=new Map();for(const r of records)counts.set(r.hash,(counts.get(r.hash)||0)+1);
      const unique=r=>counts.get(r.hash)===1;
      const hasTime=r=>typeof r.key==='number'&&Number.isFinite(r.key)&&r.key>0;
      // The scan-family flag 5 + timestamp is documented by before/after gameplay comparisons.
      const scans=records.filter(r=>unique(r)&&SCAN_HASHES.has(r.hash)&&r.flag===5&&hasTime(r));
      // For mapped doubloons only, accept the documented pickup tuple as an additional recorded state.
      const doubloons=records.filter(r=>unique(r)&&r.flag===5&&hasTime(r)&&r.extra1===1&&r.extra2===0);
      return {nativeFound:records.filter(r=>r.flag===1).length,nativeFlagged:records.filter(r=>r.flag!==0).length,nativeTotal:records.length,scanFound:records.some(r=>SCAN_HASHES.has(r.hash))?scans.length:null,
        nativeHashes:records.filter(r=>r.flag===1&&r.key===0&&unique(r)).map(r=>r.hash),nativeScanHashes:scans.map(r=>r.hash),nativeDoubloonHashes:doubloons.map(r=>r.hash)};
    }
    // Also recognize the documented named/row-oriented export format.
    const queue=[code],blocks=[];
    while(queue.length){const o=queue.pop();if(!o||typeof o!=='object')continue;
      for(const [k,v] of Object.entries(o)){
        if(['Collectibles_2','$0xe4fcc5fa','0xe4fcc5fa','e4fcc5fa','#e4fcc5fa'].includes(k)){if(v&&typeof v==='object')blocks.push(v)}
        else if(v&&typeof v==='object')queue.push(v)
      }
    }
    if(blocks.length!==1)return empty;
    let count=0,records=0,flagged=0;const items=[blocks[0]];
    const field=(o,s)=>Object.hasOwn(o,s)?o[s]:o[hashName(s)];
    while(items.length){const o=items.pop();if(!o||typeof o!=='object')continue;
      const flag=field(o,'stateFlags'),hash=field(o,'hash'),key=field(o,'key');
      if(Number.isInteger(flag)&&hash!=null&&(key!=null||o.$key!=null)){records++;if(flag===1)count++;if(flag!==0)flagged++}
      else for(const v of Object.values(o))if(v&&typeof v==='object')items.push(v)
    }
    return records?{...empty,nativeFound:count,nativeFlagged:flagged,nativeTotal:records}:empty;
  }
  function normalize(o){
    if(!o||typeof o!=='object'||Array.isArray(o))throw new Error('Expected a JSON object.');
    if(o.format==='leonida-progress-v1'||o.companionProgress?.format==='leonida-progress-v1'){
      const a=o.companionProgress||o, ns=a.nativeStats||{};return{kind:'Companion Progress JSON',checklist:normalizeChecklist(ns.checklist),scanFound:countVal(ns.scanFound),nativeFound:countVal(ns.nativeFound),nativeFlagged:countVal(ns.nativeFlagged),nativeTotal:countVal(ns.nativeTotal),missionRecords:countVal(ns.missionRecords),blockCount:countVal(ns.blockCount),exact:true,foundIds:ids(a.foundIds),savedIds:ids(a.savedIds),chapter:Number.isInteger(a.chapter)&&a.chapter>=1&&a.chapter<=5?a.chapter:null,overall:percent(a.overallPercent),story:percent(a.storyPercent),note:'Restored portable progress. Only unique known pin IDs can be merged; imported cached game statistics remain separate from the checklist.'}
    }
    if(Array.isArray(o.CodeSaveBlocks)&&Array.isArray(o.ScriptSaveBlocks)){
      const progress=completionStats(o.CodeSaveBlocks),collect=collectedEntries(o.CodeSaveBlocks);
      return{kind:'Decoded GTA VI JSON',...progress,...collect,missionRecords:missionEntries(o.ScriptSaveBlocks),blockCount:o.CodeSaveBlocks.length+o.ScriptSaveBlocks.length,codeCount:o.CodeSaveBlocks.length,scriptCount:o.ScriptSaveBlocks.length,foundIds:[],savedIds:[],chapter:null,note:'Game percentages are read from the save, not recalculated from map pins. Only unique mapped doubloons and WAiNK scan records with documented state patterns are eligible to mark locations. Other nonzero states remain unclassified.'}
    }
    throw new Error('This JSON format is not recognized. Use a decoded JSAV save / native JSON body, or the documented companion-progress export.');
  }
  function inspect(input){
    let a=input instanceof Uint8Array?input:new Uint8Array(input);
    if(!a.length||a.length>MAX)throw new Error('Choose a nonempty file under 32 MB.');
    const magic=ascii(a,4),v=new DataView(a.buffer,a.byteOffset,a.byteLength);
    if(magic==='JSAV'){
      if(a.length<16||v.getUint32(4,true)!==3)throw new Error('Unsupported JSAV version. A decoded JSAV v3 file is required.');
      const c=v.getUint32(8,true),s=v.getUint32(12,true),n=c+s,end=16+n*20,body=(end+15)&~15;
      if(n<1||n>50000||body>=a.length||end<16)throw new Error('Invalid JSAV index.');
      for(let i=0;i<n;i++){let row=16+20*i,off=v.getUint32(row+12,true),len=v.getUint32(row+16,true);if(off<body||len===0||off+len>a.length)throw new Error('Invalid JSAV block bounds.')}
      let z=a.length;while(z>body&&a[z-1]===0)z--;
      let o;try{o=JSON.parse(decoder.decode(a.subarray(body,z)).trim())}catch(e){throw new Error('The decoded JSAV body is not valid JSON. The save may still be packed or use a different layout.')}
      const out=normalize(o);if(out.kind!=='Decoded GTA VI JSON'||out.codeCount!==c||out.scriptCount!==s)throw new Error('JSAV block counts do not match its JSON body.');
      out.kind='Decoded JSAV v3';return out;
    }
    if(magic==='ASAV'){
      if(a.length<0x170||v.getUint32(4,true)!==2||v.getUint32(8,true)!==1)throw new Error('Unsupported ASAV header. Please provide decoded JSAV v3 or exported JSON.');
      const w=v.getUint32(0x154,true),overall=((w>>>25)&127)*100/127,story=((w>>>18)&127)*100/127;
      const name=new TextDecoder('utf-16le').decode(a.subarray(0x28,0x128)).split('\0')[0];
      const slot=new TextDecoder('utf-8').decode(a.subarray(0x128,0x148)).split('\0')[0];
      if(!/^SARC\d{4}$|^memory\.dat$/i.test(slot))throw new Error('ASAV story slot label not recognized.');
      return{kind:'ASAV v2 story header (read-only)',label:cleanName(name),slot:cleanName(slot),overall:Math.round(overall*10)/10,story:Math.round(story*10)/10,foundIds:[],savedIds:[],chapter:null,note:'Approximate percentages from the documented load-menu header. The native body was not decoded, and no checklist items can be inferred from these totals.'}
    }
    if(magic==='PK\x03\x04')throw new Error('Extract your decrypted ZIP first, then choose the decoded JSAV or JSON file. ZIP import is not supported yet.');
    if(magic==='SARC'||magic==='SLAY')throw new Error('This appears to be a packed save, not a decoded JSAV. Use a decrypted/decoded JSAV v3 file or a JSON export. No decryption occurs in Leonida.');
    let o;try{o=JSON.parse(decoder.decode(a).replace(/^\uFEFF/,'').trim())}catch(e){throw new Error('Unknown or still-encrypted file. No progress was changed.')}
    return normalize(o);
  }
  function preview(data,known,found,saved,trackable=known,nativeMap=new Map()){
    const mapIds=(hashes,type)=>(hashes||[]).map(h=>{const hit=nativeMap.get(h);return typeof hit==='string'?(type==='doubloon'?hit:null):hit?.type===type?hit.id:null}).filter(id=>typeof id==='string'&&trackable.has(id));
    const mapped=[...mapIds(data.nativeHashes,'doubloon'),...mapIds(data.nativeDoubloonHashes,'doubloon'),...mapIds(data.nativeScanHashes,'scan')];
    const matching=[...new Set([...data.foundIds.filter(id=>trackable.has(id)),...mapped])],bookmarks=data.savedIds.filter(id=>known.has(id));
    return{...data,matched:matching,bookmarks,newFound:matching.filter(id=>!found[id]).length,newSaved:bookmarks.filter(id=>!saved[id]).length,unmatched:data.foundIds.filter(id=>!trackable.has(id)).length+data.savedIds.length-bookmarks.length,nativeMatched:new Set(mapped).size}
  }
  const API={inspect,preview,checklistFields:CHECKLIST.map(({key,label,group,target,unit})=>({key,label,group,target,unit}))};if(typeof module!=='undefined'&&module.exports)module.exports=API;else root.LeonidaSave=API
})(typeof window!=='undefined'?window:globalThis);
