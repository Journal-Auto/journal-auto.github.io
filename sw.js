// Journal auto : lecture hors ligne. Les données (JSON) viennent du réseau d'abord, les images du cache d'abord.
const V='ja-v1',BASE=['./','index.html','logo.svg','icon.png','favicon.png','manifest.json','data.json','perso.json','quiz.json'];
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
 e.respondWith(fetch(r).then(res=>{if(res.ok){const c=res.clone();caches.open(V).then(ca=>ca.put(r.mode==='navigate'?u.origin+u.pathname:key,c))}return res})
  .catch(()=>caches.match(r.mode==='navigate'?u.origin+u.pathname:key).then(m=>m||caches.match(new URL('index.html',self.registration.scope).href))));
});
