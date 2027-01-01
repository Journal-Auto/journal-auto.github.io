// Journal auto : lecture hors ligne. Les données (JSON) viennent du réseau d'abord, les images du cache d'abord.
const V='ja-v31',BASE=['./','index.html','logo.svg','icon.png','favicon.png','manifest.json','data.json','perso.json','quiz.json','anecdotes.json','histoire.json','duels.json'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(BASE)).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(n=>n!==V).map(n=>caches.delete(n)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
 const r=e.request,u=new URL(r.url);
 if(r.method!=='GET'||u.origin!==location.origin)return;
 const img=/\.(jpg|jpeg|png|svg|webp)$/i.test(u.pathname);
 const key=u.origin+u.pathname;
 if(img){
  e.respondWith(caches.match(key).then(m=>m||fetch(r).then(res=>{if(res.ok){const c=res.clone();caches.open(V).then(ca=>ca.put(key,c))}return res})));
  return;
 }
 e.respondWith((r.mode==='navigate'||/\.(json|html)$/.test(u.pathname)?fetch(r.url,{cache:'no-cache'}):fetch(r)).then(res=>{if(res.ok){const c=res.clone();caches.open(V).then(ca=>ca.put(r.mode==='navigate'?u.origin+u.pathname:key,c))}return res})
  .catch(()=>caches.match(r.mode==='navigate'?u.origin+u.pathname:key).then(m=>m||caches.match(new URL('index.html',self.registration.scope).href))));
});
self.addEventListener('push',e=>{let d={};try{d=e.data.json()}catch{d={body:e.data?e.data.text():''}}
 e.waitUntil(self.registration.showNotification(d.title||'Journal auto',{body:d.body||'Le journal du jour est en ligne.',icon:'icon.png',badge:'icon.png',data:{url:d.url||'./'}}))});
self.addEventListener('notificationclick',e=>{e.notification.close();const u=new URL(e.notification.data&&e.notification.data.url||'./',self.registration.scope).href;
 e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(L=>{for(const c of L){if(c.url.startsWith(self.registration.scope)&&'focus' in c){c.navigate(u);return c.focus()}}return self.clients.openWindow(u)}))});
