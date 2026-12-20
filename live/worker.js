// FairStay live: a small gateway between the page on GitHub Pages and the price sources a browser may not call.
//
// Why it exists: Xotelo (TripAdvisor's price comparison, free) sends no CORS header, checked 20.12.2026, so a
// browser cannot read its answers; Travelpayouts needs a token that must not stand in a public page. This worker
// runs on Cloudflare's free plan (100,000 calls a day) and only forwards three narrow questions:
//   GET /hotels?keys=g1-d2,...&in=2027-01-10&out=2027-01-17&adults=2&rooms=1
//       nightly rate per booking site for each property (Xotelo /rates, rate per room and night, often without
//       Bali's 21 % taxes), answers cached for 30 minutes
//   GET /fluege?von=FRA&hin=2027-01-10&zurueck=2027-01-24   (zurueck empty: one way)
//       cheapest fares for exactly these days (Travelpayouts prices_for_dates, fares seen by Aviasales users in the
//       last 48 hours), price per person
//   GET /kalender?von=FRA&monat=2027-01
//       cheapest round trip per departure day of a month (the same source)
//   GET /matrix?von=FRA&hin=2027-01-10&zurueck=2027-01-24
//       cheapest round trip per pair of days, departure and return each up to 3 days earlier or later
//       (Travelpayouts week matrix, merged with the cheapest fares of the two months)
//   GET /  which sources are ready
// Nothing is stored except Cloudflare's short cache; no visitor data is kept.

const XOTELO = "https://data.xotelo.com/api/rates";
const TRAVELPAYOUTS = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates";
const WOCHE = "https://api.travelpayouts.com/v2/prices/week-matrix";
const ZIEL = "DPS";
const MAX_KEYS = 20; // Cloudflare's free plan allows 50 requests to other hosts per call
const GLEICHZEITIG = 8; // requests to Xotelo at the same time: it is run by one person
const CACHE_SEKUNDEN = 1800;
const ZEITLIMIT_MS = 15000;
const STANDARD_ORIGINS = "https://hanoi96international-gif.github.io";

const KEY = /^g\d{1,9}-d\d{1,12}$/;
const IATA = /^[A-Z]{3}$/;
const TAG = /^\d{4}-\d{2}-\d{2}$/;
const MONAT = /^\d{4}-\d{2}$/;

function tageZwischen(a, b) {
  return Math.round((Date.parse(b + "T00:00:00Z") - Date.parse(a + "T00:00:00Z")) / 86400000);
}

function heuteUtc(jetzt) {
  return new Date(jetzt).toISOString().slice(0, 10);
}

function ganzzahl(wert, min, max) {
  if (!/^\d{1,3}$/.test(wert || "")) return null;
  const n = Number(wert);
  return n >= min && n <= max ? n : null;
}

function datumOk(tag, heute, maxTage = 500) {
  if (!TAG.test(tag || "") || Number.isNaN(Date.parse(tag + "T00:00:00Z"))) return false;
  const d = tageZwischen(heute, tag);
  return d >= -1 && d <= maxTage; // -1: it may still be yesterday somewhere
}

function antwort(daten, status, kopf, cacheSekunden = 0) {
  return new Response(JSON.stringify(daten), {
    status,
    headers: {
      ...kopf,
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": cacheSekunden ? `public, max-age=${cacheSekunden}` : "no-store",
    },
  });
}

function corsKopf(origin, erlaubt) {
  const kopf = { Vary: "Origin", "X-Content-Type-Options": "nosniff" };
  if (origin && erlaubt.includes(origin)) {
    kopf["Access-Control-Allow-Origin"] = origin;
    kopf["Access-Control-Allow-Methods"] = "GET, OPTIONS";
    kopf["Access-Control-Max-Age"] = "86400";
  }
  return kopf;
}

