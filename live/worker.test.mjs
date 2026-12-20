// Tests of the live gateway with a fake upstream: node --test live/
import assert from "node:assert/strict";
import test from "node:test";
import { erstellen, matrixAus, ratenAus, tarifeAus } from "./worker.js";

const ORIGIN = "https://hanoi96international-gif.github.io";
const JETZT = Date.parse("2026-12-20T12:00:00Z");

function gateway(antworten, aufrufe = []) {
  const abruf = async (url) => {
    aufrufe.push(String(url));
    const u = new URL(url);
    const a = antworten(u);
    if (a instanceof Error) throw a;
    return new Response(JSON.stringify(a), { status: 200 });
  };
  const speicher = new Map();
  const cache = {
    match: async (r) => (speicher.has(r.url) ? speicher.get(r.url).clone() : undefined),
    put: async (r, resp) => { speicher.set(r.url, resp.clone()); },
  };
  return erstellen({ abruf, cache, jetzt: () => JETZT });
}

const frage = (g, pfad, env = {}, origin = ORIGIN) =>
  g(new Request("https://fairstay-live.example.workers.dev" + pfad, { headers: origin ? { Origin: origin } : {} }), env);

test("rates per site, cheapest first, broken entries skipped", () => {
  assert.deepEqual(ratenAus({ result: { rates: [{ name: "Agoda.com", rate: 45 }, { name: "Expedia.com", rate: 60 },
    { name: "", rate: 10 }, { name: "Vio", rate: "7" }, { name: "Agoda.com", rate: 44 }] } }),
  [["Agoda.com", 44], ["Expedia.com", 60]]);
  assert.deepEqual(ratenAus({ error: "x" }), []);
});

test("hotels: forwards dates and guests, caches, CORS only for the page", async () => {
  const aufrufe = [];
  const g = gateway(u => ({ error: null, result: { rates: [{ name: "Booking.com", rate: u.searchParams.get("hotel_key").endsWith("1") ? 80 : 120 }] } }), aufrufe);
  const pfad = "/hotels?keys=g311298-d1,g311298-d2&in=2027-01-10&out=2027-01-17&adults=4&rooms=2";
  let r = await frage(g, pfad);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get("Access-Control-Allow-Origin"), ORIGIN);
  const d = await r.json();
  assert.deepEqual(d.preise["g311298-d1"].raten, [["Booking.com", 80]]);
  assert.deepEqual(d.preise["g311298-d2"].raten, [["Booking.com", 120]]);
  assert.equal(aufrufe.length, 2);
  const q = new URL(aufrufe[0]).searchParams;
  assert.equal(q.get("adults"), "4"); assert.equal(q.get("rooms"), "2"); assert.equal(q.get("chk_out"), "2027-01-17");
  r = await frage(g, pfad);
  assert.equal(r.status, 200);
  assert.equal(aufrufe.length, 2, "second time from the cache");
  r = await frage(g, pfad, {}, "https://boese.example");
  assert.equal(r.status, 403);
  assert.equal(r.headers.get("Access-Control-Allow-Origin"), null);
});

test("hotels: a failing property gives null, the others still come", async () => {
  const g = gateway(u => (u.searchParams.get("hotel_key") === "g1-d1" ? new Error("timeout") : { result: { rates: [{ name: "Agoda.com", rate: 50 }] } }));
  const d = await (await frage(g, "/hotels?keys=g1-d1,g1-d2&in=2026-12-23&out=2026-12-26&adults=2")).json();
  assert.equal(d.preise["g1-d1"], null);
  assert.deepEqual(d.preise["g1-d2"].raten, [["Agoda.com", 50]]);
});

test("hotels: bad questions are refused before anything is asked", async () => {
  const aufrufe = [];
  const g = gateway(() => ({}), aufrufe);
  for (const pfad of [
    "/hotels?keys=../etc&in=2027-01-10&out=2027-01-12&adults=2",
    "/hotels?keys=g1-d1&in=2027-01-10&out=2027-01-10&adults=2",
    "/hotels?keys=g1-d1&in=2026-11-01&out=2026-11-03&adults=2",
    "/hotels?keys=g1-d1&in=2027-01-10&out=2027-03-10&adults=2",
    "/hotels?keys=g1-d1&in=2027-01-10&out=2027-01-12&adults=1&rooms=2",
    "/hotels?keys=" + Array.from({ length: 21 }, (_, i) => `g1-d${i}`).join(",") + "&in=2027-01-10&out=2027-01-12&adults=2",
  ]) assert.equal((await frage(g, pfad)).status, 400, pfad);
  assert.equal(aufrufe.length, 0);
});

