/* Leonida Companion V2.5: on-phone or desktop read-only PS5 transfer + GarlicSaves. */
(function(root){
 'use strict';
 const API='./api/garlic/',MAX=64*1024*1024;
 let nativeToken='';
 try{
   const u=new URL(root.location.href),token=u.searchParams.get('native');
   if(token&&/^[A-Za-z0-9_-]{40,80}$/.test(token)){
     nativeToken=token;root.sessionStorage.setItem('leo-native-token',token);
     u.searchParams.delete('native');root.history.replaceState(null,'',u.pathname+u.search+u.hash);
   }else nativeToken=root.sessionStorage.getItem('leo-native-token')||'';
 }catch{}
 const phone=!!nativeToken;
 const docs='https://www.garlicsaves.com/api/docs?lang=en';
 const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const localAddress=(value)=>{
   try{
     const u=new URL(value);
     if(!['http:','https:'].includes(u.protocol)||u.username||u.password||u.pathname!=='/'||u.search||u.hash)return null;
     const h=u.hostname,parts=h.split('.').map(Number),ipv4=/^\d{1,3}(\.\d{1,3}){3}$/.test(h)&&parts.every(p=>p>=0&&p<=255);
     if(h==='localhost'||(ipv4&&(parts[0]===127||parts[0]===10||parts[0]===192&&parts[1]===168||parts[0]===172&&parts[1]>=16&&parts[1]<=31)))return u.href;
     return null;
   }catch{return null;}
 };
 const fileSize=n=>n>=1048576?(n/1048576).toFixed(1)+' MB':Math.ceil(n/1024)+' KB';
 async function call(path,{method='GET',body,binary=false}={}){
   const headers={'X-Leonida-Request':'1'};if(phone)headers['X-Leonida-Native']=nativeToken;
   if(body&&!(body instanceof FormData)){headers['Content-Type']='application/json';body=JSON.stringify(body)}
   const r=await fetch(API+path,{method,body,headers,credentials:'same-origin',cache:'no-store',redirect:'error'});
   if(binary&&r.ok)return r.blob();
   let parsed;try{parsed=await r.json()}catch{throw new Error(phone?'The phone networking engine is not responding. Restart Leonida.':'Install the native phone app or start the optional desktop bridge.')}
   if(!r.ok)throw new Error(parsed.error||'The save bridge returned an error.');
   return parsed;
 }
 function mount(host,previewFile){
   if(!host)return;
   let mode='garlic',state=null,challenge=null,job=null,tm=null,psState=null,nativeInfo=null,alive=()=>document.contains(host),busy=false;
   host.innerHTML=`<section class="garage-hub"><div class="garage-heading"><span class="garage-glyph" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="3" y="3" width="18" height="18" rx="4"/><path d="M7 3v6h10V3M7 21v-7h10v7M14 6h1"/></svg></span><div><h3>Save Tools</h3><p>Console transfer &amp; decryption</p></div></div><div class="garage-tabs" role="group" aria-label="Save tool"><button data-mode="garlic" aria-pressed="true">GarlicSaves</button><button data-mode="ps5" aria-pressed="false">PS5 Wi-Fi</button><button data-mode="xbox" aria-pressed="false">Xbox Cloud</button></div><div class="garage-notice" role="status" id="garage-notice"></div><div id="garage-view"></div><div class="garage-links"><a href="https://github.com/earthonion/GarlicTransfer" target="_blank" rel="noopener noreferrer">Transfer engine source</a><a href="${docs}" target="_blank" rel="noopener noreferrer">GarlicSaves API</a></div></section>`;
   const q=id=>host.querySelector(id),notice=(m,kind='')=>{if(!alive())return;const e=q('#garage-notice');if(e){e.textContent=m;e.dataset.kind=kind}};
   function stop(){if(tm!==null)clearTimeout(tm);tm=null}
   function schedule(fn,ms){stop();if(alive())tm=setTimeout(()=>{if(alive())fn()},ms)}
   const safeAction=(btn,fn)=>{if(btn)btn.onclick=async()=>{if(busy)return;busy=true;btn.disabled=true;try{await fn()}catch(e){notice(e.message,'error')}finally{busy=false;if(alive()&&document.contains(btn))btn.disabled=btn.id==='garage-decrypt'&&['queued','running'].includes(job)}}};
   async function refresh(){
     stop();
     try{if(phone)nativeInfo=await call('native/status');state=await call('session');if(!alive())return;if(state?.available!==true)throw Error('Bridge unavailable.');challenge=state.challenge||null;job=state.job||null;render();if(challenge&&mode==='garlic')schedule(pollAuth,challenge.interval*1000);else if(job&&job!=='failed'&&mode==='garlic')schedule(pollJob,250);else if(mode==='ps5'&&state&&!state.locked)schedule(pollPS,100)}catch(e){state=null;render();notice(phone?'Phone networking unavailable. Restart Leonida.':'Direct PS5 connection requires the installed Leonida app or desktop bridge. Decrypted file import still works.','warning')}
   }
   const setupText=phone
     ?'<p>Restart the installed Leonida app to reconnect to its on-phone engine. No computer is required.</p>'
     :'<p>For direct phone-to-PS5 transfer, use the installed Leonida V2.5 iOS app. This browser edition cannot open the required console sockets. Alternatively, run the optional desktop bridge (<code>python3 server/garlic_bridge.py</code>) and open Leonida from that server.</p>';
   function render(){
     if(!alive())return;
     host.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));
     const view=q('#garage-view');if(!view)return;
     if(mode!=='garlic'){renderConsole(view);return;}
     if(!state){view.innerHTML=`<div class="garage-card"><h4>Connect GarlicSaves</h4>${setupText}<button id="garage-retry" class="garage-secondary">Retry bridge</button><a class="garage-secondary garage-action" href="https://www.garlicsaves.com/" target="_blank" rel="noopener noreferrer">Open GarlicSaves website</a></div>`;safeAction(q('#garage-retry'),refresh);return;}
     if(state.locked){view.innerHTML='<div class="garage-card"><h4>Unlock local bridge</h4><p>Enter the access code shown in the computer terminal. It is not your GarlicSaves password.</p><input id="garage-code" type="password" autocomplete="off" aria-label="Local access code" placeholder="Local access code"><button id="garage-unlock" class="garage-primary">Unlock bridge</button></div>';safeAction(q('#garage-unlock'),async()=>{await call('unlock',{method:'POST',body:{code:q('#garage-code').value}});notice('Local bridge unlocked.');await refresh()});return;}
     if(!state.connected){
       if(challenge){
         const url=challenge.verification_uri;let href=null;try{let u=new URL(url);if(u.protocol==='https:'&&['garlicsaves.com','www.garlicsaves.com'].includes(u.hostname)&&!u.username&&!u.password)href=u.href}catch{}
         view.innerHTML=`<div class="garage-card"><span class="garage-status"><span class="garage-dot waiting"></span> Waiting for authorization</span><h4>Approve Leonida Companion</h4><div class="garage-code">${esc(challenge.user_code)}</div><p>Open GarlicSaves, sign in there and approve this code. Leonida never asks for your password.</p>${href?`<a class="garage-primary garage-action" href="${esc(href)}" target="_blank" rel="noopener noreferrer">Approve on GarlicSaves</a>`:''}<button class="garage-secondary" id="garage-cancel">Cancel authorization</button></div>`;
         safeAction(q('#garage-cancel'),async()=>{stop();await call('disconnect',{method:'POST',body:{}});challenge=null;await refresh()});return;
       }
       view.innerHTML='<div class="garage-card"><h4>Connect GarlicSaves</h4><p>Authorize your personal GarlicSaves account. Its official decryption service processes files you explicitly select.</p><button id="garage-connect" class="garage-primary">Connect account</button></div>';
       safeAction(q('#garage-connect'),async()=>{challenge=await call('connect',{method:'POST',body:{}});notice('Approval required.');render();schedule(pollAuth,challenge.interval*1000)});return;
     }
     view.innerHTML=`<div class="garage-card garage-account"><span class="garage-status"><span class="garage-dot"></span> Connected as ${esc(state.username||'GarlicSaves user')}</span><button id="garage-disconnect" class="garage-text">Disconnect</button></div><div id="garage-job"></div><div id="garage-upload" class="garage-card"><h4>Decrypt encrypted save</h4><p>Select a ZIP containing the encrypted save and sealed-key file, or select the two files together. Limit 64 MB.</p><label class="garage-file">Choose encrypted files<input id="garage-files" type="file" multiple aria-label="Choose encrypted PS5 save files"></label><div id="garage-file-names" class="garage-file-names">No files selected</div><label class="garage-consent"><input id="garage-consent" type="checkbox"> I authorize sending these selected files to GarlicSaves for decryption.</label><button id="garage-decrypt" class="garage-primary" disabled>Decrypt with GarlicSaves</button><p class="garage-note">The original is not modified. A service job may count toward your account limits.</p></div>`;
     safeAction(q('#garage-disconnect'),async()=>{stop();await call('disconnect',{method:'POST',body:{}});notice('Disconnected locally. Temporary credentials and results cleared; manage installation authorization on GarlicSaves.');state=null;challenge=null;job=null;await refresh()});
     const files=q('#garage-files'),consent=q('#garage-consent'),submit=q('#garage-decrypt');
     function update(){const all=[...files.files];const valid=all.length===1&&all[0].name.toLowerCase().endsWith('.zip')||all.length===2&&all.filter(f=>f.name.toLowerCase().endsWith('.bin')).length===1;const sum=all.reduce((n,f)=>n+f.size,0);q('#garage-file-names').textContent=all.length?all.map(f=>f.name+' · '+fileSize(f.size)).join(' | '):'No files selected';submit.disabled=!valid||!consent.checked||sum>MAX||sum===0||['queued','running'].includes(job)}
     files.onchange=update;consent.onchange=update;update();
     safeAction(submit,async()=>{const all=[...files.files];if(!consent.checked||!all.length||['queued','running'].includes(job))throw Error('Select files and approve the transfer first, and wait for any active job.');let form=new FormData();all.forEach(f=>form.append('files',f,f.name));notice('Submitting selected files to GarlicSaves…');const returned=await call('decrypt',{method:'POST',body:form});job=returned.status;files.value='';consent.checked=false;notice('GarlicSaves job created.');renderJob(returned);update();schedule(pollJob,3000)});
     if(job)renderJob({status:job});
   }
   async function pollAuth(){
     try{const r=await call('authorize',{method:'POST',body:{}});if(!alive()||mode!=='garlic')return;if(r.status==='connected'){notice('GarlicSaves authorized.');await refresh()}else schedule(pollAuth,(r.interval||3)*1000)}
     catch(e){challenge=null;notice(e.message,'error');await refresh()}
   }
   function renderJob(data){
     const el=q('#garage-job');if(!el)return;
     if(data.status==='done'&&Array.isArray(data.slots)){
       el.innerHTML=`<div class="garage-card"><h4>Decryption complete</h4><p>${data.slots.length?'Choose a decoded save to preview in Leonida.':'No supported decoded JSAV/ASAV or JSON was recognized. Download the result for offline inspection; PS5 container decryption does not necessarily decode the game’s inner save format.'}</p>${data.slots.map(r=>`<button class="garage-slot" data-slot="${esc(r.id)}" data-filename="${esc(r.name)}"><span>${esc(r.name)}</span><small>${fileSize(r.size)} · Preview</small></button>`).join('')}<button class="garage-secondary" id="garage-download">Download decrypted result</button></div>`;
       el.querySelectorAll('[data-slot]').forEach(b=>safeAction(b,async()=>{notice('Preparing save preview…');const blob=await call('slot/'+encodeURIComponent(b.dataset.slot),{binary:true});await previewFile(new File([blob],b.dataset.filename));notice('Check the import preview before applying.');document.getElementById('import-status')?.scrollIntoView?.({block:'center',behavior:'smooth'});}));
       safeAction(q('#garage-download'),async()=>{const blob=await call('result',{binary:true});const magic=new Uint8Array(await blob.slice(0,4).arrayBuffer()),fn='garlicsaves-decrypted-result'+(magic[0]===80&&magic[1]===75?'.zip':'.bin'),dl=window.claude?await claude.use('downloads').catch(()=>null):null;if(dl){try{await dl.save({filename:fn,data:blob});notice('Result saved.')}catch(e){notice('Result not saved.')}return}if(window.claude){notice('Downloads are not available here.');return}const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=fn;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)});return;
     }
     if(data.status==='failed'){el.innerHTML='<div class="garage-card garage-error"><h4>Decryption failed</h4><p>Check the encrypted save and sealed-key pair, or account job permissions. Your original remains unchanged.</p></div>';return}
     if(data.status==='done'){el.innerHTML='<div class="garage-card"><h4>Retrieving decrypted output…</h4></div>';return}
     el.innerHTML=`<div class="garage-card"><div class="garage-status"><span class="garage-dot waiting"></span> ${data.status==='running'?'Decrypting…':'Waiting in queue…'}</div>${Number.isInteger(data.queue_position)?`<p>Queue position ${data.queue_position}${Number.isInteger(data.queue_total)?' / '+data.queue_total:''}</p>`:''}<button class="garage-secondary" id="garage-check-job">Refresh status</button><p class="garage-note">Disconnecting clears the local session, but does not cancel a job already submitted to GarlicSaves.</p></div>`;
     safeAction(q('#garage-check-job'),pollJob);
   }
   async function pollJob(){
     try{const r=await call('job');if(!alive()||mode!=='garlic')return;job=r.status;renderJob(r);const files=q('#garage-files');if(files)files.dispatchEvent(new Event('change'));if(['queued','running'].includes(job))schedule(pollJob,5000);else notice(job==='done'?'Decryption complete. Review the result.':'Decryption failed.',job==='done'?'':'error')}
     catch(e){notice(e.message,'error');if(alive()&&mode==='garlic'&&q('#garage-job')){const el=q('#garage-job');el.innerHTML='<div class="garage-card"><p>Status unavailable; an existing job may still be active.</p><button id="garage-check-job" class="garage-secondary">Check status</button></div>';safeAction(q('#garage-check-job'),pollJob)}}
   }
   function showGarlic(){mode='garlic';stop();render();refresh()}
   function renderPS(view){
     if(!state||state.locked){view.innerHTML='<div class="garage-card"><h4>'+(phone?'Phone networking unavailable':'Use the installed app for direct Wi-Fi')+'</h4>'+setupText+'<button class="garage-primary" id="ps-auth">Open GarlicSaves setup</button></div>';q('#ps-auth').onclick=showGarlic;return}
     if(!psState){view.innerHTML='<div class="garage-card"><p>Checking local PS5 transfer engine…</p></div>';return}
     const active=['connecting','approval','catalog','downloading','closing'].includes(psState.state);
     const icon='<svg class="ps-console-icon" width="34" height="34" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="M9 3 13 5v22l-4 2zM23 3l-4 2v22l4 2z"/><rect x="13" y="5" width="6" height="22" rx="1.5"/><path d="M15 9h2m-2 3h2m-3 17h4M4 8q-4 8 0 16M28 8q4 8 0 16"/></svg>';
     let html='<div class="garage-card ps-hero"><div class="ps-title">'+icon+'<div><h4>PlayStation 5</h4><p>Direct Wi-Fi / LAN · read-only</p></div></div><span class="garage-status"><span class="garage-dot '+(active?'waiting':'')+'"></span>'+(psState.engine?(phone?'On-phone engine available':'Desktop engine available'):'Engine setup required')+'</span></div>';
     if(!psState.engine){html+=phone
       ?'<div class="garage-card"><h4>Phone engine unavailable</h4><p>This build is missing the embedded transfer engine or a compatible dependency. Rebuild using the V2.5 instructions.</p><button class="garage-secondary" id="ps-retry">Check engine</button></div>'
       :'<div class="garage-card"><h4>Enable desktop transfer</h4><p>Install the independent headless transfer engine once:</p><code>python3 server/setup_ps5.py</code><button class="garage-secondary" id="ps-retry">Check engine</button></div>'}
     if(!state.connected){html+='<div class="garage-card"><h4>Authorize GarlicSaves</h4><p>PS5 transfer uses the authorized PPR service for session keys. Your PSN password is not requested.</p><button class="garage-primary" id="ps-auth">Connect GarlicSaves</button></div>'}
     if(['idle','cancelled','error','finished'].includes(psState.state)&&psState.engine){
       html+='<div class="garage-card"><h4>Find your own PS5</h4><p>Wake your console, sign into PSN and connect it and '+(phone?'your phone':'the Leonida host')+' to the same private network.</p><div class="ps-scan-row">'+(!phone||nativeInfo?.broadcast?'<button class="garage-primary" id="ps-scan">Scan Wi-Fi</button>':'')+'<button class="garage-secondary" id="ps-probe">Check IP</button></div>'+(phone&&!nativeInfo?.broadcast?'<p class="garage-note">On PS5, open Settings → Network → Connection Status → View Connection Status for its IPv4 address. Enter it below to connect directly over Wi-Fi.</p>':'')+'<div id="ps-consoles"></div><label class="garage-label" for="ps-ip">Console IPv4 address</label><input id="ps-ip" inputmode="decimal" placeholder="192.168.1.25" autocomplete="off"><label class="garage-label" for="ps-account">Owner PSN account ID (decimal)</label><input id="ps-account" inputmode="numeric" maxlength="20" placeholder="Unsigned 64-bit ID" autocomplete="off"><details class="garage-steps"><summary>Where to find the account ID</summary><p>Use your own PSN numeric account identifier, not your online name or password. A PS4 USB save account folder can supply the hexadecimal identifier; convert it losslessly to decimal.</p></details><label class="garage-consent"><input id="ps-consent" type="checkbox"> This is my console. I authorize GarlicSaves session-key derivation. Data Transfer can temporarily interrupt the console.</label><button class="garage-primary" id="ps-start" '+(state.connected?'':'disabled')+'>Pair &amp; browse saves</button>'+(state.connected?'':'<p class="garage-note">Connect GarlicSaves above before pairing.</p>')+'</div>';
     }
     if(psState.state!=='idle'&&psState.state!=='cancelled'){
       html+='<div class="garage-card"><h4>Transfer status</h4><div class="garage-status"><span class="garage-dot '+(active?'waiting':'')+'"></span>'+esc(psState.message||psState.state)+'</div>';
       if(psState.progress){const p=psState.progress;html+='<p>'+esc(p.file)+' · '+fileSize(p.received)+' / '+fileSize(p.total)+'</p><progress class="ps-progress" value="'+p.received+'" max="'+Math.max(1,p.total)+'"></progress>'}
       if(psState.state==='ready')html+='<p>Choose one game save group. Only downloads are enabled. Finishing may restart the console.</p>';
       if(psState.state==='ready')html+='<button class="garage-secondary" id="ps-finish">Finish transfer</button>';
       html+='<button class="garage-secondary" id="ps-cancel">'+(['finished','error'].includes(psState.state)?'Clear downloaded session':'Cancel local transfer')+'</button></div>';
     }
     if(psState.entries?.length){html+='<div class="garage-card"><h4>Console saves</h4><p>Title ID · console user · size</p><div class="ps-catalog">'+psState.entries.map(e=>'<button class="garage-slot" data-ps-entry="'+e.id+'" '+(psState.state!=='ready'||e.downloaded||e.size>MAX?'disabled':'')+'><span>'+esc(e.title)+'<small class="ps-owner">'+esc(e.owner)+'</small></span><small>'+fileSize(e.size)+' · '+(e.downloaded?'Received':e.size>MAX?'Over limit':'Download')+'</small></button>').join('')+'</div></div>'}
     if(psState.pairs?.length){html+='<div class="garage-card"><h4>Downloaded encrypted saves</h4><p>Select one save image and its matching sealed key. Nothing is sent to GarlicSaves until you approve.</p><div class="ps-pairs">'+psState.pairs.map((p,i)=>'<label class="garage-consent"><input type="radio" name="ps-pair" value="'+esc(p.id)+'" '+(i===0?'checked':'')+'><span>'+esc(p.name)+' · '+fileSize(p.size)+'</span></label>').join('')+'</div><label class="garage-consent"><input id="ps-decrypt-consent" type="checkbox"> Send this selected pair to GarlicSaves for decryption.</label><button class="garage-primary" id="ps-decrypt" '+(!['ready','finished'].includes(psState.state)?'disabled':'')+'>Decrypt &amp; preview</button></div>'}
     else if(psState.entries?.some(e=>e.downloaded))html+='<div class="garage-card"><p>Download completed, but no matching encrypted save and sealed-key pair within the 64 MB limit was identified. No data is sent automatically.</p></div>';
     view.innerHTML=html;
     if(q('#ps-auth'))q('#ps-auth').onclick=showGarlic;
     const post=(route,body)=>call('ps5/'+route,{method:'POST',body});
     const update=async(next)=>{psState=next;renderPS(view);if(['connecting','approval','catalog','downloading','closing'].includes(next.state))schedule(pollPS,800)};
     async function scan(ip){
       notice('Searching your local network…');const data=await post('discover',{ip});
       if(!alive()||mode!=='ps5')return;
       const list=q('#ps-consoles');list.innerHTML=data.consoles.length?data.consoles.map(c=>'<button class="garage-slot" data-ip="'+esc(c.ip)+'"><span>'+esc(c.name)+'<small class="ps-owner">'+esc(c.ip)+'</small></span><small>FW '+esc(c.firmware)+'</small></button>').join(''):'<p>No responding PS5 found. Check Wi-Fi isolation, console power, or enter its IP.</p>';
       list.querySelectorAll('[data-ip]').forEach(b=>b.onclick=()=>{q('#ps-ip').value=b.dataset.ip;notice('Console selected. Enter the owner account ID.')});if(data.consoles.length===1&&!ip&&!q('#ps-ip').value){q('#ps-ip').value=data.consoles[0].ip;notice('Found '+data.consoles[0].name+'. Enter the owner account ID.','')}else notice(data.consoles.length?'Select your console.':'No consoles found.','');
     }
     safeAction(q('#ps-scan'),()=>scan(''));if(phone&&q('#ps-scan')&&!window.__leoAutoScan){window.__leoAutoScan=1;setTimeout(()=>{if(q('#ps-scan')&&!q('#ps-ip').value)q('#ps-scan').click()},300)}safeAction(q('#ps-probe'),()=>scan(q('#ps-ip').value.trim()));
     safeAction(q('#ps-retry'),pollPS);
     safeAction(q('#ps-start'),async()=>{if(!q('#ps-consent').checked)throw Error('Confirm ownership and session-key authorization first.');notice('Starting PS5 transfer…');await update(await post('start',{ip:q('#ps-ip').value.trim(),accountId:q('#ps-account').value.trim(),consent:true}));notice('Follow the console prompts.')});
     view.querySelectorAll('[data-ps-entry]').forEach(b=>safeAction(b,async()=>{await update(await post('select',{entry:Number(b.dataset.psEntry)}));notice('Downloading selected title. Keep the console connected.')}));
     safeAction(q('#ps-finish'),async()=>{await update(await post('finish',{}));notice('Closing console transfer.')});
     safeAction(q('#ps-cancel'),async()=>{stop();await update(await post('cancel',{}));notice('Local transfer data cleared.')});
     safeAction(q('#ps-decrypt'),async()=>{if(!q('#ps-decrypt-consent').checked)throw Error('Approve sending your selected encrypted pair first.');const selected=view.querySelector('[name="ps-pair"]:checked');if(!selected)throw Error('Choose a downloaded save pair.');const result=await post('decrypt',{pair:selected.value,consent:true});job=result.status;mode='garlic';render();renderJob(result);notice('Selected pair submitted. Waiting for decryption.');schedule(pollJob,3000)});
   }
   async function pollPS(){
     try{const next=await call('ps5/status');if(!alive()||mode!=='ps5')return;const changed=JSON.stringify(next)!==JSON.stringify(psState);psState=next;if(changed||!q('.ps-hero'))renderPS(q('#garage-view'));if(['connecting','approval','catalog','downloading','closing'].includes(next.state))schedule(pollPS,1000)}
     catch(e){notice(e.message,'error');if(alive()&&mode==='ps5'){psState=null;q('#garage-view').innerHTML='<div class="garage-card"><button class="garage-secondary" id="ps-retry">Retry transfer status</button></div>';safeAction(q('#ps-retry'),pollPS)}}
   }
   function renderConsole(view){
     if(mode==='ps5'){renderPS(view);return}
     view.innerHTML='<div class="garage-card"><h4>Xbox Series X|S · Cloud saves</h4><p>Xbox cloud saves are not exposed through the PS5 Wi-Fi protocol. Direct cloud retrieval is not implemented. On a Windows PC, use your own supported local/cloud export and import the decoded file.</p><button class="garage-primary" id="garage-pick-local">Choose decoded Xbox save</button></div><div class="garage-card"><h4>Import from computer</h4><p>Optional dedicated read-only export folder. Refresh to list supported decoded files.</p><button class="garage-secondary" id="garage-refresh-exports">Refresh exports</button><div id="garage-export-list"></div></div>';
     q('#garage-pick-local').onclick=()=>document.getElementById('save-file')?.click();
     safeAction(q('#garage-refresh-exports'),async()=>{
       if(!state||state.locked){notice('Start and unlock the local bridge in GarlicSaves first.','warning');return}
       const data=await call('exports');let list=q('#garage-export-list');if(!list)return;
       list.innerHTML=data.enabled?data.files.length?data.files.map(f=>'<button class="garage-slot" data-export="'+esc(f.id)+'" data-filename="'+esc(f.name)+'"><span>'+esc(f.name)+'</span><small>'+fileSize(f.size)+' · Preview</small></button>').join(''):'<p>No supported decoded exports yet.</p>':'<p>Start Leonida with <code>--export-dir</code> pointing to a dedicated export folder.</p>';
       list.querySelectorAll('[data-export]').forEach(b=>safeAction(b,async()=>{const blob=await call('export/'+encodeURIComponent(b.dataset.export),{binary:true});await previewFile(new File([blob],b.dataset.filename));notice('Review the read-only import preview.');document.getElementById('import-status')?.scrollIntoView?.({block:'center',behavior:'smooth'});}));
     });
   }
   if(phone)host.addEventListener('click',e=>{
     const link=e.target.closest?.('a');if(!link)return;
     let u;try{u=new URL(link.href)}catch{return}
     if(u.protocol==='https:'&&['garlicsaves.com','www.garlicsaves.com'].includes(u.hostname)){
       e.preventDefault();call('native/open',{method:'POST',body:{url:u.href}}).catch(err=>notice(err.message,'error'));
     }
   });
   host.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;stop();notice('');render();if(mode==='garlic')refresh();else if(mode==='ps5'&&state&&!state.locked)pollPS()});
   refresh();
 }
 const api={mount,localAddress};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.LeonidaGarlic=api;
})(typeof window!=='undefined'?window:globalThis);
