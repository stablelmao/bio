(async()=>{
 try{
 const {notice,link}=await (await fetch('/api/minecraft',{cache:'no-store'})).json();
 if(!notice||sessionStorage.getItem('dismissedNotice')===notice+link)return;
 const bar=document.createElement('aside'),copy=document.createElement(link?'a':'span'),close=document.createElement('button');
 bar.setAttribute('aria-label','Announcement');
 bar.style.cssText='position:relative;display:flex;align-items:center;justify-content:center;gap:12px;background:#ff98e5;color:#270822;font:600 14px/1.4 Arial,sans-serif;padding:6px 16px;z-index:10;overflow-wrap:anywhere';
 copy.textContent=notice+(link?' ↗':'');copy.style.cssText='color:inherit;text-underline-offset:3px';
 if(link)copy.href=link;
 close.type='button';close.setAttribute('aria-label','Dismiss announcement');close.textContent='×';
 close.style.cssText='font:22px Arial;cursor:pointer;color:inherit;background:none;border:0;padding:1px 8px;min-height:30px';
 bar.append(copy,close);document.body.prepend(bar);
 const nav=document.querySelector('.floating-nav');
 function adjust(){if(nav)nav.style.top='calc(max(12px, env(safe-area-inset-top)) + '+Math.max(0,bar.getBoundingClientRect().bottom)+'px)'}
 const observer=new ResizeObserver(adjust);observer.observe(bar);window.addEventListener('scroll',adjust,{passive:true});adjust();
 close.onclick=()=>{observer.disconnect();window.removeEventListener('scroll',adjust);bar.remove();if(nav)nav.style.top='';sessionStorage.setItem('dismissedNotice',notice+link)};
 }catch{}
})();