test("flights need the token, which never leaves the worker", async () => {
  const aufrufe = [];
  const g = gateway(() => ({ success: true, data: [
    { price: 812, airline: "QR", departure_at: "2027-01-10T21:40:00+01:00", return_at: "2027-01-24T00:45:00+08:00", transfers: 1, return_transfers: 1, duration_to: 1180, link: "/search/FRA1001DPS24011?t=x" },
    { price: 699, airline: "TK", departure_at: "2027-01-10T13:35:00+01:00", return_at: "2027-01-24T21:00:00+08:00", transfers: 1, link: "https://boese.example" },
  ] }), aufrufe);
  assert.equal((await frage(g, "/fluege?von=FRA&hin=2027-01-10&zurueck=2027-01-24")).status, 503);
  const r = await frage(g, "/fluege?von=fra&hin=2027-01-10&zurueck=2027-01-24", { TRAVELPAYOUTS_TOKEN: "geheim" });
  const d = await r.json();
  assert.deepEqual(d.tarife.map(t => t.preis), [699, 812]);
  assert.equal(d.tarife[0].link, "", "only paths of the source");
  assert.equal(new URL(aufrufe[0]).searchParams.get("token"), "geheim");
  assert.ok(!JSON.stringify(d).includes("geheim"));
  const k = await (await frage(g, "/kalender?von=FRA&monat=2027-01", { TRAVELPAYOUTS_TOKEN: "geheim" })).json();
  assert.equal(k.tage["2027-01-10"].preis, 699);
  assert.deepEqual(tarifeAus({ success: false }), []);
});

test("matrix: pairs of days around the trip, week matrix and month fares merged", async () => {
  const aufrufe = [];
  const g = gateway(u => (u.pathname.endsWith("week-matrix")
    ? { success: true, data: [
      { depart_date: "2027-01-10", return_date: "2027-01-24", value: 760, number_of_changes: 1 },
      { depart_date: "2027-01-11", return_date: "2027-01-23", value: 720, number_of_changes: 2 },
      { depart_date: "2027-01-02", return_date: "2027-01-24", value: 500 },
      { depart_date: "kaputt", return_date: "2027-01-24", value: 1 },
    ] }
    : { success: true, data: [
      { price: 699, departure_at: "2027-01-10T13:35:00+01:00", return_at: "2027-01-24T21:00:00+08:00", transfers: 1, return_transfers: 0 },
      { price: 650, departure_at: "2027-01-20T13:35:00+01:00", return_at: "2027-01-30T21:00:00+08:00", transfers: 1 },
    ] }), aufrufe);
  assert.equal((await frage(g, "/matrix?von=FRA&hin=2027-01-10&zurueck=2027-01-24")).status, 503);
  assert.equal((await frage(g, "/matrix?von=FRA&hin=2027-01-24&zurueck=2027-01-10", { TRAVELPAYOUTS_TOKEN: "geheim" })).status, 400);
  const d = await (await frage(g, "/matrix?von=FRA&hin=2027-01-10&zurueck=2027-01-24", { TRAVELPAYOUTS_TOKEN: "geheim" })).json();
  const nach = Object.fromEntries(d.paare.map(p => [`${p.hin}|${p.zurueck}`, p.preis]));
  assert.deepEqual(nach, { "2027-01-10|2027-01-24": 699, "2027-01-11|2027-01-23": 720 }, "outside the window left out");
  assert.ok(!JSON.stringify(d).includes("geheim"));
  assert.ok(aufrufe.some(a => a.includes("week-matrix") && new URL(a).searchParams.get("token") === "geheim"));
  assert.deepEqual(matrixAus({ success: false }), []);
});

test("status and unknown paths", async () => {
  const g = gateway(() => ({}));
  assert.deepEqual(await (await frage(g, "/", { TRAVELPAYOUTS_TOKEN: "x" })).json(), { ok: true, hotels: true, fluege: true });
  assert.equal((await frage(g, "/irgendwas")).status, 404);
  assert.equal((await g(new Request("https://x.example/", { method: "OPTIONS", headers: { Origin: ORIGIN } }), {})).status, 204);
});
