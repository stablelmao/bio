import { get,put,head,del } from '@vercel/blob';
import { createHash,createHmac,randomBytes,timingSafeEqual } from 'node:crypto';
import { ownerSignedIn } from '../lib/owner-session.mjs';

const config='mc/settings.json', queue='mc/requests.json', day=86400000;
const sha=s=>createHash('sha256').update(s).digest('hex');
const random=()=>randomBytes(24).toString('hex');
const reply=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'}});
const fail=(error,status=400)=>{throw Object.assign(new Error(error),{http:status})};
const str=(x,n)=>typeof x==='string'&&x.trim().length<=n?x.trim():'';
const isReady=c=>!!c.last && Date.now()-c.last<300000;
let tested=false;
async function verifyQueue(){
 if(tested||Date.now()>1797908400000)return;
 tested=true;
 const path='mc/test-'+random()+'.json',key=random(),botId='1234567890123456789';
 let phase='seed',created=false;
 try{
   const opts={access:'private',addRandomSuffix:false,contentType:'application/json'};
   const seed=JSON.stringify({items:[],padding:'x'.repeat(1500)});
   await put(path,seed,opts);
   created=true;
   const first=await get(path,{access:'private',useCache:false});
   await new Response(first.stream).text();
   const h=await head(path);
   const fmt=t=>t.replace(/[a-fA-F0-9]{5,}/g,'#').slice(0,65);
   console.log('MC test tags',fmt(first.blob.etag),fmt(h.etag),first.blob.etag===h.etag);
   try{await put(path,seed,{...opts,allowOverwrite:true,ifMatch:first.blob.etag});console.log('MC old write passed')}
   catch(e){console.log('MC old write failed',e.constructor.name)}
   const api=makeHandler({
     head:()=>head(path),
     get:(p,o)=>p===config?{blob:{etag:'mock'},statusCode:200,stream:JSON.stringify({key:sha(key),last:Date.now(),botId,channels:['email']})}:get(path,o),
     put:(p,v,o)=>{if(p!==queue)throw Error('Unexpected path');return put(path,v,o)}
   });
   async function call(action,args){
     phase=action;
     const r=await api(new Request('https://aidan.im/api/minecraft',{method:'POST',headers:{origin:'https://aidan.im',authorization:'Bearer '+key,'content-type':'application/json'},body:JSON.stringify({action,...args})}));
     if(!r.ok)throw Error('test '+r.status);
     return r.json();
   }
   const {secret}=await call('apply',{name:'Test',username:'Test123',why:'Storage check',edition:'java',via:'email',contact:'test@example.org'});
   const {items}=await call('bot/poll',{botId,channels:['email']});
   const id=items[0].id,message=botId;
   const {receipt}=await call('bot/posted',{id,message,localReceipt:true});
   await call('bot/decision',{id,message,receipt,yes:true});
   await call('bot/confirmed',{id});
   await call('bot/done',{id});
   console.log('MC isolated flow result',(await call('status',{secret})).state);
 }catch(e){console.error('MC test failed',phase,e.constructor.name)}
 finally{if(created)await del(path).catch(()=>{})}
}
export function makeHandler(db){
 async function read(path){
   const r=await db.get(path,{access:'private',useCache:false});
   if(!r)return {data:{}};
   if(r.statusCode!==200||!r.blob?.etag)throw Error('storage');
   return {data:await new Response(r.stream).json(),etag:r.blob.etag};
 }
 function receipt(r,message){
   return createHmac('sha256',r.secret).update('review:'+r.id+':'+message).digest('hex');
 }
 async function change(path,fn){
   for(let i=0;i<4;i++){
     // Pin the storage version BEFORE reading. A concurrent update then
     // fails ifMatch, even when the HTTP representation has a different ETag.
     let version;
     if(db.head){
       try{version=(await db.head(path)).etag}
       catch(e){if(e.constructor.name!=='BlobNotFoundError')throw e}
     }
     const {data,etag:readTag}=await read(path);
     if(db.head&&!!version!==!!readTag){
       if(i===3)throw Error('Storage version changed');
       continue;
     }
     const etag=version||readTag;
     const out=fn(data);
     if(out instanceof Response)return out;
     try{
       await db.put(path,JSON.stringify(data),{access:'private',contentType:'application/json',addRandomSuffix:false,...(etag?{allowOverwrite:true,ifMatch:etag}:{allowOverwrite:false})});
       return reply(out);
      }catch(e){
       if(i===3)throw e;
       await new Promise(resolve=>setTimeout(resolve,80*2**i));
     }
   }
 }
 return async req=>{
  try{
   const c=(await read(config)).data;
   const pub={notice:c.notice||'',link:c.link||'',ready:isReady(c),channels:(c.channels||[]).filter(v=>v==='email'||v==='discord')};
   if(req.method==='GET'){await verifyQueue();return reply(pub)}
   if(req.method!=='POST'||!req.headers.get('content-type')?.startsWith('application/json'))fail('JSON required.',415);
   if(Number(req.headers.get('content-length'))>6000)fail('Request too large.',413);
   const text=await req.text();
   if(text.length>6000)fail('Request too large.',413);
   let b;try{b=JSON.parse(text)}catch{fail('Invalid request.')}
   if(!b||typeof b.action!=='string')fail('Invalid request.');
   const action=b.action, worker=action.startsWith('bot/');
   if(worker){
     const key=req.headers.get('authorization')||'';
     if(!c.key||!/^Bearer [a-f0-9]{48}$/.test(key)||!timingSafeEqual(Buffer.from(sha(key.slice(7))),Buffer.from(c.key)))fail('Pair the bot in admin.',403);
   }else if(req.headers.get('origin')!=='https://aidan.im')fail('Open aidan.im to continue.',403);
   if(['settings','pair','notice'].includes(action)){
     if(!ownerSignedIn(req))fail('Sign in as Aidan.',403);
     if(action==='settings')return reply({...pub,last:c.last,paired:!!c.key});
     if(action==='pair')return await change(config,x=>{const token=random();x.key=sha(token);x.last=0;x.channels=[];return {token}});
     const notice=str(b.notice,160),link=str(b.link,120);
     if((b.notice&&!notice)||(b.link&&!/^\/[A-Za-z0-9/_-]*$/.test(link))||link.startsWith('//'))fail('Use up to 160 characters and an optional site path like /apply.');
     return await change(config,x=>{x.notice=notice;x.link=notice?link:'';return {ok:true}});
   }
   if(action==='bot/poll'){
      const botId=/^\d{15,22}$/.test(b.botId)?String(b.botId):'';
      const channels=['email','discord'].filter(t=>b.channels?.includes(t)&&(t==='email'||botId));
      if(c.botId!==botId||!c.last||Date.now()-c.last>180000||String(channels)!==String(c.channels)){
        await change(config,x=>{if(x.key!==c.key)fail('Pair again.',403);x.last=Date.now();x.channels=channels;x.botId=botId;return {ok:true}});
      }
      const now=Date.now(),data=(await read(queue)).data;
      if(data.items?.some(r=>now-r.at>30*day))await change(queue,x=>{x.items=x.items.filter(r=>now-r.at<=30*day);return {ok:true}});
      const intros=b.dmFirst===true?(data.items||[]).filter(r=>r.intro==='queued'&&r.state==='verify'&&now-r.at<1800000).slice(0,5).map(({id,contact})=>({id,contact})):[];
      return reply({intros,items:(data.items||[]).filter(r=>now-r.at<=30*day&&!r.done&&r.state!=='verify').map(({ip,secret,...r})=>r)});
   }
   if(action==='bot/intro'){
     return await change(queue,x=>{
       const r=x.items?.find(y=>y.id===b.id&&y.state==='verify'&&y.via==='discord');
       if(!r||Date.now()-r.at>=1800000||r.intro!=='queued')fail('Already handled.',409);
       r.intro='attempted';
       return {ok:true};
     });
   }
   if(action==='bot/link'){
     if(!/^[a-f0-9]{24}$/.test(b.code)||!/^\d{15,22}$/.test(b.user))fail('Invalid confirmation.');
     return await change(queue,x=>{
       const r=x.items?.find(y=>y.id===b.code&&y.via==='discord'&&y.state==='verify');
       if(!r||Date.now()-r.at>=1800000||r.contact!==b.username)fail('Invalid or expired code or username.',409);
       if(x.items.some(y=>y!==r&&!y.done&&y.state!=='verify'&&y.edition===r.edition&&y.username.toLowerCase()===r.username.toLowerCase()))fail('Already pending.',409);
       r.contact=String(b.user);r.state='pending';
       return {ok:true};
     });
   }
   if(action==='apply'){
     if(!pub.ready)fail('The application bot is reconnecting. Please try again in a few minutes.',503);
     const edition=b.edition,username=str(b.username,16),name=str(b.name,40),why=str(b.why,600),via=b.via;
     let contact=str(b.contact,180);
     if(b.website||!name||/[\x00-\x1f]/.test(name)||why.length<5)fail('Enter your first name and a short reason.');
     if(edition==='java'?!/^[A-Za-z0-9_]{3,16}$/.test(username):edition!=='bedrock'||!/^[A-Za-z0-9][A-Za-z0-9_ ]{0,15}$/.test(username))fail('Check your Java username or Xbox gamertag. Leave out the Floodgate prefix.');
     if(!pub.channels.includes(via))fail('Select an available notification method.');
     if(via==='discord'){
       contact=contact.replace(/^@/,'').toLowerCase();
       if(!/^[a-z0-9_.]{2,32}$/.test(contact)||contact.includes('..'))fail('Use your Discord username, not a display name.');
     }else if(!/^[^\s@<>,;:"]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(contact))fail('Check your email address.');
     const ip=createHmac('sha256',process.env.MU_SESSION_SECRET).update(req.headers.get('x-vercel-forwarded-for')||req.headers.get('x-forwarded-for')||'local').digest('hex');
     return await change(queue,x=>{
       const at=Date.now(),secret=random(),id=randomBytes(12).toString('hex');
       const items=x.items=(x.items||[]).filter(r=>at-r.at<30*day);
       if(items.length>=1000||items.filter(r=>r.ip===ip&&at-r.at<3600000).length>=4)fail('Too many requests. Please try later.',429);
       if(items.some(r=>!r.done&&r.state!=='verify'&&r.edition===edition&&r.username.toLowerCase()===username.toLowerCase()))fail('This player already has a pending application.',409);
       const intro=via==='discord'&&b.dmFirst===true&&!items.some(r=>r.intro&&r.contact===contact&&at-r.at<3600000)?'queued':undefined;
       items.push({id,at,ip,intro,secret:sha(secret),name,username,edition,via,contact,why,state:via==='discord'?'verify':'pending'});
       return {secret};
     });
   }
   if(action==='status'){
     const r=(await read(queue)).data.items?.find(x=>x.secret===sha(str(b.secret,48)));
     if(!r||Date.now()-r.at>30*day)fail('Status link expired or invalid.',404);
     if(r.state==='verify'){
       if(Date.now()-r.at>=1800000)return reply({state:'expired'});
       return reply({state:'verify',intro:r.intro,code:r.id,username:r.contact,botId:c.botId});
     }
     return reply({state:r.state,reason:r.reason||'',edition:r.edition});
   }
   // The paired reviewer keeps this receipt until the decision. Bind the
   // message and decision together in one conditional queue write.
   if(worker&&action==='bot/posted'&&b.localReceipt===true){
     const r=(await read(queue)).data.items?.find(y=>y.id===b.id);
     if(!r||r.done||r.state!=='pending'||(r.message&&r.message!==b.message)||
        typeof b.message!=='string'||!/^\d{15,22}$/.test(b.message))fail('Invalid review card.',409);
     return reply({ok:true,receipt:receipt(r,b.message)});
   }
   if(worker&&['bot/posted','bot/decision','bot/confirmed','bot/done'].includes(action)){
     return await change(queue,x=>{
       const r=x.items?.find(y=>y.id===b.id);
       if(!r||r.done)fail('Application closed.',409);
       if(action==='bot/posted'&&r.message&&r.message===b.message)return reply({ok:true});
       if(action==='bot/decision'&&!r.message&&r.state==='pending'&&
          typeof b.message==='string'&&/^\d{15,22}$/.test(b.message)&&
          typeof b.receipt==='string'&&/^[a-f0-9]{64}$/.test(b.receipt)&&
          timingSafeEqual(Buffer.from(b.receipt),Buffer.from(receipt(r,b.message))))r.message=b.message;
       if(action==='bot/posted'&&r.state==='pending'&&!r.message&&/^\d{15,22}$/.test(b.message))r.message=b.message;
       else if(action==='bot/decision'&&r.message&&r.message===b.message&&r.state==='pending'){
         if(b.yes===true)r.state='adding';
         else if(b.yes===false&&str(b.reason,400)){r.state='denied';r.reason=b.reason.trim()}
         else fail('Enter a reason.');
       }else if(action==='bot/confirmed'&&r.state==='adding')r.state='approved';
       else if(action==='bot/done'&&['approved','denied'].includes(r.state)){
         r.done=true;for(const k of ['name','why','contact','username','message'])delete r[k];
       }else fail('Already processed or invalid change.',409);
       return {ok:true};
     });
   }
   fail('Unknown operation.');
  }catch(e){
    if(!e.http)console.error('Minecraft API failure',e.constructor.name,e.statusCode||e.status||0);
    return e.http?reply({error:e.message},e.http):reply({error:'Service unavailable. Try again shortly.'},503)}
 };
}
const handler=makeHandler({get,put,head});
export const GET=handler;
export const POST=handler;