// Rates of one answer: [[site, rate], ...], cheapest first; broken entries are skipped.
export function ratenAus(daten) {
  const raten = new Map();
  for (const r of (daten && daten.result && daten.result.rates) || []) {
    const name = typeof r.name === "string" ? r.name.trim().slice(0, 60) : "";
    if (name && typeof r.rate === "number" && r.rate > 0 && r.rate < 100000)
      raten.set(name, Math.min(r.rate, raten.get(name) ?? Infinity));
  }
  return [...raten].sort((a, b) => a[1] - b[1]);
}

// Fares of a Travelpayouts answer, trimmed to what the page shows.
export function tarifeAus(daten) {
  if (!daten || daten.success === false || !Array.isArray(daten.data)) return [];
  const zahl = v => (typeof v === "number" && Number.isFinite(v) ? v : null);
  const text = (v, n) => (typeof v === "string" ? v.slice(0, n) : "");
  const tarife = [];
  for (const e of daten.data) {
    if (!e || typeof e !== "object" || !(zahl(e.price) > 0)) continue;
    const link = text(e.link, 300);
    tarife.push({
      preis: e.price,
      airline: text(e.airline, 3),
      hin: text(e.departure_at, 25),
      zurueck: text(e.return_at, 25),
      umstiege: zahl(e.transfers),
      rueck_umstiege: zahl(e.return_transfers),
      dauer_hin: zahl(e.duration_to),
      dauer_rueck: zahl(e.duration_back),
      link: link.startsWith("/") ? link : "",
    });
  }
  return tarife.sort((a, b) => a.preis - b.preis);
}

// The week matrix: one entry per pair of days, `value` the price per person
export function matrixAus(daten) {
  if (!daten || daten.success === false || !Array.isArray(daten.data)) return [];
  const paare = [];
  for (const e of daten.data) {
    if (!e || typeof e !== "object") continue;
    const preis = typeof e.value === "number" ? e.value : e.price;
    const hin = typeof e.depart_date === "string" ? e.depart_date.slice(0, 10) : "";
    const zurueck = typeof e.return_date === "string" ? e.return_date.slice(0, 10) : "";
    if (!(typeof preis === "number" && Number.isFinite(preis) && preis > 0) || !TAG.test(hin) || !TAG.test(zurueck)) continue;
    paare.push({ hin, zurueck, preis, umstiege: Number.isInteger(e.number_of_changes) ? e.number_of_changes : null });
  }
  return paare;
}

async function mitGrenze(aufgaben, grenze) {
  const ergebnisse = new Array(aufgaben.length);
  let naechste = 0;
  async function arbeiter() {
    while (naechste < aufgaben.length) {
      const i = naechste++;
      ergebnisse[i] = await aufgaben[i]();
    }
  }
  await Promise.all(Array.from({ length: Math.min(grenze, aufgaben.length) }, arbeiter));
  return ergebnisse;
}

