// Riceve il form "Partecipa" e lo inoltra al Foglio Google (Apps Script).
// APPS_SCRIPT_URL e SHEET_SECRET sono variabili d'ambiente del progetto Vercel.

const MAX = 200;
// solo testo: un campo inviato come oggetto o lista diventa vuoto (prima faceva crollare la funzione)
const clean = v => (typeof v === 'string' || typeof v === 'number' ? String(v) : '').trim().slice(0, MAX);
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
// la lista chiude qui, non solo nel conto alla rovescia della pagina: stessa data di CHIUSURA in index.html
const CHIUSURA = Date.parse('2026-12-26T23:00:00+01:00');

module.exports = async (req, res) => {
  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST');
    return res.status(405).json({ ok: false });
  }

  const url = process.env.APPS_SCRIPT_URL;
  const segreto = process.env.SHEET_SECRET;
  if (!url || !segreto) return res.status(503).json({ ok: false, error: 'non_configurato' });

  // il sito invia sempre JSON: così un altro sito non può far partire iscrizioni con un semplice form nascosto
  if (!String(req.headers?.['content-type'] || '').toLowerCase().startsWith('application/json')) {
    return res.status(415).json({ ok: false, error: 'formato' });
  }

  // dopo la chiusura non arriva più niente al foglio, qualunque cosa mandi la pagina
  if (Date.now() >= CHIUSURA) return res.status(403).json({ ok: false, error: 'chiusa' });

  const b = req.body && typeof req.body === 'object' ? req.body : {};
  // campo nascosto: le persone non lo vedono, i bot lo compilano
  if (clean(b.sito)) return res.status(200).json({ ok: true });

  const dati = {
    nome: clean(b.nome),
    email: clean(b.email),
    invitato: clean(b.invitato),
    pagato: b.pagato === 'on' || b.pagato === true, // casella "Ho pagato la quota"
  };
  if (!dati.nome || !dati.invitato || !EMAIL.test(dati.email)) {
    return res.status(400).json({ ok: false, error: 'dati_mancanti' });
  }

  try {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...dati, segreto }),
      redirect: 'follow',
      // il foglio mette in fila le iscrizioni simultanee (fino a 20 s): aspettiamo un po' di più per non dare un falso errore
      signal: AbortSignal.timeout(25000),
    });
    const j = await r.json().catch(() => null);
    if (!r.ok || !j || !j.ok) throw new Error(`risposta del foglio: ${r.status}`);
    return res.status(200).json({ ok: true });
  } catch (e) {
    console.error('Iscrizione non salvata:', e.message);
    return res.status(502).json({ ok: false, error: 'non_salvato' });
  }
};
