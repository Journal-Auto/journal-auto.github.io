// Classement du quiz du Journal auto : pseudo seulement, aucun e-mail, aucune adresse IP gardée.
// Duel du jour : un vote par appareil (identifiant tiré au hasard), seuls les totaux sont affichés.
// Contact / boîte à idées : messages lisibles seulement avec l'accès éditeur, sans IP.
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
const joueurOk = j => typeof j === "string" && /^[a-f0-9]{32}$/.test(j);
async function quizzes() { const r = await fetch(SITE + "/quiz.json", { cf: { cacheTtl: 120, cacheEverything: true } }); if (!r.ok) throw new Error("quiz"); const j = await r.json(); return Array.isArray(j.quiz) ? j.quiz : []; }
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
export default {
  async fetch(req, env) {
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
        Q.questions.forEach((q, i) => { if (Number(b.reponses[i]) === q.bonne) score++; });
        const r = await env.DB.prepare("INSERT OR IGNORE INTO scores (joueur, quiz, semaine, score, total, cree) VALUES (?, ?, ?, ?, ?, ?)").bind(b.joueur, Q.id, semaine(), score, total, Date.now()).run();
        return json(req, { ok: true, score, total, deja: r.meta.changes === 0 });
      }
      if (req.method === "POST" && u.pathname === "/hit") {
        const b = await req.json().catch(() => ({})); const jour = parisDate();
        const page = PAGES.includes(b.page) ? b.page : "journal"; const app = b.appareil === "mobile" ? "mobile" : "ordi";
        const cles = ["vues", "page:" + page]; if (b.nouveau === true) cles.push("visiteurs", "app:" + app);
        await env.DB.batch(cles.map(c => env.DB.prepare("INSERT INTO stats (jour, cle, n) VALUES (?, ?, 1) ON CONFLICT(jour, cle) DO UPDATE SET n = n + 1").bind(jour, c)));
        return json(req, { ok: true });
      }
      if (req.method === "GET" && u.pathname === "/stats") {
        const refus = await acces(req, env); if (refus) return json(req, { erreur: refus }, 401);
        const depuis = parisDate(Date.now() - 59 * 864e5), sem = semaine();
        const { results: jours } = await env.DB.prepare("SELECT jour, cle, n FROM stats WHERE jour >= ? ORDER BY jour").bind(depuis).all();
        const joueurs = (await env.DB.prepare("SELECT COUNT(*) AS n FROM joueurs").first()).n;
        const parties = await env.DB.prepare("SELECT COUNT(*) AS n, COALESCE(AVG(score * 1.0 / total), 0) AS moy FROM scores").first();
        const semP = (await env.DB.prepare("SELECT COUNT(*) AS n FROM scores WHERE semaine = ?").bind(sem).first()).n;
        const { results: quiz } = await env.DB.prepare("SELECT quiz, COUNT(*) AS n, AVG(score * 1.0 / total) AS moy FROM scores GROUP BY quiz ORDER BY quiz DESC LIMIT 14").all();
        return json(req, { maj: Date.now(), semaine: sem, jours, joueurs, parties: parties.n, moyenne: parties.moy, partiesSemaine: semP, quiz });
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
      return json(req, { erreur: "introuvable" }, 404);
    } catch (e) { return json(req, { erreur: "serveur" }, 500); }
  }
};
