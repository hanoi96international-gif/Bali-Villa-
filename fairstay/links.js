// Links to booking sites with the visitor's own dates and party, so the price there is the live one.
// reise = {an, ab: 'YYYY-MM-DD', erwachsene, kinder: [ages], zimmer}; flug = {von, nach, hin, zurueck ('' for one
// way), erwachsene, kinder: [ages 2-11], babys, klasse: 1 economy, 2 premium economy, 3 business, 4 first}.
// Formats as the sites document them or use them in their own addresses; tests/test_seite.py checks them, and
// the Google Flights address byte for byte against seite.google_flights (checked against SerpApi's real one).
const FairLinks = (() => {
  const haus = name => { const i = name.lastIndexOf(' - '); return i > 0 ? name.slice(0, i) : name; };
  const ddmm = tag => tag.slice(8, 10) + tag.slice(5, 7);
  const yymmdd = tag => tag.slice(2, 4) + tag.slice(5, 7) + tag.slice(8, 10);

  // Booking.com's search for the property with dates, guests, children's ages and rooms
  function booking(name, reise, aid) {
    const p = new URLSearchParams({ ss: `${haus(name)}, Bali`, checkin: reise.an, checkout: reise.ab,
      group_adults: String(reise.erwachsene), group_children: String(reise.kinder.length), no_rooms: String(reise.zimmer) });
    for (const alter of reise.kinder) p.append('age', String(alter));
    if (aid) p.set('aid', aid);
    return 'https://www.booking.com/searchresults.html?' + p;
  }

  // The searches of the sites that Tripadvisor's comparison names most, with the property's name, the dates, the
  // party and the rooms: the visitor sees the site's price for their own stay. Parameters as in the sites' own
  // search addresses (Agoda: textToSearch, checkIn, rooms, childAges; Expedia and Hotels.com, one platform:
  // startDate, adults per room "2,1", children "<room>_<age>"; Trip.com: keyword, checkin, adult, ages, crn).
  // Never read by program; only links, as for Booking.com.
  const ort = name => `${haus(name)}, Bali`;
  function proZimmer(reise) {
    const z = Math.max(1, reise.zimmer || 1), e = Math.max(z, reise.erwachsene || 1);
    return Array.from({ length: z }, (_, i) => Math.floor(e / z) + (i < e % z ? 1 : 0));
  }
  function agoda(name, reise) {
    const p = new URLSearchParams({ textToSearch: ort(name), checkIn: reise.an, checkOut: reise.ab,
      rooms: String(reise.zimmer), adults: String(reise.erwachsene), children: String(reise.kinder.length),
      locale: 'de-de', currencyCode: 'EUR' });
    if (reise.kinder.length) p.set('childAges', reise.kinder.join(','));
    return 'https://www.agoda.com/de-de/search?' + p;
  }
  function expediaArt(host) {
    return (name, reise) => {
      const p = new URLSearchParams({ destination: ort(name), startDate: reise.an, endDate: reise.ab,
        rooms: String(reise.zimmer), adults: proZimmer(reise).join(',') });
      if (reise.kinder.length) p.set('children', reise.kinder.map(a => `1_${a}`).join(','));
      return `https://${host}/Hotel-Search?` + p;
    };
  }
  const expedia = expediaArt('www.expedia.de');
  const hotelsCom = expediaArt('de.hotels.com');
  function tripCom(name, reise) {
    const p = new URLSearchParams({ keyword: ort(name), checkin: reise.an, checkout: reise.ab,
      adult: String(reise.erwachsene), children: String(reise.kinder.length), crn: String(reise.zimmer), curr: 'EUR' });
    if (reise.kinder.length) p.set('ages', reise.kinder.join(','));
    return 'https://de.trip.com/hotels/list?' + p;
  }
  // the search of a site as Tripadvisor and Google name it ("Agoda.com", "Expedia.co.uk"), or '' for others
  function seitenSuche(seite, name, reise, aid) {
    const s = String(seite || '').toLowerCase();
    if (s.startsWith('booking')) return booking(name, reise, aid);
    if (s.startsWith('agoda')) return agoda(name, reise);
    if (s.startsWith('expedia')) return expedia(name, reise);
    if (s.startsWith('hotels.com')) return hotelsCom(name, reise);
    if (s.startsWith('trip.com')) return tripCom(name, reise);
    return '';
  }

  // Airbnb's own search for whole homes around a villa, same nights and party, at least its bedrooms. Airbnb has
  // no open interface and forbids reading its pages by program: a link to its search is what is allowed.
  function airbnb(o, gegendName, reise) {
    const p = new URLSearchParams({ checkin: reise.an, checkout: reise.ab, adults: String(reise.erwachsene),
      children: String(reise.kinder.filter(a => a >= 2).length), infants: String(reise.kinder.filter(a => a < 2).length) });
    p.append('room_types[]', 'Entire home/apt');
    if (o.sz && !o.unbek) p.set('min_bedrooms', String(o.sz));
    if (o.lat != null && o.lon != null) {
      const d = 0.012; // about 1.3 km to each side
      const r = v => String(Math.round(v * 1e4) / 1e4);
      p.set('ne_lat', r(o.lat + d)); p.set('ne_lng', r(o.lon + d)); p.set('sw_lat', r(o.lat - d)); p.set('sw_lng', r(o.lon - d));
      p.set('search_by_map', 'true');
    }
    return `https://www.airbnb.de/s/${encodeURIComponent(gegendName.replace(/ /g, '-'))}--Bali--Indonesia/homes?` + p;
  }

  // Airbnb's own search for whole homes in an area, with the visitor's wishes: at least `schlafzimmer` bedrooms,
  // a pool (amenity 7), a budget per night. Parameters as in Airbnb's own search addresses.
  function airbnbSuche(ort, reise, wunsch = {}) {
    const p = new URLSearchParams({ checkin: reise.an, checkout: reise.ab, adults: String(reise.erwachsene),
      children: String(reise.kinder.filter(a => a >= 2).length), infants: String(reise.kinder.filter(a => a < 2).length) });
    p.append('room_types[]', 'Entire home/apt');
    if (wunsch.schlafzimmer) p.set('min_bedrooms', String(wunsch.schlafzimmer));
    if (wunsch.pool) p.append('amenities[]', '7');
    if (wunsch.budget) p.set('price_max', String(wunsch.budget));
    return `https://www.airbnb.de/s/${encodeURIComponent(ort.replace(/ /g, '-'))}--Bali--Indonesia/homes?` + p;
  }

  // the property's page at Google Hotels: its id in Google's address is the property_token (checked 20.12.2026)
  const googleHotels = token => `https://www.google.com/travel/hotels/entity/${encodeURIComponent(token)}?hl=de&gl=de`;
  const googleSuche = name => 'https://www.google.com/search?' + new URLSearchParams({ q: `${haus(name)} Bali` });
  const tripadvisor = key => `https://www.tripadvisor.de/Hotel_Review-${key}-Reviews.html`;

  // --- Google Flights: the parameter tfs is a protobuf (see seite.google_flights) ---
  function varint(n) {
    let x = BigInt(n);
    const aus = [];
    do { let teil = Number(x & 0x7Fn); x >>= 7n; aus.push(teil | (x ? 0x80 : 0)); } while (x);
    return aus;
  }
  function pb(feld, wert) {
    if (typeof wert === 'number' || typeof wert === 'bigint') return [...varint(feld << 3), ...varint(wert)];
    const roh = typeof wert === 'string' ? [...new TextEncoder().encode(wert)] : wert;
    return [...varint((feld << 3) | 2), ...varint(roh.length), ...roh];
  }
  function base64url(bytes) {
    let s = '';
    for (const b of bytes) s += String.fromCharCode(b);
    return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }
  // f.von: one airport or a list (a whole country): Google Flights takes several airports per leg
  const flughaefen = von => (Array.isArray(von) ? von : [von]);
  function googleFlights(f, mitDaten = true) {
    const ort = (feld, codes) => flughaefen(codes).flatMap(c => pb(feld, [...pb(1, 1), ...pb(2, c)]));
    const strecke = (tag, von, nach) => [...(mitDaten && tag ? pb(2, tag) : []), ...ort(13, von), ...ort(14, nach)];
    let tfs = [...pb(1, 28), ...pb(2, 1), ...pb(3, strecke(f.hin, f.von, f.nach))];
    if (f.zurueck) tfs.push(...pb(3, strecke(f.zurueck, f.nach, f.von)));
    // passengers: 1 adult, 2 child, 4 infant on lap; one field per person
    const reisende = [...Array(f.erwachsene ?? 1).fill(1), ...(f.kinder || []).map(() => 2), ...Array(f.babys || 0).fill(4)];
    for (const r of reisende) tfs.push(...pb(8, r));
    tfs.push(...pb(9, f.klasse || 1), ...pb(14, 1), ...pb(16, pb(1, 2n ** 64n - 1n)), ...pb(19, f.zurueck ? 1 : 2));
    return 'https://www.google.com/travel/flights?' + new URLSearchParams({ tfs: base64url(tfs), tfu: 'KgIIAw',
      hl: 'de', gl: 'de', curr: 'EUR' });
  }

  // Skyscanner: /transport/fluge/<from>/<to>/<yymmdd>/<yymmdd>/ with adults, children's ages and cabin
  const KABINE = { 1: 'economy', 2: 'premiumeconomy', 3: 'business', 4: 'first' };
  function skyscanner(f) {
    const p = new URLSearchParams({ adultsv2: String(f.erwachsene), cabinclass: KABINE[f.klasse || 1],
      rtn: f.zurueck ? '1' : '0', preferdirects: 'false' });
    const kinder = [...(f.kinder || []), ...Array(f.babys || 0).fill(1)];
    if (kinder.length) p.set('childrenv2', kinder.join('|'));
    // a country (f.land, e.g. "de") is a place of its own at Skyscanner: all its airports
    const pfad = [(f.land || flughaefen(f.von)[0]).toLowerCase(), f.nach.toLowerCase(), yymmdd(f.hin)].concat(f.zurueck ? [yymmdd(f.zurueck)] : []);
    return `https://www.skyscanner.de/transport/fluge/${pfad.join('/')}/?` + p;
  }

  // Aviasales: /search/<FROM><ddmm><TO>[<ddmm>]<adults>[<children><infants>], the format of its partner links
  function aviasales(f, marker) {
    const kinder = (f.kinder || []).length, babys = f.babys || 0;
    let pfad = `${flughaefen(f.von)[0]}${ddmm(f.hin)}${f.nach}${f.zurueck ? ddmm(f.zurueck) : ''}${f.erwachsene}`;
    if (kinder || babys) pfad += `${kinder}${babys}`;
    return `https://www.aviasales.com/search/${pfad}` + (marker ? '?' + new URLSearchParams({ marker }) : '');
  }

  // a link of a data source with the partner id, replacing one that may be there
  function mitMarker(link, marker) {
    if (!link) return '';
    const u = new URL(link.startsWith('/') ? 'https://www.aviasales.com' + link : link);
    if (u.protocol !== 'https:') return '';
    if (marker) u.searchParams.set('marker', marker);
    return u.toString();
  }

  // Google Maps URLs (documented, no key): a driving route between two points, and a search on the map
  const punkt = p => `${Number(p[0]).toFixed(4)},${Number(p[1]).toFixed(4)}`;
  function mapsRoute(von, nach) {
    return 'https://www.google.com/maps/dir/?' + new URLSearchParams({ api: '1', origin: punkt(von), destination: punkt(nach), travelmode: 'driving' });
  }
  function mapsSuche(text) {
    return 'https://www.google.com/maps/search/?' + new URLSearchParams({ api: '1', query: text });
  }
  // an article of Wikipedia from OpenStreetMap's tag "lang:Title"; empty for anything else
  function wikipedia(tag) {
    const m = /^([a-z]{2,3}):(.{1,150})$/.exec(String(tag || ''));
    return m ? `https://${m[1]}.wikipedia.org/wiki/${encodeURIComponent(m[2].trim().replace(/ /g, '_'))}` : '';
  }
  // tours and day trips: GetYourGuide's search
  function touren(text) {
    return 'https://www.getyourguide.de/s/?' + new URLSearchParams({ q: text });
  }

  return { booking, agoda, expedia, hotelsCom, tripCom, seitenSuche, airbnb, airbnbSuche, googleHotels, googleSuche, tripadvisor, googleFlights, skyscanner, aviasales, mitMarker, haus,
    mapsRoute, mapsSuche, touren, wikipedia };
})();
if (typeof module !== 'undefined') module.exports = FairLinks;
