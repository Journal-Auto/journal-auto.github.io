// Classement du quiz du Journal auto : pseudo seulement, aucun e-mail, aucune adresse IP gardée.
// Duel du jour : un vote par appareil (identifiant tiré au hasard), seuls les totaux sont affichés.
// Contact / boîte à idées : messages lisibles seulement avec l'accès éditeur, sans IP.
// Notifications : l'appareil donne son adresse d'abonnement (fournie par Apple, Google ou Mozilla), sans nom ni e-mail.
//   Envoi chaque matin par la tâche planifiée du Worker. Clés VAPID créées par le Worker lui-même et gardées dans D1 (table config) : elles ne passent par personne.
// Statistiques de visite : uniquement des compteurs par jour (aucun cookie, aucune IP, aucun identifiant).
const SITE = "https://journal-auto.github.io";
const OK_ORIG = o => o === SITE || /^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(o || "");
const INTERDITS = ["con", "pute", "merde", "encul", "salop", "nazi", "bite", "couille", "connard", "fdp", "ntm", "pd"];
const cors = req => { const o = req.headers.get("Origin"); return { "Access-Control-Allow-Origin": OK_ORIG(o) ? o : SITE, "Access-Control-Allow-Methods": "GET,POST,OPTIONS", "Access-Control-Allow-Headers": "Content-Type, Authorization", "Vary": "Origin" }; };
const json = (req, d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...cors(req) } });
function parisDate(t = Date.now()) { const p = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date(t)); return p; }
function semaine(t = Date.now()) { const [y, m, d] = parisDate(t).split("-").map(Number); const dt = new Date(Date.UTC(y, m - 1, d)); const j = (dt.getUTCDay() + 6) % 7; dt.setUTCDate(dt.getUTCDate() - j + 3); const a = dt.getUTCFullYear(); const s1 = new Date(Date.UTC(a, 0, 4)); const n = 1 + Math.round(((dt - s1) / 864e5 - 3 + ((s1.getUTCDay() + 6) % 7)) / 7); return `${a}-S${String(n).padStart(2, "0")}`; }
const PAGES = ["journal", "semaine", "agenda", "fiches", "favoris", "quiz"];
const TYPES = ["sujet", "duel", "erreur", "autre"];
const SOURCES = ["whatsapp", "google", "recherche", "reseaux", "lien", "appli", "direct"];
// Articles les plus appréciés : compteurs anonymes par jour (♥ ajouté ou retiré, partage, lecture de la page de l'article). Aucun identifiant.
const ART_T = ["fav", "unfav", "part", "lu"];
let ARTS_C = null, ARTS_T = 0;
async function slugsArticles() { if (!ARTS_C || Date.now() - ARTS_T > 6e5) { const r = await fetch(SITE + "/articles/index.json", { cf: { cacheTtl: 300, cacheEverything: true } }); const j = await r.json(); ARTS_C = new Set(); for (const k in j) { ARTS_C.add(j[k].slug); for (const a of j[k].alias || []) ARTS_C.add(a); } ARTS_T = Date.now(); } return ARTS_C; }
const joueurOk = j => typeof j === "string" && /^[a-f0-9]{32}$/.test(j);
async function quizzes() { const r = await fetch(SITE + "/quiz.json", { cf: { cacheTtl: 120, cacheEverything: true } }); if (!r.ok) throw new Error("quiz"); const j = await r.json(); return Array.isArray(j.quiz) ? j.quiz : []; }
// Quiz protégé : dans quiz.json, la bonne réponse et l'explication sont chiffrées (champ « c », RSA-OAEP, clé publique dans tools/quiz_cle.json).
// Seul le Worker a la clé privée (créée par lui, gardée dans D1 table config). Il révèle une réponse quand on répond, garde ce premier choix
// (table reponses, avec l'identifiant tiré au hasard de l'appareil, effacé après 10 jours) et compte le score à partir de ces choix.
async function cleQuiz(env) {
  let r = await env.DB.prepare("SELECT valeur FROM config WHERE cle = 'quiz_rsa'").first();
  if (!r) { const k = await crypto.subtle.generateKey({ name: "RSA-OAEP", modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: "SHA-256" }, true, ["encrypt", "decrypt"]);
    const priv = await crypto.subtle.exportKey("jwk", k.privateKey), pub = await crypto.subtle.exportKey("jwk", k.publicKey);
    await env.DB.prepare("INSERT OR IGNORE INTO config (cle, valeur) VALUES ('quiz_rsa', ?)").bind(JSON.stringify({ priv, pub: { kty: "RSA", n: pub.n, e: pub.e } })).run();
    r = await env.DB.prepare("SELECT valeur FROM config WHERE cle = 'quiz_rsa'").first(); }
  return JSON.parse(r.valeur);
}
let CLE_Q = null; const SOL = new Map();
async function solution(env, qid, i, x) {
  if (!x || typeof x !== "object") return null;
  if (!Array.isArray(x.c)) return Number.isInteger(x.bonne) ? { b: x.bonne, e: String(x.explication || "") } : null;
  const k = qid + "#" + i; if (SOL.has(k)) return SOL.get(k);
  if (!CLE_Q) CLE_Q = await crypto.subtle.importKey("jwk", (await cleQuiz(env)).priv, { name: "RSA-OAEP", hash: "SHA-256" }, false, ["decrypt"]);
  const parts = []; for (const c of x.c) parts.push(new Uint8Array(await crypto.subtle.decrypt({ name: "RSA-OAEP" }, CLE_Q, Uint8Array.from(atob(c), ch => ch.charCodeAt(0)))));
  const tout = new Uint8Array(parts.reduce((n, p) => n + p.length, 0)); let o = 0; for (const p of parts) { tout.set(p, o); o += p.length; }
  const v = JSON.parse(new TextDecoder().decode(tout)); const sol = { b: Number(v.b), e: String(v.e || "") }; SOL.set(k, sol); return sol;
}
const T_REP = "CREATE TABLE IF NOT EXISTS reponses (joueur TEXT NOT NULL, quiz TEXT NOT NULL, i INTEGER NOT NULL, choix INTEGER NOT NULL, cree INTEGER NOT NULL, PRIMARY KEY (joueur, quiz, i))";
// Accès éditeur (page de stats) : identifiant et mot de passe gardés en secrets du Worker (ADMIN_USER, ADMIN_PASS).
async function acces(req, env) {
  const jour = parisDate();
  const k = await env.DB.prepare("SELECT n FROM stats WHERE jour = ? AND cle = 'echecs'").bind(jour).first();
  if (k && k.n >= 100) return "Trop d'essais aujourd'hui, réessaie demain.";
  const h = req.headers.get("Authorization") || ""; let ok = false;
  if (h.startsWith("Basic ") && env.ADMIN_USER && env.ADMIN_PASS) { try { const d = new TextDecoder().decode(Uint8Array.from(atob(h.slice(6)), c => c.charCodeAt(0))); const i = d.indexOf(":"); const sansPoint = x => x.trim().replace(/\.$/, ""); ok = i > 0 && sansPoint(d.slice(0, i)) === sansPoint(env.ADMIN_USER) && d.slice(i + 1).trim() === env.ADMIN_PASS; } catch (e) {} }
  if (ok) return null;
  await env.DB.prepare("INSERT INTO stats (jour, cle, n) VALUES (?, 'echecs', 1) ON CONFLICT(jour, cle) DO UPDATE SET n = n + 1").bind(jour).run();
  return "Identifiant ou mot de passe incorrect.";
}