// The gateway; `abruf` and `cache` are replaceable for the tests.
export function erstellen({ abruf = (...a) => fetch(...a), cache = null, jetzt = () => Date.now() } = {}) {
  async function json(url) {
    const signal = typeof AbortSignal !== "undefined" && AbortSignal.timeout ? AbortSignal.timeout(ZEITLIMIT_MS) : undefined;
    const r = await abruf(url, { signal, headers: { "User-Agent": "FairStay-Bali live (price comparison)" } });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }

  async function gemerkt(url, holen) {
    const schluessel = new Request(url);
    if (cache) {
      const alt = await cache.match(schluessel);
      if (alt) return { ...(await alt.json()), cache: true };
    }
    const neu = await holen();
    if (cache && neu && !neu.fehler)
      await cache.put(schluessel, new Response(JSON.stringify(neu), {
        headers: { "Content-Type": "application/json", "Cache-Control": `public, max-age=${CACHE_SEKUNDEN}` },
      }));
    return neu;
  }

  async function hotels(p, heute) {
    const keys = [...new Set((p.get("keys") || "").split(",").filter(Boolean))];
    const ein = p.get("in"), aus = p.get("out");
    const erwachsene = ganzzahl(p.get("adults"), 1, 16), zimmer = ganzzahl(p.get("rooms") || "1", 1, 8);
    if (!keys.length || keys.length > MAX_KEYS || !keys.every(k => KEY.test(k)))
      return [{ fehler: `1 bis ${MAX_KEYS} Schlüssel wie g311298-d12169927` }, 400];
    if (!datumOk(ein, heute) || !datumOk(aus, heute) || tageZwischen(ein, aus) < 1 || tageZwischen(ein, aus) > 30)
      return [{ fehler: "Anreise und Abreise: 1 bis 30 Nächte, ab heute" }, 400];
    if (erwachsene == null || zimmer == null || zimmer > erwachsene)
      return [{ fehler: "1 bis 16 Erwachsene, 1 bis 8 Zimmer, höchstens ein Zimmer je Erwachsenem" }, 400];
    const preise = {};
    await mitGrenze(keys.map(k => async () => {
      const url = `${XOTELO}?${new URLSearchParams({ hotel_key: k, chk_in: ein, chk_out: aus, adults: erwachsene,
        rooms: zimmer, currency: "EUR" })}`;
      try {
        const e = await gemerkt(url, async () => {
          const d = await json(url);
          return d && d.error ? { fehler: "Quelle" } : { raten: ratenAus(d), zeit: new Date(jetzt()).toISOString() };
        });
        preise[k] = e.fehler ? null : { raten: e.raten, zeit: e.zeit };
      } catch (_) {
        preise[k] = null; // timeout or error: the page shows the stored price
      }
    }), GLEICHZEITIG);
    return [{ in: ein, out: aus, adults: erwachsene, rooms: zimmer, preise }, 200, 300];
  }

  async function travelpayouts(params, token) {
    const url = `${TRAVELPAYOUTS}?${new URLSearchParams({ ...params, destination: ZIEL, currency: "eur",
      sorting: "price", direct: "false", unique: "false", page: "1", token })}`;
    // the cache key leaves the token out
    const ohne = `${TRAVELPAYOUTS}?${new URLSearchParams({ ...params })}`;
    return gemerkt(ohne, async () => ({ tarife: tarifeAus(await json(url)), zeit: new Date(jetzt()).toISOString() }));
  }

  async function fluege(p, heute, token) {
    const von = (p.get("von") || "").toUpperCase(), hin = p.get("hin"), zurueck = p.get("zurueck") || "";
    if (!IATA.test(von) || !datumOk(hin, heute, 365) || (zurueck && (!datumOk(zurueck, heute, 400) || zurueck < hin)))
      return [{ fehler: "Abflughafen (IATA), Hinflug ab heute, Rückflug danach" }, 400];
    if (!token) return [{ fehler: "Flugpreise live sind noch nicht eingerichtet" }, 503];
    const e = await travelpayouts({ origin: von, departure_at: hin, ...(zurueck ? { return_at: zurueck } : {}),
      one_way: zurueck ? "false" : "true", limit: "30" }, token);
    return [{ von, hin, zurueck, ...e }, 200, 600];
  }

  async function kalender(p, heute, token) {
    const von = (p.get("von") || "").toUpperCase(), monat = p.get("monat") || "";
    if (!IATA.test(von) || !MONAT.test(monat) || monat < heute.slice(0, 7))
      return [{ fehler: "Abflughafen (IATA) und Monat ab diesem" }, 400];
    if (!token) return [{ fehler: "Flugpreise live sind noch nicht eingerichtet" }, 503];
    const e = await travelpayouts({ origin: von, departure_at: monat, one_way: "false", limit: "1000" }, token);
    // cheapest round trip of 5 to 35 nights per departure day
    const tage = {};
    for (const t of e.tarife || []) {
      const tag = t.hin.slice(0, 10), naechte = t.zurueck ? tageZwischen(tag, t.zurueck.slice(0, 10)) : 0;
      if (TAG.test(tag) && naechte >= 5 && naechte <= 35 && (!tage[tag] || t.preis < tage[tag].preis)) tage[tag] = t;
    }
    return [{ von, monat, tage, zeit: e.zeit }, 200, 1800];
  }

  async function matrix(p, heute, token) {
    const von = (p.get("von") || "").toUpperCase(), hin = p.get("hin"), zurueck = p.get("zurueck");
    if (!IATA.test(von) || !datumOk(hin, heute, 365) || !datumOk(zurueck, heute, 400) || zurueck <= hin)
      return [{ fehler: "Abflughafen (IATA), Hinflug ab heute, Rückflug danach" }, 400];
    if (!token) return [{ fehler: "Flugpreise live sind noch nicht eingerichtet" }, 503];
    const frage = { currency: "eur", origin: von, destination: ZIEL, show_to_affiliates: "true", depart_date: hin, return_date: zurueck };
    const [woche, monate] = await Promise.all([
      gemerkt(`${WOCHE}?${new URLSearchParams(frage)}`, async () => ({ paare: matrixAus(await json(`${WOCHE}?${new URLSearchParams({ ...frage, token })}`)) })),
      travelpayouts({ origin: von, departure_at: hin.slice(0, 7), return_at: zurueck.slice(0, 7), one_way: "false", limit: "1000" }, token),
    ]);
    const beste = new Map();
    const nehmen = (h, z, preis, umstiege) => {
      if (Math.abs(tageZwischen(hin, h)) > 3 || Math.abs(tageZwischen(zurueck, z)) > 3 || z <= h) return;
      const k = `${h}|${z}`, alt = beste.get(k);
      if (!alt || preis < alt.preis) beste.set(k, { hin: h, zurueck: z, preis, umstiege });
    };
    for (const e of woche.paare || []) nehmen(e.hin, e.zurueck, e.preis, e.umstiege);
    for (const t of monate.tarife || []) if (t.zurueck) nehmen(t.hin.slice(0, 10), t.zurueck.slice(0, 10), t.preis, Math.max(t.umstiege ?? 0, t.rueck_umstiege ?? 0));
    return [{ von, hin, zurueck, paare: [...beste.values()], zeit: new Date(jetzt()).toISOString() }, 200, 1800];
  }

  return async function (request, env = {}) {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin") || "";
    const erlaubt = (env.ORIGINS || STANDARD_ORIGINS).split(",").map(s => s.trim()).filter(Boolean);
    const kopf = corsKopf(origin, erlaubt);
    if (origin && !erlaubt.includes(origin)) return antwort({ fehler: "Herkunft nicht erlaubt" }, 403, kopf);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: kopf });
    if (request.method !== "GET") return antwort({ fehler: "nur GET" }, 405, kopf);
    const token = env.TRAVELPAYOUTS_TOKEN || "";
    const heute = heuteUtc(jetzt());
    let ergebnis;
    try {
      if (url.pathname === "/") ergebnis = [{ ok: true, hotels: true, fluege: Boolean(token) }, 200, 300];
      else if (url.pathname === "/hotels") ergebnis = await hotels(url.searchParams, heute);
      else if (url.pathname === "/fluege") ergebnis = await fluege(url.searchParams, heute, token);
      else if (url.pathname === "/kalender") ergebnis = await kalender(url.searchParams, heute, token);
      else if (url.pathname === "/matrix") ergebnis = await matrix(url.searchParams, heute, token);
      else ergebnis = [{ fehler: "unbekannt" }, 404];
    } catch (fehler) {
      ergebnis = [{ fehler: "Quelle nicht erreichbar" }, 502];
    }
    const [daten, status, sekunden = 0] = ergebnis;
    return antwort(daten, status, kopf, sekunden);
  };
}

let standard = null;
export default {
  async fetch(request, env) {
    standard ||= erstellen({ cache: typeof caches !== "undefined" ? caches.default : null });
    return standard(request, env);
  },
};
