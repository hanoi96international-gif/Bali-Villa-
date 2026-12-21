// The rating of fairstay/modell.py in JavaScript, for prices the page fetches live for the visitor's own dates.
// It must give the same result as the Python model for the same prices: tests/test_seite.py checks that.
// Properties are the page's catalog entries: {id, seg, art, pool, sz, unbek, sterne, gegend, note, nb, strand,
// fr, pe, bl, lux, gepr}; `m` holds the model's constants, written into the page by seite.py.
const FairBewertung = (() => {
  const median = werte => {
    const s = werte.slice().sort((a, b) => a - b), n = s.length;
    return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2;
  };

  function erstellen(m) {
    const note = o => (o.note != null && o.nb >= m.MIN_BEWERTUNGEN ? o.note : null);

    // the rated price: the cheapest site, unless it stands far below all others (modell.Angebot.bester)
    function bester(raten) {
      const r = raten.slice().sort((a, b) => a[1] - b[1]);
      if (!r.length) return null;
      const aus = r.length >= 2 && r[0][1] < m.AUSREISSER * r[1][1];
      return { plattform: (aus ? r[1] : r[0])[0], preis: (aus ? r[1] : r[0])[1], ausreisser: aus ? r[0] : null };
    }

    const seitenBeimPreis = (raten, preis) => raten.filter(([, p]) => Math.abs(p - preis) <= m.BESTAETIGT_BAND * preis).length;

    // why a TripAdvisor price can neither be rated nor be a comparable (modell.ohne_vergleich)
    function ohneVergleich(o) {
      if (o.lux) return null;
      if (o.art === 'hotel' && o.sterne == null) return 'Hotelklasse noch unbekannt, ohne sie gibt es keinen fairen Vergleich';
      if (o.art === 'villa' && o.unbek && o.typ === 'Villenanlage') return 'Villenanlage: Tripadvisor nennt den Preis der günstigsten Villa oder des günstigsten Zimmers, ohne ihre Größe gibt es keinen fairen Vergleich';
      if (o.art === 'villa' && o.unbek) return 'Zahl der Schlafzimmer unbekannt: Tripadvisor nennt den günstigsten Preis, ohne die Größe gibt es keinen fairen Vergleich';
      return null;
    }

    function distanz(u, v) {
      if (u.id === v.id || u.seg !== v.seg || u.pool !== v.pool) return null;
      if (Math.abs(u.sz - v.sz) > 1) return null;
      const sterne = u.sterne != null && v.sterne != null ? Math.abs(u.sterne - v.sterne) : 0;
      if (sterne > 1) return null;
      if (u.gegend !== v.gegend && !(m.NACHBARN[u.gegend] || []).includes(v.gegend)) return null;
      let d = 2 * Math.abs(u.sz - v.sz) + 1.5 * sterne + (u.gegend === v.gegend ? 0 : 1);
      if (note(u) != null && note(v) != null) d += Math.abs(note(u) - note(v)) / 0.5;
      if (u.strand && v.strand) d += Math.abs(Math.log2(u.strand / v.strand));
      return d;
    }

    // kandidaten: [{o, preis}] with a price for the same nights, in a fixed order (ties keep it, as in Python)
    function vergleichsgruppe(u, kandidaten) {
      const treffer = [];
      for (const k of kandidaten) {
        if (ohneVergleich(k.o)) continue;
        const d = distanz(u, k.o);
        if (d != null) treffer.push({ d, o: k.o, preis: k.preis });
      }
      treffer.sort((a, b) => a.d - b.d);
      return treffer.slice(0, m.MAX_VERGLEICHE).map(t => ({ o: t.o, preis: t.preis }));
    }

    function fairerPreis(u, gruppe) {
      if (gruppe.length < m.MIN_VERGLEICHE) return null;
      const basis = median(gruppe.map(g => g.preis)), andere = gruppe.map(g => g.o), korrekturen = [];
      const sz = median(andere.map(v => v.sz));
      if (u.sz !== sz) {
        const diff = u.sz - sz;
        korrekturen.push([`${Math.abs(diff)} Schlafzimmer ${diff > 0 ? 'mehr' : 'weniger'} als die Vergleiche`, 1.25 ** diff - 1]);
      }
      const minuten = andere.map(v => v.strand).filter(Boolean);
      if (u.strand && minuten.length) {
        const a = Math.max(-0.10, Math.min(0.10, -0.05 * Math.log2(u.strand / median(minuten))));
        if (Math.abs(a) >= 0.005) korrekturen.push([`${a > 0 ? 'näher am Strand' : 'weiter vom Strand'} als die Vergleiche`, a]);
      }
      for (const [feld, gewicht, mit, ohne] of [['fr', 0.06, 'Frühstück inklusive', 'kein Frühstück'],
        ['pe', 0.10, 'mit Personal', 'kein Personal'], ['bl', 0.06, 'besonderer Blick', 'kein besonderer Blick']]) {
        const anteil = andere.filter(v => v[feld]).length / andere.length;
        const a = gewicht * ((u[feld] ? 1 : 0) - anteil);
        if (Math.abs(a) >= 0.01) korrekturen.push([u[feld] ? mit : ohne, a]);
      }
      const noten = andere.map(note).filter(n => n != null);
      if (note(u) != null && noten.length) {
        const a = Math.max(-0.06, Math.min(0.06, 0.03 * (note(u) - median(noten))));
        if (Math.abs(a) >= 0.005) korrekturen.push([`${a > 0 ? 'bessere' : 'schlechtere'} Bewertung als die Vergleiche`, a]);
      }
      let faktor = 1;
      for (const [, a] of korrekturen) faktor *= 1 + a;
      faktor = Math.max(1 - m.KORREKTUR_GRENZE, Math.min(1 + m.KORREKTUR_GRENZE, faktor));
      return { wert: basis * faktor, basis, vergleiche: andere.map(v => v.id), korrekturen, preise: gruppe.map(g => g.preis) };
    }

    const billiger = (fair, preis) => {
      const f = fair.basis ? fair.wert / fair.basis : 1;
      return fair.preise.filter(p => p * f < preis).length;
    };

    function qualitaetOk(u) {
      if (u.gepr) return true;
      return u.note != null && u.nb >= m.MIN_BEWERTUNGEN && u.note >= m.SCHWELLEN[u.seg].bewertung;
    }

    // raten: [[site, nightly rate], ...] of the property; normal: its usual price or null
    function bewerten(u, raten, fair, normal) {
      const b = bester(raten);
      const eigen = normal ? 1 - b.preis / normal : null;
      const r = { stufe: 'keine', plattform: b.plattform, preis: b.preis, fair, normal, markt: null, eigen, hinweis: '' };
      if (!fair) return { ...r, hinweis: 'zu wenige ähnliche Unterkünfte (gleiche Art und Größe, ähnliche Lage und Note) für einen fairen Preis' };
      const markt = 1 - b.preis / fair.wert;
      r.markt = markt;
      if (markt >= m.ZU_GUT && !u.gepr) {
        const seiten = seitenBeimPreis(raten, b.preis);
        if (seiten >= m.BESTAETIGT && qualitaetOk(u))
          return { ...r, stufe: 'gut', hinweis: `Ungewöhnlich günstig (${(markt * 100).toFixed(0)} % unter ähnlichen Unterkünften), aber ${seiten} Buchungsseiten nennen diesen Preis. Vor dem Buchen Zimmer und Größe ansehen: oft ist es das kleinste Zimmer.` };
        return { ...r, hinweis: `mehr als ${(m.ZU_GUT * 100).toFixed(0)} % unter ähnlichen Unterkünften, Angaben unsicher (oft ein Zimmer statt der ganzen Unterkunft)` };
      }
      const s = m.SCHWELLEN[u.seg];
      const stark = markt >= s.marktabschlag && fair.wert - b.preis >= s.euro_pro_nacht
        && billiger(fair, b.preis) <= m.MAX_BILLIGER * fair.preise.length;
      if (stark && qualitaetOk(u) && eigen != null && eigen >= m.EIGENABSCHLAG_TOP) r.stufe = 'top';
      else if (stark) r.stufe = 'sehr_gut';
      else if (markt >= m.FAIR_BAND) r.stufe = 'gut';
      else if (markt >= -m.FAIR_BAND) r.stufe = 'fair';
      else r.stufe = 'teuer';
      return r;
    }

    // Rate every property with live rates for the same search: preise maps id -> [[site, rate], ...]
    function alleBewerten(orte, preise, normal = () => null) {
      const kandidaten = [];
      for (const o of orte) {
        const raten = preise.get(o.id);
        if (raten && raten.length) kandidaten.push({ o, preis: bester(raten).preis });
      }
      const ergebnis = new Map();
      for (const { o } of kandidaten) {
        const raten = preise.get(o.id), grund = ohneVergleich(o);
        if (grund) { const b = bester(raten); ergebnis.set(o.id, { stufe: 'keine', plattform: b.plattform, preis: b.preis, fair: null, markt: null, eigen: null, hinweis: grund }); continue; }
        const fair = fairerPreis(o, vergleichsgruppe(o, kandidaten));
        ergebnis.set(o.id, bewerten(o, raten, fair, normal(o)));
      }
      return ergebnis;
    }

    return { bester, ohneVergleich, distanz, vergleichsgruppe, fairerPreis, bewerten, alleBewerten, billiger, median };
  }

  return { erstellen };
})();
if (typeof module !== 'undefined') module.exports = FairBewertung;
