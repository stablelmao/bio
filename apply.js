const el=id=>document.getElementById(id), form=el('join'), fields=form.elements;
const secret=location.hash.slice(1);
async function api(data){
 const res=await fetch('/api/minecraft',data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'});
 const result=await res.json();
 if(!res.ok)throw Error(result.error||'Try again shortly.');
 return result;
}
async function copy(btn,value,label){
 try{await navigator.clipboard.writeText(value);btn.textContent='Copied!';setTimeout(()=>btn.textContent=label,1800)}
 catch{prompt('Copy this link',value)}
}
el('copy').onclick=()=>copy(el('copy'),'mc.aidan.im','mc.aidan.im ⧉');
el('saveLink').onclick=()=>copy(el('saveLink'),location.href,'Copy status link');
function options(){
 const bed=fields.edition.value==='bedrock',discord=fields.via.value==='discord';
 el('userLabel').textContent=bed?'Xbox gamertag':'Java username';
 fields.username.placeholder=bed?'Exact caps, no prefix':'Exact capitalization';
 fields.username.minLength=bed?1:3;
 fields.contact.type=discord?'text':'email';
 fields.contact.autocomplete=discord?'off':'email';
 fields.contact.placeholder=discord?'@username':'you@example.com';
 fields.contact.setAttribute('aria-label',discord?'Discord username':'Email address');
 el('consent').hidden=!discord;
}
form.onchange=e=>{if(e.target.name==='via')fields.contact.value=''; options()};
async function availability(){
 try{
 const config=await api(),ready=config.ready&&config.channels.length>0;
 for(const radio of fields.via)radio.disabled=!!ready&&!config.channels.includes(radio.value);
 if(ready&&!config.channels.includes(fields.via.value))fields.via.value=config.channels[0];
 options();el('send').disabled=!ready;
 el('feedback').textContent=ready?'':'Applications are paused while the review bot connects. This page will check again automatically.';
 if(!ready)setTimeout(availability,60000);
 }catch{el('feedback').textContent='Could not reach the server. Retrying in a minute.';setTimeout(availability,60000)}
}
async function statusPage(){
 el('start').hidden=true;el('receipt').hidden=false;if(!el('result').textContent)el('title').textContent='checking status…';
 try{
 const r=await api({action:'status',secret});
 el('verify').hidden=r.state!=='verify';
 if(r.state==='verify'){
   el('title').textContent='confirm your Discord.';
   el('result').textContent=r.intro?'Look for a DM from the aidan.im bot within a minute. Reply from @'+r.username+' with this code within 30 minutes to submit your application.':'DM this code to the bot from @'+r.username+' within 30 minutes to submit your application.';
   el('code').textContent=r.code;
   el('copyCode').onclick=()=>copy(el('copyCode'),r.code,'Copy code');
   el('botLink').href='https://discord.com/users/'+r.botId;
   setTimeout(statusPage,10000);return;
 }
 const content={expired:['code expired.','Go back and apply again to get a new code.'],pending:['application sent.','Give us 1–2 hours to review it.'],adding:['almost there.','We’re confirming your place on the whitelist.'],approved:['you’re in!','Join mc.aidan.im'+(r.edition==='bedrock'?' on port 19132.':'.')],denied:['application declined.','A note from the reviewers']};
 const [heading,detail]=content[r.state];el('title').textContent=heading;el('result').textContent=detail;el('whyResult').textContent=r.reason;
 if(['pending','adding'].includes(r.state))setTimeout(statusPage,60000);
 }catch(err){el('title').textContent='application status';el('result').textContent=err.message}
}
form.onsubmit=async event=>{
 event.preventDefault();el('send').disabled=true;el('feedback').textContent='Sending…';
 try{
 const r=await api({action:'apply',dmFirst:fields.via.value==='discord',...Object.fromEntries(new FormData(form))});
 try{localStorage.setItem('lastApplication',r.secret)}catch{}
 location.replace('/apply#'+r.secret);
 }catch(err){el('feedback').textContent=err.message;el('send').disabled=false}
};
window.onhashchange=()=>location.reload();
if(secret)statusPage();else{
 try{const prev=localStorage.getItem('lastApplication');if(prev){el('previous').href='/apply#'+prev;el('previous').hidden=false}}catch{}
 availability();
}