// ---- Notifications Web Push (RFC 8291 aes128gcm + VAPID RFC 8292), sans bibliothèque ----
const PUSH_HOTES = /^https:\/\/(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9-]+\.notify\.windows\.com)\//;
const b64u = a => btoa(String.fromCharCode(...new Uint8Array(a))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const ub64 = t => Uint8Array.from(atob(t.replace(/-/g, "+").replace(/_/g, "/") + "===".slice((t.length + 3) % 4)), c => c.charCodeAt(0));
const cat = (...a) => { const n = a.reduce((s, x) => s + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
const TE = new TextEncoder();
async function hmac(k, d) { const key = await crypto.subtle.importKey("raw", k, { name: "HMAC", hash: "SHA-256" }, false, ["sign"]); return new Uint8Array(await crypto.subtle.sign("HMAC", key, d)); }
let VAPID = null;
async function vapid(env) {
  if (VAPID) return VAPID;
  let r = await env.DB.prepare("SELECT valeur FROM config WHERE cle = 'vapid'").first();
  if (!r) { const k = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign", "verify"]); const j = await crypto.subtle.exportKey("jwk", k.privateKey);
    await env.DB.prepare("INSERT OR IGNORE INTO config (cle, valeur) VALUES ('vapid', ?)").bind(JSON.stringify({ kty: "EC", crv: "P-256", d: j.d, x: j.x, y: j.y })).run();
    r = await env.DB.prepare("SELECT valeur FROM config WHERE cle = 'vapid'").first(); }
  const j = JSON.parse(r.valeur);
  VAPID = { cle: await crypto.subtle.importKey("jwk", { ...j, ext: true }, { name: "ECDSA", namedCurve: "P-256" }, false, ["sign"]), pub: b64u(cat(new Uint8Array([4]), ub64(j.x), ub64(j.y))) };
  return VAPID;
}
async function jwt(env, aud) { const h = b64u(TE.encode(JSON.stringify({ typ: "JWT", alg: "ES256" }))), c = b64u(TE.encode(JSON.stringify({ aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: SITE }))); const sig = await crypto.subtle.sign({ name: "ECDSA", hash: "SHA-256" }, (await vapid(env)).cle, TE.encode(h + "." + c)); return h + "." + c + "." + b64u(sig); }
async function chiffre(p256dh, auth, texte) {
  const ua = ub64(p256dh), sec = ub64(auth);
  const uaKey = await crypto.subtle.importKey("raw", ua, { name: "ECDH", namedCurve: "P-256" }, false, []);
  const as = await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, ["deriveBits"]);
  const asPub = new Uint8Array(await crypto.subtle.exportKey("raw", as.publicKey));
  const ecdh = new Uint8Array(await crypto.subtle.deriveBits({ name: "ECDH", public: uaKey }, as.privateKey, 256));
  const ikm = await hmac(await hmac(sec, ecdh), cat(TE.encode("WebPush: info\0"), ua, asPub, new Uint8Array([1])));
  const salt = crypto.getRandomValues(new Uint8Array(16)), prk = await hmac(salt, ikm);
  const cek = (await hmac(prk, cat(TE.encode("Content-Encoding: aes128gcm\0"), new Uint8Array([1])))).slice(0, 16);
  const nonce = (await hmac(prk, cat(TE.encode("Content-Encoding: nonce\0"), new Uint8Array([1])))).slice(0, 12);
  const k = await crypto.subtle.importKey("raw", cek, "AES-GCM", false, ["encrypt"]);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, k, cat(TE.encode(texte), new Uint8Array([2]))));
  return cat(salt, new Uint8Array([0, 0, 16, 0]), new Uint8Array([65]), asPub, ct);
}
async function envoie(env, a, msg) {
  const aud = new URL(a.endpoint).origin;
  const r = await fetch(a.endpoint, { method: "POST", headers: { "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", TTL: "43200", Urgency: "normal", Authorization: `vapid t=${await jwt(env, aud)}, k=${(await vapid(env)).pub}` }, body: await chiffre(a.p256dh, a.auth, JSON.stringify(msg)) });
  if (r.status === 404 || r.status === 410) await env.DB.prepare("DELETE FROM abos WHERE endpoint = ?").bind(a.endpoint).run();
  return r.status;
}
async function compte(env, cle, n = 1) { await env.DB.prepare("INSERT INTO stats (jour, cle, n) VALUES (?, ?, ?) ON CONFLICT(jour, cle) DO UPDATE SET n = n + excluded.n").bind(parisDate(), cle, n).run(); }
async function messageDuJour() {
  const jour = parisDate();
  try { const u = await (await fetch(SITE + "/une.json?t=" + Date.now())).json(); if (u.date === jour && u.titre) return { title: "⚡ " + u.titre, body: String(u.quoi || "").slice(0, 180), url: SITE + "/" }; } catch (e) {}
  try { const d = await (await fetch(SITE + "/data.json?t=" + Date.now())).json(); const x = (d.editions || [])[0]; if (x && x.date === jour) return { title: "Journal auto : " + x.titre, body: "L'édition du jour est en ligne.", url: SITE + "/" }; } catch (e) {}
  return null;
}
const slugS = t => String(t || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 80) || "page";
async function envoiDuMatin(env) {
  try { await env.DB.prepare(T_REP).run(); await env.DB.prepare("DELETE FROM reponses WHERE cree < ?").bind(Date.now() - 10 * 864e5).run(); } catch (e) {}
  const deja = await env.DB.prepare("SELECT n FROM stats WHERE jour = ? AND cle = 'notif-envoi'").bind(parisDate()).first();
  if (deja) return;
  const msg = await messageDuJour(); if (!msg) return;
  let results; try { results = (await env.DB.prepare("SELECT endpoint, p256dh, auth, sujets FROM abos").all()).results; } catch (e) { results = (await env.DB.prepare("SELECT endpoint, p256dh, auth FROM abos").all()).results; }
  // Sujets suivis : ceux qui ont une étape datée d'aujourd'hui sont ajoutés en tête de la notification de l'abonné.
  const neufs = new Map(); try { const d = await (await fetch(SITE + "/data.json?t=" + Date.now())).json(); for (const t of d.suivi || []) if ((t.entrees || []).some(x => x.date === parisDate())) neufs.set(slugS(t.sujet), t.sujet); } catch (e) {}
  let ok = 0; for (const a of results) { try {
    let m = msg; if (a.sujets && neufs.size) { let l = []; try { l = JSON.parse(a.sujets).filter(k => neufs.has(k)).map(k => neufs.get(k)); } catch (e) {}
      if (l.length) m = { ...msg, body: ("🔔 Du nouveau sur " + l.slice(0, 3).join(", ") + (l.length > 3 ? "…" : "") + ". " + msg.body).slice(0, 220) }; }
    const s = await envoie(env, a, m); if (s >= 200 && s < 300) ok++; } catch (e) {} }
  await compte(env, "notif-envoi", results.length); await compte(env, "notif-ok", ok);
}
// Quiz : prévenir les joueurs du top 3 qui viennent de se faire doubler (s'ils ont activé les notifications et l'option).
const ORDRE = "SELECT joueur, SUM(score) AS p FROM scores WHERE semaine = ? GROUP BY joueur ORDER BY p DESC, COUNT(*) ASC, MIN(cree) ASC LIMIT 10";
async function podium(env) { const { results } = await env.DB.prepare(ORDRE).bind(semaine()).all(); return results.map(x => x.joueur); }
async function doublage(env, avant, auteur) {
  const apres = await podium(env); const jour = parisDate();
  const qui = await env.DB.prepare("SELECT pseudo FROM joueurs WHERE joueur = ?").bind(auteur).first();
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS notif_dbl (joueur TEXT NOT NULL, jour TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (joueur, jour))").run();
  for (let i = 0; i < Math.min(3, avant.length); i++) {
    const j = avant[i]; if (j === auteur) continue;
    const k = apres.indexOf(j), rang = k < 0 ? null : k + 1;
    if (rang !== null && rang <= i + 1) continue;
    if (apres.indexOf(auteur) < 0 || apres.indexOf(auteur) > (k < 0 ? 99 : k)) continue;
    const abos = (await env.DB.prepare("SELECT endpoint, p256dh, auth FROM abos WHERE joueur = ?").bind(j).all()).results;
    if (!abos.length) continue;
    const d = await env.DB.prepare("SELECT n FROM notif_dbl WHERE joueur = ? AND jour = ?").bind(j, jour).first();
    if (d && d.n >= 3) continue;
    await env.DB.prepare("INSERT INTO notif_dbl (joueur, jour, n) VALUES (?, ?, 1) ON CONFLICT(joueur, jour) DO UPDATE SET n = n + 1").bind(j, jour).run();
    const msg = { title: "🏁 Tu t'es fait doubler !", body: (qui ? qui.pseudo : "Quelqu'un") + " vient de te dépasser au quiz. " + (rang && rang <= 3 ? "Tu es maintenant n°" + rang + " de la semaine." : "Tu sors du podium de la semaine.") + " Joue le prochain quiz pour reprendre ta place !", url: SITE + "/#quiz" };
    for (const a of abos) { try { await envoie(env, a, msg); } catch (e) {} }
    await compte(env, "notif-doublage");
  }
}
export default {
  async scheduled(ev, env, ctx) { ctx.waitUntil(envoiDuMatin(env)); },
  async fetch(req, env, ctx) {
    if (req.method === "OPTIONS") return new Response(null, { headers: cors(req) });
    const u = new URL(req.url);
    try {
      if (req.method === "GET" && u.pathname === "/top") {
        const sem = semaine();
        const { results } = await env.DB.prepare("SELECT j.pseudo, SUM(s.score) AS points, COUNT(*) AS quiz FROM scores s JOIN joueurs j ON j.joueur = s.joueur WHERE s.semaine = ? GROUP BY s.joueur ORDER BY points DESC, quiz ASC, MIN(s.cree) ASC LIMIT 10").bind(sem).all();
        let moi = null; const jr = u.searchParams.get("joueur");
        if (joueurOk(jr)) { const r = await env.DB.prepare("SELECT j.pseudo, COALESCE((SELECT SUM(score) FROM scores WHERE joueur = ?1 AND semaine = ?2), 0) AS points FROM joueurs j WHERE j.joueur = ?1").bind(jr, sem).first(); if (r) { const rg = await env.DB.prepare("SELECT COUNT(*) AS n FROM (SELECT SUM(score) AS p FROM scores WHERE semaine = ? GROUP BY joueur) WHERE p > ?").bind(sem, r.points).first(); moi = { pseudo: r.pseudo, points: r.points, rang: r.points > 0 ? rg.n + 1 : null }; } }
        return json(req, { semaine: sem, top: results, moi });
      }
      if (req.method === "POST" && u.pathname === "/pseudo") {
        const b = await req.json(); const p = String(b.pseudo || "").trim();
        if (!joueurOk(b.joueur)) return json(req, { erreur: "joueur" }, 400);
        if (!/^[A-Za-zÀ-ÖØ-öø-ÿ0-9_-]{3,16}$/.test(p)) return json(req, { erreur: "Pseudo : 3 à 16 lettres ou chiffres, sans espace." }, 400);
        const low = p.toLowerCase(); if (INTERDITS.some(m => low === m || (m.length > 3 && low.includes(m)))) return json(req, { erreur: "Choisis un autre pseudo." }, 400);
        const pris = await env.DB.prepare("SELECT joueur FROM joueurs WHERE pseudo = ? COLLATE NOCASE").bind(p).first();
        if (pris && pris.joueur !== b.joueur) return json(req, { erreur: "Ce pseudo est déjà pris." }, 409);
        await env.DB.prepare("INSERT INTO joueurs (joueur, pseudo, cree) VALUES (?, ?, ?) ON CONFLICT(joueur) DO UPDATE SET pseudo = excluded.pseudo").bind(b.joueur, p, Date.now()).run();
        return json(req, { ok: true, pseudo: p });
      }
      if (req.method === "GET" && u.pathname === "/quiz-cle") return json(req, (await cleQuiz(env)).pub);
      if (req.method === "POST" && u.pathname === "/reponse") {
        const b = await req.json().catch(() => ({})); const i = Number(b.i), ch = Number(b.choix);
        if (!joueurOk(b.joueur) || typeof b.quiz !== "string" || !Number.isInteger(i) || !Number.isInteger(ch) || ch < 0 || ch > 9) return json(req, { erreur: "requête" }, 400);
        const Q = (await quizzes()).find(q => q.id === b.quiz); const x = Q && Array.isArray(Q.questions) ? Q.questions[i] : null;
        if (!x) return json(req, { erreur: "quiz inconnu" }, 404);
        if (Q.id.slice(0, 10) !== parisDate()) { const sol = await solution(env, Q.id, i, x); return json(req, { bonne: sol.b, explication: sol.e, choix: ch, ancien: true }); }
        await env.DB.prepare(T_REP).run();
        await env.DB.prepare("INSERT OR IGNORE INTO reponses (joueur, quiz, i, choix, cree) VALUES (?, ?, ?, ?, ?)").bind(b.joueur, Q.id, i, ch, Date.now()).run();
        const g = await env.DB.prepare("SELECT choix FROM reponses WHERE joueur = ? AND quiz = ? AND i = ?").bind(b.joueur, Q.id, i).first();
        const sol = await solution(env, Q.id, i, x); return json(req, { bonne: sol.b, explication: sol.e, choix: g ? g.choix : ch });
      }
      if (req.method === "GET" && u.pathname === "/mieux") {
        const q = String(u.searchParams.get("quiz") || "").slice(0, 20), sc = Number(u.searchParams.get("score"));
        if (!Number.isFinite(sc)) return json(req, { erreur: "requête" }, 400);
        const r = await env.DB.prepare("SELECT SUM(CASE WHEN score < ? THEN 1 ELSE 0 END) AS moins, COUNT(*) AS n FROM scores WHERE quiz = ?").bind(sc, q).first();
        return json(req, { mieux: r && r.n ? Math.round(100 * r.moins / r.n) : null, joueurs: r ? r.n : 0 });
      }
      if (req.method === "POST" && u.pathname === "/score") {
        const b = await req.json();
        if (!joueurOk(b.joueur) || typeof b.quiz !== "string" || !Array.isArray(b.reponses)) return json(req, { erreur: "requête" }, 400);
        const jr = await env.DB.prepare("SELECT 1 FROM joueurs WHERE joueur = ?").bind(b.joueur).first();
        if (!jr) return json(req, { erreur: "Choisis d'abord un pseudo." }, 403);
        const Q = (await quizzes()).find(q => q.id === b.quiz);
        if (!Q || !Array.isArray(Q.questions)) return json(req, { erreur: "quiz inconnu" }, 404);
        const age = (Date.parse(parisDate()) - Date.parse(Q.id.slice(0, 10))) / 864e5;
        if (!(age >= 0 && age <= 7)) return json(req, { erreur: "Ce quiz est trop ancien pour le classement." }, 400);
        const total = Q.questions.length; let score = 0;
        const chiffre = Q.questions.some(q => Array.isArray(q.c));
        let gardes = {}; if (chiffre) { await env.DB.prepare(T_REP).run(); for (const x of (await env.DB.prepare("SELECT i, choix FROM reponses WHERE joueur = ? AND quiz = ?").bind(b.joueur, Q.id).all()).results) gardes[x.i] = x.choix; }
        for (let i = 0; i < total; i++) { const sol = await solution(env, Q.id, i, Q.questions[i]); const ch = chiffre && (gardes[i] !== undefined || Q.id >= "2027-01-02") ? gardes[i] : Number(b.reponses[i]); if (sol && ch === sol.b) score++; }
        const avant = await podium(env);
        const r = await env.DB.prepare("INSERT OR IGNORE INTO scores (joueur, quiz, semaine, score, total, cree) VALUES (?, ?, ?, ?, ?, ?)").bind(b.joueur, Q.id, semaine(), score, total, Date.now()).run();
        if (r.meta.changes > 0 && score > 0 && ctx) ctx.waitUntil(doublage(env, avant, b.joueur).catch(() => {}));
        const rang = await env.DB.prepare("SELECT SUM(CASE WHEN score < ? THEN 1 ELSE 0 END) AS moins, COUNT(*) AS n FROM scores WHERE quiz = ? AND joueur != ?").bind(score, Q.id, b.joueur).first();
        return json(req, { ok: true, score, total, deja: r.meta.changes === 0, mieux: rang && rang.n ? Math.round(100 * rang.moins / rang.n) : null, joueurs: rang ? rang.n : 0 });
      }
      if (req.method === "POST" && (u.pathname === "/hit" || u.pathname === "/ouvre")) { // « /ouvre » : même compteur, adresse que les bloqueurs de pub ne coupent pas
        const b = await req.json().catch(() => ({})); const jour = parisDate();
        const page = PAGES.includes(b.page) ? b.page : "journal"; const app = b.appareil === "mobile" || b.appareil === "tablette" ? b.appareil : "ordi";
        const cles = ["vues", "page:" + page]; if (b.nouveau === true) cles.push("visiteurs", "app:" + app);
        // Provenance (une fois par jour et par appareil) : seulement la catégorie de source et le pays donné par Cloudflare, jamais l'adresse IP ni le lien exact.
        if (b.nouveau === true || typeof b.source === "string") { cles.push("src:" + (SOURCES.includes(b.source) ? b.source : "direct")); const pays = req.cf && /^[A-Z]{2}$/.test(req.cf.country || "") ? req.cf.country : "XX"; cles.push("pays:" + pays); }
        await env.DB.batch(cles.map(c => env.DB.prepare("INSERT INTO stats (jour, cle, n) VALUES (?, ?, 1) ON CONFLICT(jour, cle) DO UPDATE SET n = n + 1").bind(jour, c)));
        return json(req, { ok: true });
      }
      if (req.method === "POST" && u.pathname === "/art") {
        const b = await req.json().catch(() => ({}));
        if (!ART_T.includes(b.t) || typeof b.slug !== "string" || !/^[a-z0-9-]{3,100}$/.test(b.slug)) return json(req, { erreur: "requête" }, 400);
        let ok = false; try { ok = (await slugsArticles()).has(b.slug); } catch (e) {}
        if (!ok) return json(req, { erreur: "article inconnu" }, 404);
        await env.DB.prepare("INSERT INTO stats (jour, cle, n) VALUES (?, ?, 1) ON CONFLICT(jour, cle) DO UPDATE SET n = n + 1").bind(parisDate(), "art:" + b.t + ":" + b.slug).run();
        return json(req, { ok: true });
      }
      if (req.method === "GET" && u.pathname === "/vapid") return json(req, { cle: (await vapid(env)).pub });
      if (req.method === "POST" && (u.pathname === "/abo" || u.pathname === "/desabo" || u.pathname === "/abo-test")) {
        const b = await req.json().catch(() => ({})); const ep = String(b.endpoint || "");
        if (!PUSH_HOTES.test(ep) || ep.length > 800) return json(req, { erreur: "adresse" }, 400);
        if (u.pathname === "/desabo") { await env.DB.prepare("DELETE FROM abos WHERE endpoint = ?").bind(ep).run(); return json(req, { ok: true }); }
        if (u.pathname === "/abo") {
          const k = b.keys || {}; if (!/^[A-Za-z0-9_-]{80,100}$/.test(k.p256dh || "") || !/^[A-Za-z0-9_-]{16,32}$/.test(k.auth || "")) return json(req, { erreur: "clés" }, 400);
          const n = (await env.DB.prepare("SELECT COUNT(*) AS n FROM abos").first()).n; if (n >= 5000) return json(req, { erreur: "complet" }, 429);
          await env.DB.prepare("INSERT INTO abos (endpoint, p256dh, auth, cree) VALUES (?, ?, ?, ?) ON CONFLICT(endpoint) DO UPDATE SET p256dh = excluded.p256dh, auth = excluded.auth").bind(ep, k.p256dh, k.auth, Date.now()).run();
          return json(req, { ok: true });
        }
        const a = await env.DB.prepare("SELECT endpoint, p256dh, auth FROM abos WHERE endpoint = ?").bind(ep).first(); if (!a) return json(req, { erreur: "Cet appareil n'est pas abonné." }, 404);
        const t = await env.DB.prepare("SELECT n FROM stats WHERE jour = ? AND cle = 'notif-test'").bind(parisDate()).first(); if (t && t.n >= 300) return json(req, { erreur: "Trop d'essais aujourd'hui." }, 429);
        await compte(env, "notif-test"); const s = await envoie(env, a, { title: "🔔 Ça marche !", body: "Tu recevras l'actu du jour chaque matin vers 8 h 50.", url: SITE + "/" });
        return json(req, s >= 200 && s < 300 ? { ok: true } : { erreur: "Le service de notifications a refusé (" + s + ")." }, s >= 200 && s < 300 ? 200 : 502);
      }
      if (req.method === "POST" && u.pathname === "/abo-sujets") {
        const b = await req.json().catch(() => ({})); const ep = String(b.endpoint || "");
        if (!PUSH_HOTES.test(ep) || ep.length > 800) return json(req, { erreur: "adresse" }, 400);
        const l = Array.isArray(b.sujets) ? [...new Set(b.sujets.filter(k => typeof k === "string" && /^[a-z0-9-]{1,80}$/.test(k)))].slice(0, 40) : null; if (!l) return json(req, { erreur: "sujets" }, 400);
        try { await env.DB.prepare("ALTER TABLE abos ADD COLUMN sujets TEXT").run(); } catch (e) {}
        await env.DB.prepare("UPDATE abos SET sujets = ? WHERE endpoint = ?").bind(l.length ? JSON.stringify(l) : null, ep).run();
        return json(req, { ok: true });
      }
      if (req.method === "POST" && u.pathname === "/abo-joueur") {
        const b = await req.json().catch(() => ({})); const ep = String(b.endpoint || "");
        if (!PUSH_HOTES.test(ep) || ep.length > 800) return json(req, { erreur: "adresse" }, 400);
        const j = b.joueur == null ? null : joueurOk(b.joueur) ? b.joueur : undefined; if (j === undefined) return json(req, { erreur: "joueur" }, 400);
        try { await env.DB.prepare("ALTER TABLE abos ADD COLUMN joueur TEXT").run(); } catch (e) {}
        await env.DB.prepare("UPDATE abos SET joueur = ? WHERE endpoint = ?").bind(j, ep).run();
        return json(req, { ok: true });
      }
      // Sponsor : un seul à la fois, réglé depuis la page de stats (accès éditeur). Affiché sur le site une fois par jour et par appareil.
      if (u.pathname === "/sponsor" || u.pathname === "/sponsor/admin") {
        await env.DB.prepare("CREATE TABLE IF NOT EXISTS sponsor (id INTEGER PRIMARY KEY, lien TEXT, description TEXT, photo TEXT, actif INTEGER, debut INTEGER, fin INTEGER, maj INTEGER)").run();
        if (req.method === "GET" && u.pathname === "/sponsor") {
          const s = await env.DB.prepare("SELECT lien, description, photo, maj, parjour FROM sponsor WHERE id = 1 AND actif = 1 AND fin > ?").bind(Date.now()).first();
          if (!s) return json(req, {});
          const pj = Math.max(1, Math.min(10, s.parjour || 1));
          // Appareils appareillés (même identifiant de joueur) : le sponsor n'est montré qu'une fois par jour pour l'ensemble.
          const jr = u.searchParams.get("joueur");
          if (joueurOk(jr)) {
            await env.DB.prepare("CREATE TABLE IF NOT EXISTS sponsor_vus (joueur TEXT NOT NULL, jour TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (joueur, jour))").run();
            const jour = parisDate();
            if (u.searchParams.get("vu") === "1") { await env.DB.prepare("INSERT INTO sponsor_vus (joueur, jour, n) VALUES (?, ?, 1) ON CONFLICT(joueur, jour) DO UPDATE SET n = n + 1").bind(jr, jour).run(); await env.DB.prepare("DELETE FROM sponsor_vus WHERE jour < ?").bind(parisDate(Date.now() - 3 * 864e5)).run(); return json(req, { ok: true }); }
            const vu = await env.DB.prepare("SELECT n FROM sponsor_vus WHERE joueur = ? AND jour = ?").bind(jr, jour).first();
            if (vu && vu.n >= pj) return json(req, { deja: true });
          }
          return json(req, { lien: s.lien, description: s.description, photo: s.photo || "", v: s.maj, parjour: pj });
        }
        const refus = await acces(req, env); if (refus) return json(req, { erreur: refus }, 401);
        try { await env.DB.prepare("ALTER TABLE sponsor ADD COLUMN parjour INTEGER").run(); } catch (e) {}
        if (req.method === "GET") return json(req, { sponsor: await env.DB.prepare("SELECT lien, description, photo, actif, debut, fin, maj, parjour FROM sponsor WHERE id = 1").first() });
        if (req.method === "POST") {
          const b = await req.json().catch(() => ({}));
          const lien = String(b.lien || "").trim(), desc = String(b.description || "").trim().slice(0, 300), photo = String(b.photo || "");
          if (lien && !/^https:\/\/[^\s"'<>]{3,500}$/.test(lien)) return json(req, { erreur: "Le lien doit commencer par https://" }, 400);
          if (photo && (photo.length > 700000 || !/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(photo))) return json(req, { erreur: "Photo invalide ou trop lourde." }, 400);
          const mois = Math.max(0, Math.min(24, parseInt(b.mois, 10) || 0)), jours = Math.max(0, Math.min(365, parseInt(b.jours, 10) || 0)), actif = b.actif ? 1 : 0;
          const ex = await env.DB.prepare("SELECT debut, fin FROM sponsor WHERE id = 1").first();
          let debut = ex ? ex.debut : 0, fin = ex ? ex.fin : 0;
          if (mois + jours > 0) { const d = new Date(); d.setUTCMonth(d.getUTCMonth() + mois); d.setUTCDate(d.getUTCDate() + jours); debut = Date.now(); fin = d.getTime(); }
          if (actif && (!lien || !desc)) return json(req, { erreur: "Il faut au moins un lien et une description." }, 400);
          if (actif && !(fin > Date.now())) return json(req, { erreur: "Choisis une durée (mois ou jours)." }, 400);
          const parjour = Math.max(1, Math.min(10, parseInt(b.parjour, 10) || 1));
          await env.DB.prepare("INSERT OR REPLACE INTO sponsor (id, lien, description, photo, actif, debut, fin, maj, parjour) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)").bind(lien, desc, photo, actif, debut, fin, Date.now(), parjour).run();
          return json(req, { ok: true, fin });
        }
      }
      if (req.method === "GET" && u.pathname === "/stats") {
        const refus = await acces(req, env); if (refus) return json(req, { erreur: refus }, 401);
        const depuis = parisDate(Date.now() - 59 * 864e5), sem = semaine();
        const { results: jours } = await env.DB.prepare("SELECT jour, cle, n FROM stats WHERE jour >= ? ORDER BY jour").bind(depuis).all();
        const joueurs = (await env.DB.prepare("SELECT COUNT(*) AS n FROM joueurs").first()).n;
        const parties = await env.DB.prepare("SELECT COUNT(*) AS n, COALESCE(AVG(score * 1.0 / total), 0) AS moy FROM scores").first();
        const semP = (await env.DB.prepare("SELECT COUNT(*) AS n FROM scores WHERE semaine = ?").bind(sem).first()).n;
        const { results: quiz } = await env.DB.prepare("SELECT quiz, COUNT(*) AS n, AVG(score * 1.0 / total) AS moy FROM scores GROUP BY quiz ORDER BY quiz DESC LIMIT 14").all();
        const abonnes = (await env.DB.prepare("SELECT COUNT(*) AS n FROM abos").first()).n;
        return json(req, { maj: Date.now(), abonnes, semaine: sem, jours, joueurs, parties: parties.n, moyenne: parties.moy, partiesSemaine: semP, quiz });
      }
      if (u.pathname === "/duel") {
        const ok = id => typeof id === "string" && (id === parisDate() || id === parisDate(Date.now() - 864e5));
        const total = async (id, v) => { const { results } = await env.DB.prepare("SELECT choix, COUNT(*) AS n FROM votes WHERE duel = ? GROUP BY choix").bind(id).all(); const c = [0, 0]; results.forEach(r => { if (r.choix === 0 || r.choix === 1) c[r.choix] = r.n; }); let moi = null; if (joueurOk(v)) { const m = await env.DB.prepare("SELECT choix FROM votes WHERE duel = ? AND votant = ?").bind(id, v).first(); if (m) moi = m.choix; } return { a: c[0], b: c[1], moi }; };
        if (req.method === "GET") { const id = u.searchParams.get("id"); if (!ok(id)) return json(req, { erreur: "duel" }, 400); return json(req, await total(id, u.searchParams.get("votant"))); }
        if (req.method === "POST") { const b = await req.json(); if (!ok(b.id) || !joueurOk(b.votant) || (b.choix !== 0 && b.choix !== 1)) return json(req, { erreur: "vote" }, 400);
          await env.DB.prepare("INSERT OR IGNORE INTO votes (duel, votant, choix, cree) VALUES (?, ?, ?, ?)").bind(b.id, b.votant, b.choix, Date.now()).run(); return json(req, await total(b.id, b.votant)); }
      }
      if (req.method === "POST" && u.pathname === "/idee") {
        const b = await req.json(); const t = String(b.texte || "").trim().slice(0, 600); const type = TYPES.includes(b.type) ? b.type : "autre";
        if (!joueurOk(b.votant) || t.length < 5) return json(req, { erreur: "Écris au moins 5 caractères." }, 400);
        const jour = parisDate();
        const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM idees WHERE jour = ? AND votant = ?").bind(jour, b.votant).first();
        const tot = await env.DB.prepare("SELECT COUNT(*) AS n FROM idees WHERE jour = ?").bind(jour).first();
        if (n.n >= 5 || tot.n >= 300) return json(req, { erreur: "Trop de messages aujourd'hui, réessaie demain." }, 429);
        await env.DB.prepare("INSERT INTO idees (jour, votant, type, texte, cree) VALUES (?, ?, ?, ?, ?)").bind(jour, b.votant, type, t, Date.now()).run();
        return json(req, { ok: true });
      }
      if (req.method === "GET" && u.pathname === "/idees") {
        const refus = await acces(req, env); if (refus) return json(req, { erreur: refus }, 401);
        const { results } = await env.DB.prepare("SELECT type, texte, cree FROM idees ORDER BY cree DESC LIMIT 100").all();
        return json(req, { idees: results });
      }
      // Transfert vers un autre appareil : le navigateur chiffre ses données avec le code avant l'envoi.
      // Le serveur ne reçoit ni le code ni les données en clair, seulement une empreinte (id) et un bloc chiffré, effacé à la lecture ou après 10 minutes.
      if (req.method === "POST" && (u.pathname === "/transfert" || u.pathname === "/transfert/lire")) {
        await env.DB.prepare("CREATE TABLE IF NOT EXISTS transferts (id TEXT PRIMARY KEY, d TEXT NOT NULL, cree INTEGER NOT NULL)").run();
        const lim = Date.now() - 600000;
        await env.DB.prepare("DELETE FROM transferts WHERE cree < ?").bind(lim).run();
        const b = await req.json(); const id = String(b.id || "");
        if (!/^[a-f0-9]{64}$/.test(id)) return json(req, { erreur: "Code invalide." }, 400);
        if (u.pathname === "/transfert") {
          const d = String(b.d || "");
          if (!/^[A-Za-z0-9+/=]{20,300000}$/.test(d)) return json(req, { erreur: "Données invalides." }, 400);
          const n = await env.DB.prepare("SELECT COUNT(*) AS n FROM transferts").first();
          if (n.n >= 500) return json(req, { erreur: "Trop de transferts en cours, réessaie dans quelques minutes." }, 429);
          await env.DB.prepare("INSERT OR REPLACE INTO transferts (id, d, cree) VALUES (?, ?, ?)").bind(id, d, Date.now()).run();
          return json(req, { ok: true });
        }
        const r = await env.DB.prepare("SELECT d FROM transferts WHERE id = ? AND cree >= ?").bind(id, lim).first();
        if (!r) return json(req, { erreur: "Code inconnu ou expiré." }, 404);
        await env.DB.prepare("DELETE FROM transferts WHERE id = ?").bind(id).run();
        return json(req, { d: r.d });
      }
      return json(req, { erreur: "introuvable" }, 404);
    } catch (e) { return json(req, { erreur: "serveur" }, 500); }
  }
};
