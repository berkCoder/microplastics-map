{
'use strict';

const NOAA = 'https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/Hub_Microplastics_Replace/FeatureServer/0';
const NOAA_FIELDS = ['ObjectId', 'Latitude__degree_', 'Longitude_degree_', 'Medium', 'Microplastics_measurement', 'Unit',
  'Date__MM_DD_YYYY_', 'Study_Type', 'Short_Reference', 'DOI', 'Location_Oceans', 'Location_Regions',
  'Location_SubRegions', 'Country', 'State', 'Beach_Location', 'Sampling_Method', 'Mesh_size__mm_',
  'Water_Sample_Depth__m_', 'Sediment_Sample_Depth__m_', 'Ocean_Bottom_Depth__m_', 'Volunteers_Number',
  'Collecting_Time__min_', 'Standardized_Nurdle__Amount', 'Concentration_class_text', 'Concentration_class_range', 'ORGANIZATION', 'NCEI_Accession_No'];
const NOAA_ENV = { 'Ocean water': 'ocean', 'Ocean sediment': 'oceansed', 'Beach': 'beach', 'Nurdle Patrol': 'nurdle' };
const NOAA_COMMON = {
  org: 'NOAA National Centers for Environmental Information (NCEI)', url: 'https://www.ncei.noaa.gov/products/microplastics',
  license: 'CC0 1.0 (public domain)', doi: 'https://doi.org/10.1038/s41597-023-02632-y', region: 'Global oceans and coasts', noaa: true,
};
const NOAA_DATASETS = {
  sci: { ...NOAA_COMMON, id: 'noaa', kind: 'sci', name: 'NOAA NCEI Global Marine Microplastics Database', short: 'NOAA NCEI marine database' },
  cit: { ...NOAA_COMMON, id: 'noaa-cs', kind: 'cit', name: 'NOAA NCEI Global Marine Microplastics Database, citizen science records (incl. Nurdle Patrol)', short: 'NOAA NCEI · citizen science' },
};

const ENVS = [
  { key: 'ocean', label: 'Ocean surface water', icon: 'M3 9c3-3 6 3 9 0s6 3 9 0M3 15c3-3 6 3 9 0s6 3 9 0' },
  { key: 'oceansed', label: 'Ocean sediment', icon: 'M3 8c3-2 6 2 9 0s6 2 9 0M3 14h18M3 19h18' },
  { key: 'beach', label: 'Beach sand', icon: 'M3 18c4-3 14-3 18 0M15 4a3 3 0 1 0 0 .1M6 13l4-6' },
  { key: 'nurdle', label: 'Beach nurdles (pellets)', icon: 'M7 9a2 2 0 1 0 0 .1M15 7a2 2 0 1 0 0 .1M11 15a2 2 0 1 0 0 .1M17 15a2 2 0 1 0 0 .1M3 20h18' },
  { key: 'lake', label: 'Lake water', icon: 'M12 3c3 4 6 7 6 11a6 6 0 0 1-12 0c0-4 3-7 6-11z' },
  { key: 'lakesed', label: 'Lake sediment', icon: 'M12 3c2 3 4 5 4 7a4 4 0 0 1-8 0c0-2 2-4 4-7zM3 17h18M3 21h18' },
  { key: 'river', label: 'River & stream water', icon: 'M5 3c6 4-4 9 2 13s4 5 4 5M13 3c6 4-4 9 2 13s4 5 4 5' },
  { key: 'riversed', label: 'River sediment', icon: 'M6 3c5 3-3 6 2 9M3 16h18M3 20h18' },
  { key: 'soil', label: 'Soil', icon: 'M3 13h18M5 17h2M10 19h2M16 17h2M12 13V7M12 9c-2 0-4-1-4-4 2 0 4 1 4 4zM12 9c2 0 4-1 4-4-2 0-4 1-4 4z' },
  { key: 'ground', label: 'Groundwater', icon: 'M3 8h18M9 8v13M15 8v13M9 14h6M12 3v5' },
];
const ENV = Object.fromEntries(ENVS.map(e => [e.key, e]));

const LEVELS = [
  { c: 4, label: 'Very high', color: '#ff4a5a', text: '#fff' },
  { c: 3, label: 'High', color: '#ff9a3c', text: '#1a1206' },
  { c: 2, label: 'Moderate', color: '#ffe14d', text: '#1a1706' },
  { c: 1, label: 'Low', color: '#2f9be0', text: '#fff' },
  { c: 0, label: 'Very low', color: '#5fd7ff', text: '#07202b' },
  { c: -1, label: 'Not detected', color: '#a3acb3', text: '#15191c' },
  { c: -2, label: 'Size range unknown', color: '#262d32', ring: '#b4bec6', text: '#e9eef2', aligned: true },
];
const LEVEL = Object.fromEntries(LEVELS.map(l => [l.c, l]));

const ALIGN = { lo: 20, hi: 5000 };
const SLOPE = {
  ocean: [2.07, 'marine surface water'], lake: [2.64, 'freshwater surface water'], river: [2.64, 'freshwater surface water'],
  oceansed: [2.57, 'marine sediment'], beach: [2.57, 'marine sediment'],
  lakesed: [3.25, 'freshwater sediment'], riversed: [3.25, 'freshwater sediment'],
  ground: [2.68, 'average for all water and sediment'], soil: [1.44, 'slope used by the soil dataset’s authors'],
};
const KOELMANS = 'https://doi.org/10.1021/acs.est.0c02982';
const KOOI = 'https://doi.org/10.1016/j.watres.2021.117429';

function align(r) {
  r.a = r.cf = null;
  const s = SLOPE[r.e];
  if (!s || r.ds?.one) { r.a = r.v; return; }
  if (!(r.lo > 0)) return;
  const lo = Math.max(r.lo, ALIGN.lo), hi = r.hi || ALIGN.hi;
  if (hi <= lo) return;
  const b = 1 - s[0], part = (x1, x2) => x2 ** b - x1 ** b;
  r.cf = part(ALIGN.lo, ALIGN.hi) / part(lo, hi);
  r.a = r.v * r.cf;
}
const shown = r => (state.aligned && r.a != null ? r.a : r.v);
const KINDS = [
  { key: 'gov', label: 'Government agency', long: 'Government monitoring' },
  { key: 'sci', label: 'Peer-reviewed study', long: 'Peer-reviewed research' },
  { key: 'cit', label: 'Citizen science', long: 'Citizen science' },
];
const KIND = Object.fromEntries(KINDS.map(k => [k.key, k]));

const POLYMERS = {
  PE: 'polyethylene', PP: 'polypropylene', PS: 'polystyrene', PET: 'polyester (PET)', PVC: 'polyvinyl chloride',
  PA: 'nylon (polyamide)', PAN: 'acrylic (PAN)', PU: 'polyurethane', PUR: 'polyurethane', PMMA: 'acrylic glass (PMMA)',
  PC: 'polycarbonate', ABS: 'ABS', POM: 'acetal (POM)', PTFE: 'Teflon (PTFE)', PLA: 'polylactic acid', PO: 'polyolefin',
  EVAc: 'ethylene vinyl acetate', Rubber: 'rubber',
};
const SWATCH = {
  black: '#202326', blue: '#3b82f6', red: '#ef4444', green: '#22c55e', white: '#f1f4f5', clear: '#cfe8f3', transparent: '#cfe8f3',
  'white/translucent': '#e6eef1', 'white/clear': '#e6eef1', gray: '#9ca3af', grey: '#9ca3af', yellow: '#facc15', pink: '#f472b6',
  brown: '#a16207', orange: '#fb923c', purple: '#a855f7', tan: '#d6b98c',
};

const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = new Intl.NumberFormat('en-US');
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

const state = {
  all: [], visible: [], datasets: [], refs: [], cities: [],
  noaa: { mode: 'live', lastEdit: null, taken: null, count: 0 },
  f: { env: new Set(ENVS.map(e => e.key)), kind: new Set(KINDS.map(k => k.key)), level: new Set(LEVELS.map(l => l.c)), from: null, to: null, noYear: true },
  aligned: true, hiddenRegions: new Set(), basemap: 'vector', yearMin: 1970, yearMax: new Date().getFullYear(),
};

function fmtVal(v) {
  if (v === 0) return '0';
  const a = Math.abs(v);
  if (a >= 100) return nf.format(Math.round(v));
  if (a >= 1) return String(+v.toFixed(2));
  return String(+v.toPrecision(2));
}
function shortVal(v) {
  if (v === 0) return '0';
  if (v >= 1e6) return Math.round(v / 1e6) + 'M';
  if (v >= 1e4) return Math.round(v / 1e3) + 'k';
  if (v >= 1e3) return (v / 1e3).toFixed(1).replace(/\.0$/, '') + 'k';
  if (v >= 10) return String(Math.round(v));
  if (v >= 1) return v.toFixed(1).replace(/\.0$/, '');
  if (v >= 0.095) return v.toFixed(1).replace(/^0/, '');
  if (v >= 0.0095) return v.toFixed(2).replace(/^0/, '');
  return '<.01';
}
function fmtDate(t) {
  if (!t) return 'Date not reported';
  let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(t);
  if (m) return `${months[+m[2] - 1]} ${+m[3]}, ${m[1]}`;
  m = /^(\d{4})-(\d{2})$/.exec(t);
  if (m) return `${months[+m[2] - 1]} ${m[1]}`;
  return t;
}
function dayOf(ms) {
  const d = new Date(ms);
  return `${months[d.getMonth()]} ${d.getDate()}, ${d.getFullYear()}`;
}

const steps = {};
function step(key, text, cls) {
  let li = steps[key];
  if (!li) { li = steps[key] = document.createElement('li'); $('loadSteps').append(li); }
  li.textContent = text;
  li.className = cls || '';
}
const progress = { parts: { noaa: 0, samples: 0, meta: 0, base: 0 } };
function setProgress(part, frac) {
  progress.parts[part] = Math.min(1, frac);
  const w = { noaa: .45, samples: .3, meta: .05, base: .2 };
  const total = Object.entries(progress.parts).reduce((s, [k, v]) => s + v * w[k], 0);
  $('loadBar').style.width = (total * 100).toFixed(1) + '%';
}

async function getJSON(url, onBytes, signal) {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  if (!res.body || !onBytes) return res.json();
  const reader = res.body.getReader();
  const chunks = [];
  let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    chunks.push(value);
    got += value.length;
    onBytes(got);
  }
  const all = new Uint8Array(got);
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  return JSON.parse(new TextDecoder().decode(all));
}

async function noaaQuery(params, signal) {
  const q = new URLSearchParams({ where: '1=1', returnGeometry: 'false', f: 'json', ...params });
  const res = await fetch(`${NOAA}/query?${q}`, { signal });
  const d = await res.json();
  if (d.error) throw new Error(d.error.message || 'NOAA query failed');
  return d;
}

async function loadNoaaLive() {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 15000);
  try {
    const [info, cnt] = await Promise.all([
      fetch(`${NOAA}?f=json`, { signal: ctl.signal }).then(r => r.json()),
      noaaQuery({ returnCountOnly: 'true' }, ctl.signal),
    ]);
    clearTimeout(timer);
    const page = info.maxRecordCount || 1000;
    const offsets = [];
    for (let o = 0; o < cnt.count; o += page) offsets.push(o);
    const rows = [];
    let done = 0;
    const worker = async () => {
      while (offsets.length) {
        const off = offsets.shift();
        const d = await noaaQuery({ outFields: NOAA_FIELDS.join(','), orderByFields: 'ObjectId', resultOffset: off, resultRecordCount: page });
        for (const f of d.features) rows.push(f.attributes);
        done += d.features.length;
        step('noaa', `NOAA marine records, live from NCEI: ${nf.format(done)} of ${nf.format(cnt.count)}`);
        setProgress('noaa', done / cnt.count);
      }
    };
    const refsP = noaaQuery({ outFields: 'Short_Reference,DOI,Long_Reference', returnDistinctValues: 'true' });
    await Promise.all(Array.from({ length: 6 }, worker));
    const refs = (await refsP).features.map(f => f.attributes);
    return { rows, refs, lastEdit: info.editingInfo?.dataLastEditDate, live: true };
  } finally {
    clearTimeout(timer);
  }
}

async function loadNoaaSnapshot() {
  const snap = await getJSON('data/noaa_snapshot.json', n => {
    step('noaa', `NOAA marine records, saved copy: ${(n / 1e6).toFixed(1)} MB`, 'warn');
    setProgress('noaa', n / 3.8e6);
  });
  const rows = snap.rows.map(r => {
    const o = {};
    snap.fields.forEach((f, i) => { o[f] = snap.dicts[f] && r[i] != null ? snap.dicts[f][r[i]] : r[i]; });
    return o;
  });
  return { rows, refs: snap.refs, lastEdit: snap.lastEdit, taken: snap.taken, live: false };
}

function normalizeNoaa(a, refMap) {
  const env = NOAA_ENV[a.Medium];
  const raw = a.Microplastics_measurement ?? (env === 'nurdle' ? a.Standardized_Nurdle__Amount : null);
  const v = raw == null || raw === '' ? NaN : Number(raw);
  if (!env || !Number.isFinite(v) || a.Latitude__degree_ == null) return null;
  const kind = a.Study_Type === 'Citizen Science' ? 'cit' : 'sci';
  const date = a.Date__MM_DD_YYYY_ != null ? new Date(a.Date__MM_DD_YYYY_).toISOString().slice(0, 10) : null;
  const place = [...new Set([a.Beach_Location, a.State, a.Location_SubRegions, a.Location_Regions, a.Location_Oceans].filter(Boolean))];
  const long = refMap.get(`${a.Short_Reference}|${a.DOI}`) || a.Short_Reference;
  let doi = (a.DOI || '').trim();
  if (doi && !/^https?:/.test(doi)) doi = /^10\./.test(doi) ? 'https://doi.org/' + doi : '';
  const unit = { 'pieces/m3': 'pieces/m³', 'pieces kg-1 d.w.': 'pieces/kg (dry)', 'pieces/10 mins': 'pellets per 10-min search' }[a.Unit] || a.Unit;
  const m = (x, u) => (x == null ? null : `${x} ${u}`);
  return {
    id: 'noaa-' + a.ObjectId, e: env, k: kind, lat: a.Latitude__degree_, lon: a.Longitude_degree_, v, u: unit,
    t: date, y: date ? +date.slice(0, 4) : null, n: place.slice(0, 2).join(', ') || a.Country || 'Open ocean',
    lo: a.Mesh_size__mm_ > 0 ? a.Mesh_size__mm_ * 1000 : null,
    ds: NOAA_DATASETS[kind], ref: long ? { t: long, doi } : null, by: a.ORGANIZATION,
    acc: a.NCEI_Accession_No,
    f: {
      Ocean: a.Location_Oceans, Region: a.Location_Regions, Country: a.Country,
      'Sampling method': a.Sampling_Method, 'Mesh size': m(a.Mesh_size__mm_, 'mm'),
      'Water sample depth': m(a.Water_Sample_Depth__m_, 'm'), 'Sediment sample depth': m(a.Sediment_Sample_Depth__m_, 'm'),
      'Ocean bottom depth': m(a.Ocean_Bottom_Depth__m_, 'm'), Volunteers: a.Volunteers_Number,
      'Collecting time': a.Collecting_Time__min_ ? `${a.Collecting_Time__min_} min` : null,
      'NOAA class': a.Concentration_class_text ? `${a.Concentration_class_text} (${a.Concentration_class_range} ${unit})` : null,
      'NCEI accession': a.NCEI_Accession_No,
    },
  };
}

async function load() {
  step('noaa', 'NOAA marine records: connecting to the NCEI live API…');
  step('samples', 'Lake, river, sediment, soil and groundwater samples…');
  step('base', 'Base map…');

  const samplesP = getJSON('data/samples.json', n => { step('samples', `Lake, river, sediment, soil and groundwater samples: ${(n / 1e6).toFixed(1)} MB`); setProgress('samples', n / 5.1e6); });
  const metaP = getJSON('data/meta.json').then(m => { setProgress('meta', 1); return m; });
  const baseP = getJSON('data/basemap.json', n => setProgress('base', n / 2.4e6));

  baseP.then(b => { drawBasemap(b); step('base', 'Base map', 'ok'); }).catch(e => step('base', 'Base map failed to load: ' + e.message, 'warn'));

  let noaa;
  try {
    noaa = await loadNoaaLive();
    step('noaa', `NOAA marine records, live from NCEI: ${nf.format(noaa.rows.length)}`, 'ok');
  } catch (e) {
    console.warn('NOAA live API unavailable, using saved copy:', e);
    step('noaa', 'NOAA live API is not reachable from this page; loading the saved copy…', 'warn');
    try {
      noaa = await loadNoaaSnapshot();
      step('noaa', `NOAA marine records, saved copy: ${nf.format(noaa.rows.length)}`, 'warn');
    } catch (e2) {
      step('noaa', 'NOAA marine records could not be loaded', 'warn');
      noaa = { rows: [], refs: [], live: false };
    }
  }
  setProgress('noaa', 1);
  state.noaa = { mode: noaa.live ? 'live' : 'saved', lastEdit: noaa.lastEdit, taken: noaa.taken, count: 0 };

  const refMap = new Map(noaa.refs.map(r => [`${r.Short_Reference}|${r.DOI}`, r.Long_Reference]));
  const recs = [];
  for (const a of noaa.rows) {
    const r = normalizeNoaa(a, refMap);
    if (r) recs.push(r);
  }
  state.noaa.count = recs.length;

  try {
    const [samples, meta] = await Promise.all([samplesP, metaP]);
    state.datasets = meta.datasets;
    state.built = meta.built;
    for (const r of samples) {
      r.ds = meta.datasets[r.s];
      r.ref = r.r != null ? meta.refs[r.r] : null;
      recs.push(r);
    }
    step('samples', `Lake, river, sediment, soil and groundwater samples: ${nf.format(samples.length)}`, 'ok');
  } catch (e) {
    step('samples', 'Lake, river, soil and groundwater samples failed to load: ' + e.message, 'warn');
  }
  setProgress('samples', 1);

  for (const r of recs) {
    align(r);
    const p = map.options.crs.latLngToPoint(L.latLng(r.lat, r.lon), 0);
    r.px = p.x; r.py = p.y;
  }
  state.all = recs;
  rank(recs);
  const years = recs.map(r => r.y).filter(Boolean);
  state.yearMin = Math.min(...years);
  state.yearMax = Math.max(...years);

  buildFilters();
  buildLegend();
  buildSources();
  buildLayerMenu();
  applyFilters();
  $('loading').classList.add('done');
  setTimeout(() => $('loading').remove(), 600);
}

function rank(recs) {
  const groups = new Map();
  for (const r of recs) {
    r.top = false;
    if (r.v > 0 && state.aligned && r.a == null) { r.c = -2; r.gn = r.pc = 0; continue; }
    const k = r.e + '|' + r.u;
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(r);
  }
  for (const list of groups.values()) {
    const vals = list.filter(r => r.v > 0).map(shown).sort((a, b) => a - b);
    const n = vals.length;
    const bound = (x, strict) => {
      let lo = 0, hi = n;
      while (lo < hi) { const m = (lo + hi) >> 1; if (vals[m] < x || (!strict && vals[m] === x)) lo = m + 1; else hi = m; }
      return lo;
    };
    for (const r of list) {
      r.gn = n;
      if (!(r.v > 0)) { r.c = -1; r.pc = 0; continue; }
      const below = bound(shown(r), true), upTo = bound(shown(r), false);
      const p = (below + upTo) / 2 / n;
      r.top = upTo === n && n > 1;
      r.pc = Math.min(99, Math.floor((below / n) * 100));
      r.c = Math.min(4, Math.floor(p * 5));
    }
  }
  recs.sort((a, b) => (a.c - b.c) || (shown(a) - shown(b)));
}

const map = L.map('map', {
  zoomControl: false, minZoom: 2, maxZoom: 16, worldCopyJump: false, zoomSnap: 1,
  maxBounds: [[-85, -230], [85, 230]], maxBoundsViscosity: 0.8, attributionControl: true,
}).setView([28, -40], window.innerWidth < 700 ? 2 : 3);
map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
map.attributionControl.addAttribution('<a href="https://www.naturalearthdata.com">Natural Earth</a> | Data: <a href="https://www.ncei.noaa.gov/products/microplastics">NOAA NCEI</a>, <a href="https://www.usgs.gov">USGS</a>, Zenodo datasets');
L.control.scale({ position: 'topright', maxWidth: 110 }).addTo(map);

map.createPane('base').style.zIndex = 200;
map.createPane('samples').style.zIndex = 450;
const baseRenderer = L.canvas({ pane: 'base', padding: 0.5 });
const vectorBase = L.layerGroup();

function drawBasemap(b) {
  const style = (o) => ({ renderer: baseRenderer, pane: 'base', interactive: false, ...o });
  L.geoJSON(b.land, style({ style: { stroke: false, fillColor: '#1d2124', fillOpacity: 1 } })).addTo(vectorBase);
  L.geoJSON(b.lakes, style({ style: { color: '#1f5068', weight: 0.7, fillColor: '#10293a', fillOpacity: 1 } })).addTo(vectorBase);
  L.geoJSON(b.rivers, style({ style: f => ({ color: '#1c4b61', weight: f.properties.scalerank <= 3 ? 1.4 : 0.8, opacity: 0.9 }) })).addTo(vectorBase);
  L.geoJSON(b.states, style({ style: { color: '#353e45', weight: 0.6, dashArray: '3 3' } })).addTo(vectorBase);
  L.geoJSON(b.borders, style({ style: { color: '#5d6a74', weight: 0.9 } })).addTo(vectorBase);
  state.cities = b.cities;
  if (state.basemap === 'vector') vectorBase.addTo(map);
  points.redraw();
}

const TILES = {
  dark: { label: 'Dark streets', sw: '#262626', url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', attr: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>' },
  satellite: { label: 'Satellite', sw: '#2f4a2a', url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', attr: 'Imagery &copy; Esri, Maxar, Earthstar Geographics' },
};
let tileLayer = null;
let tilesOk = null;

function probeTiles() {
  return new Promise(res => {
    const img = new Image();
    const t = setTimeout(() => res(false), 6000);
    img.onload = () => { clearTimeout(t); res(true); };
    img.onerror = () => { clearTimeout(t); res(false); };
    img.src = 'https://a.basemaps.cartocdn.com/dark_all/2/1/1.png';
  });
}

function setBasemap(key) {
  state.basemap = key;
  if (tileLayer) { map.removeLayer(tileLayer); tileLayer = null; }
  if (key === 'vector') {
    vectorBase.addTo(map);
  } else {
    map.removeLayer(vectorBase);
    const t = TILES[key];
    tileLayer = L.tileLayer(t.url, { attribution: t.attr, subdomains: 'abcd', maxZoom: 19, detectRetina: true }).addTo(map);
  }
  points.redraw();
  buildLayerMenu();
}

function buildLayerMenu() {
  const opts = [{ key: 'vector', label: 'Built-in (rivers & lakes)', sw: '#1d2124' }];
  if (tilesOk) for (const [k, t] of Object.entries(TILES)) opts.push({ key: k, label: t.label, sw: t.sw });
  $('layerMenu').innerHTML = opts.map(o => `<button role="menuitemradio" aria-checked="${o.key === state.basemap}" data-key="${o.key}"><span class="sw" style="background:${o.sw}"></span>${esc(o.label)}</button>`).join('')
    + (tilesOk === false ? '<p>Street and satellite maps can’t load on this page. Open the map from its own folder or website to use them.</p>' : '')
    + regionMenu();
}

function regionMenu() {
  const regions = state.datasets.filter(d => d.rid);
  if (!regions.length) return '';
  return '<h4>Regional studies</h4>' + regions.map(d => {
    const n = state.all.filter(r => r.ds === d).length;
    return `<label class="check"><input type="checkbox" data-region="${esc(d.rid)}" ${state.hiddenRegions.has(d.rid) ? '' : 'checked'}><span>${esc(d.rlabel)}</span><small>${nf.format(n)}</small></label>
      <button data-fly="${esc(d.rid)}">Zoom to ${esc(d.rlabel)}</button>
      <p>${esc(d.org)}, ${esc(d.updated ? 'published ' + d.updated.slice(0, 4) : '')}. ${d.menuNote ? esc(d.menuNote) + ' See Data sources.' : ''}</p>`;
  }).join('');
}

function startAnalytics() {
  const code = document.querySelector('meta[name="goatcounter"]')?.content.trim();
  if (code && /^[a-z0-9-]+$/.test(code)) {
    const s = document.createElement('script');
    s.async = true;
    s.src = 'https://gc.zgo.at/count.js';
    s.dataset.goatcounter = `https://${code}.goatcounter.com/count`;
    document.head.append(s);
  }
  fetch('data/visitors.json', { cache: 'no-cache' })
    .then(r => (r.ok ? r.json() : null))
    .then(v => {
      if (!(v?.visitors > 0)) return;
      const plural = (n, w) => `${nf.format(n)} ${w}${n === 1 ? '' : 's'}`;
      $('visitors').innerHTML = `Used by <b>${plural(v.visitors, 'visitor')}</b>${v.countries > 0 ? ` in <b>${v.countries === 1 ? '1 country' : nf.format(v.countries) + ' countries'}</b>` : ''}`;
      $('visitors').title = v.updated ? `Counted with GoatCounter, updated ${fmtDate(v.updated)}` : 'Counted with GoatCounter';
      $('visitors').hidden = false;
    })
    .catch(() => {});
}

const LABEL_ZOOM = 5;
function radiusFor(z) { return z >= LABEL_ZOOM ? (z >= 7 ? 12.5 : 11.5) : z >= 4 ? 4.6 : z >= 3 ? 3.7 : 3; }

function pathShape(ctx, kind, x, y, r) {
  ctx.beginPath();
  if (kind === 'gov') {
    const d = r * 1.3;
    ctx.moveTo(x, y - d); ctx.lineTo(x + d, y); ctx.lineTo(x, y + d); ctx.lineTo(x - d, y); ctx.closePath();
  } else if (kind === 'cit') {
    const s = r * 0.92, q = r * 0.28;
    ctx.moveTo(x - s + q, y - s); ctx.arcTo(x + s, y - s, x + s, y + s, q); ctx.arcTo(x + s, y + s, x - s, y + s, q);
    ctx.arcTo(x - s, y + s, x - s, y - s, q); ctx.arcTo(x - s, y - s, x + s, y - s, q); ctx.closePath();
  } else {
    ctx.arc(x, y, r, 0, Math.PI * 2);
  }
}

const PointsLayer = L.Layer.extend({
  options: { padding: 0.35 },
  onAdd(m) {
    this._canvas = L.DomUtil.create('canvas', 'leaflet-zoom-animated');
    this._canvas.style.pointerEvents = 'none';
    m.getPane('samples').appendChild(this._canvas);
    this._ctx = this._canvas.getContext('2d');
    this._drawn = [];
    m.on({ viewreset: this._reset, moveend: this._reset, zoomend: this._reset, resize: this._reset, zoomanim: this._anim, zoom: this._onZoom }, this);
    this._reset();
  },
  onRemove(m) {
    L.DomUtil.remove(this._canvas);
    m.off({ viewreset: this._reset, moveend: this._reset, zoomend: this._reset, resize: this._reset, zoomanim: this._anim, zoom: this._onZoom }, this);
  },
  redraw() { if (this._map) this._reset(); },
  _anim(e) { this._transform(e.center, e.zoom); },
  _onZoom() { this._transform(this._map.getCenter(), this._map.getZoom()); },
  _transform(center, zoom) {
    const m = this._map;
    const scale = m.getZoomScale(zoom, this._zoom);
    const viewHalf = m.getSize().multiplyBy(0.5 + this.options.padding);
    const cur = m.project(this._center, zoom);
    const off = viewHalf.multiplyBy(-scale).add(cur).subtract(m._getNewPixelOrigin(center, zoom));
    L.DomUtil.setTransform(this._canvas, off, scale);
  },
  _reset() {
    const m = this._map, p = this.options.padding, size = m.getSize();
    this._min = m.containerPointToLayerPoint(size.multiplyBy(-p)).round();
    this._size = size.multiplyBy(1 + 2 * p).round();
    this._center = m.getCenter();
    this._zoom = m.getZoom();
    L.DomUtil.setPosition(this._canvas, this._min);
    const dpr = window.devicePixelRatio || 1;
    this._canvas.width = this._size.x * dpr;
    this._canvas.height = this._size.y * dpr;
    this._canvas.style.width = this._size.x + 'px';
    this._canvas.style.height = this._size.y + 'px';
    this._ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this._draw();
  },
  _draw() {
    const ctx = this._ctx, m = this._map, W = this._size.x, H = this._size.y, z = this._zoom;
    ctx.clearRect(0, 0, W, H);
    const k = 2 ** z, o = m.getPixelOrigin();
    const ox = o.x + this._min.x, oy = o.y + this._min.y;
    if (state.basemap === 'vector') this._cities(ctx, k, ox, oy, W, H, z);

    const r = radiusFor(z);
    const big = z >= LABEL_ZOOM;
    const onScreen = [];
    for (const rec of state.visible) {
      const x = rec.px * k - ox, y = rec.py * k - oy;
      if (x > -r * 2 && x < W + r * 2 && y > -r * 2 && y < H + r * 2) onScreen.push([rec, x, y]);
    }
    const drawn = [];
    ctx.lineWidth = big ? 1.4 : 0.8;
    ctx.strokeStyle = '#08141b';
    if (!big) {
      for (const [rec, x, y] of onScreen) {
        pathShape(ctx, rec.k, x, y, r);
        paint(ctx, LEVEL[rec.c]);
        drawn.push([rec, x, y, r]);
      }
    } else {
      const cell = r * 2, grid = new Map(), keep = [], dots = [];
      const min = r * 1.75;
      for (let i = onScreen.length - 1; i >= 0; i--) {
        const [rec, x, y] = onScreen[i];
        const gx = Math.floor(x / cell), gy = Math.floor(y / cell);
        let clash = false;
        for (let a = gx - 1; a <= gx + 1 && !clash; a++) {
          for (let b = gy - 1; b <= gy + 1 && !clash; b++) {
            const list = grid.get(a + ',' + b);
            if (list) for (const [px, py] of list) if ((px - x) ** 2 + (py - y) ** 2 < min * min) { clash = true; break; }
          }
        }
        if (clash) { dots.push(onScreen[i]); continue; }
        const key = gx + ',' + gy;
        if (!grid.has(key)) grid.set(key, []);
        grid.get(key).push([x, y]);
        keep.push(onScreen[i]);
      }
      ctx.lineWidth = 0.8;
      for (let i = dots.length - 1; i >= 0; i--) {
        const [rec, x, y] = dots[i];
        pathShape(ctx, rec.k, x, y, 3.4);
        paint(ctx, LEVEL[rec.c]);
        drawn.push([rec, x, y, 3.4]);
      }
      ctx.lineWidth = 1.4;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      for (let i = keep.length - 1; i >= 0; i--) {
        const [rec, x, y] = keep[i];
        const lv = LEVEL[rec.c];
        pathShape(ctx, rec.k, x, y, r);
        paint(ctx, lv);
        const txt = shortVal(shown(rec));
        ctx.font = `700 ${txt.length > 3 ? r * 0.78 : r * 0.95}px Barlow, system-ui, sans-serif`;
        ctx.fillStyle = lv.text;
        ctx.fillText(txt, x, y + 0.5);
        drawn.push([rec, x, y, r]);
      }
    }
    this._drawn = drawn;
  },
  _cities(ctx, k, ox, oy, W, H, z) {
    if (z < 3 || !state.cities.length) return;
    const maxRank = z <= 3 ? 1 : z === 4 ? 3 : z === 5 ? 5 : z === 6 ? 7 : 10;
    ctx.font = `500 ${z >= 6 ? 13 : 12}px Barlow, system-ui, sans-serif`;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.lineWidth = 3;
    ctx.strokeStyle = 'rgba(12,18,22,.9)';
    ctx.fillStyle = '#8f9aa2';
    const boxes = [];
    for (const [name, lat, lon, sr] of state.cities) {
      if (sr > maxRank) break;
      const p = map.options.crs.latLngToPoint(L.latLng(lat, lon), 0);
      const x = p.x * k - ox, y = p.y * k - oy;
      if (x < 0 || x > W || y < 0 || y > H) continue;
      const w = ctx.measureText(name).width + 8;
      const box = [x - 3, y - 8, x + w, y + 8];
      if (boxes.some(b => b[0] < box[2] && box[0] < b[2] && b[1] < box[3] && box[1] < b[3])) continue;
      boxes.push(box);
      ctx.beginPath(); ctx.arc(x, y, 1.8, 0, Math.PI * 2); ctx.fill();
      ctx.strokeText(name, x + 5, y); ctx.fillText(name, x + 5, y);
    }
  },
  hit(lp, touch) {
    if (!this._drawn.length) return null;
    const x = lp.x - this._min.x, y = lp.y - this._min.y, extra = touch ? 7 : 2;
    let top = null;
    for (let i = this._drawn.length - 1; i >= 0; i--) {
      const d = this._drawn[i];
      if ((d[1] - x) ** 2 + (d[2] - y) ** 2 <= (d[3] * 1.3 + extra) ** 2) { top = d; break; }
    }
    if (!top) return null;
    const near = [top[0]];
    const rr = Math.max(top[3], 5);
    for (const d of this._drawn) {
      if (d !== top && (d[1] - top[1]) ** 2 + (d[2] - top[2]) ** 2 <= rr * rr) near.push(d[0]);
    }
    near.sort((a, b) => (a === top[0] ? -1 : b === top[0] ? 1 : (b.c - a.c) || (shown(b) - shown(a))));
    return near.slice(0, 60);
  },
});
const points = new PointsLayer().addTo(map);

function paint(ctx, lv) {
  ctx.fillStyle = lv.color;
  ctx.fill();
  if (!lv.ring) return ctx.stroke();
  const s = ctx.strokeStyle;
  ctx.strokeStyle = lv.ring;
  ctx.stroke();
  ctx.strokeStyle = s;
}

function bars(title, obj, colorFn, nameFn) {
  if (!obj) return '';
  const rows = Object.entries(obj).filter(([, v]) => v != null && v > 0).sort((a, b) => b[1] - a[1]).slice(0, 8);
  if (!rows.length) return '';
  const max = Math.max(...rows.map(r => r[1]));
  return `<h4>${esc(title)}</h4><div class="bars">${rows.map(([k, v]) => {
    const name = nameFn ? nameFn(k) : k;
    return `<div class="row"><span title="${esc(name)}">${esc(name)}</span><span class="track"><span class="fill" style="width:${(v / max * 100).toFixed(1)}%;background:${colorFn(k)}"></span></span><span>${v < 0.1 ? '<0.1' : +v.toFixed(1)}%</span></div>`;
  }).join('')}</div>`;
}
const polyName = k => (POLYMERS[k] && POLYMERS[k] !== k ? `${k} · ${POLYMERS[k]}` : k);
const swatch = k => {
  const key = String(k).toLowerCase().trim();
  const c = SWATCH[key] || SWATCH[key.split(/[\/ ]/)[0]] || '#7d8a94';
  return key === 'black' ? '#3a3f44' : c;
};

function popupHTML(list, i) {
  const r = list[i];
  const lv = LEVEL[r.c];
  const env = ENV[r.e];
  const ds = r.ds || {};
  const pager = list.length > 1
    ? `<div class="pager"><button data-go="${i - 1}" ${i === 0 ? 'disabled' : ''} aria-label="Previous sample">‹</button><span>Sample ${i + 1} of ${list.length} here</span><button data-go="${i + 1}" ${i === list.length - 1 ? 'disabled' : ''} aria-label="Next sample">›</button></div>`
    : '';
  const scaled = state.aligned && r.cf != null;
  const among = `${nf.format(r.gn)} ${env.label.toLowerCase()} samples in ${esc(r.u)}${scaled ? ', compared on the 20–5000 µm range' : ''}`;
  const rankText = r.c === -2
    ? 'Not ranked: the study doesn’t report its smallest particle size, so its count can’t be rescaled to the common size range.'
    : r.c < 0
      ? 'No particles found in this sample'
      : r.top ? `Highest of ${among}` : `Higher than ${r.pc}% of ${among}`;
  const valueRows = scaled
    ? `<dt>Measured:</dt><dd>${esc(fmtVal(r.v))} ${esc(r.u)}</dd>
      <dt>At 20–5000 µm:</dt><dd><span class="chip" style="background:${lv.color};color:${lv.text}">${esc(fmtVal(r.a))} ${esc(r.u)}</span></dd>`
    : `<dt>Concentration:</dt><dd><span class="chip" style="background:${lv.color};color:${lv.text}">${esc(fmtVal(r.v))} ${esc(r.u)}</span></dd>`;
  const details = Object.entries(r.f || {}).filter(([, v]) => v != null && v !== '');
  const links = [];
  if (r.ref?.doi) links.push(`<a href="${esc(r.ref.doi)}" target="_blank" rel="noopener">Study (DOI)</a>`);
  if (ds.url) links.push(`<a href="${esc(ds.url)}" target="_blank" rel="noopener">Dataset</a>`);
  if (r.acc) links.push(`<a href="https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.nodc:${encodeURIComponent(r.acc)}" target="_blank" rel="noopener">NCEI archive record</a>`);
  return `<div class="pop">${pager}
    <h3>${esc(r.n)}</h3>
    <p class="type">${esc(env.label)} · ${esc(KIND[r.k].long)} (<a href="${esc(ds.url)}" target="_blank" rel="noopener">${esc(ds.short || ds.name)}</a>)</p>
    <p class="type">Reported by: ${esc(r.by || ds.org)}</p>
    <hr>
    <p class="when">Sampled: ${esc(fmtDate(r.t))}</p>
    <dl class="val">
      ${valueRows}
      <dt>Level:</dt><dd>${esc(lv.label)}</dd>
    </dl>
    <div class="rank">${rankText}</div>
    ${alignNote(r)}
    ${bars('Plastic types (polymers)', r.p, () => '#4fd1ff', polyName)}
    ${bars('Particle shapes', r.sh, () => '#9fb6c8')}
    ${bars('Particle colors', r.col, swatch)}
    ${bars('Particle sizes', r.sz, () => '#c3a6ff')}
    ${details.length ? `<h4>Sample details</h4><dl class="details">${details.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>` : ''}
    ${r.ref ? `<p class="ref"><b>Source:</b> ${esc(r.ref.t)}</p>` : ''}
    <p class="ref"><b>Data license:</b> ${esc(ds.license || '')}</p>
    <div class="links">${links.join('')}</div>
  </div>`;
}

function alignNote(r) {
  if (!state.aligned || !(r.v > 0)) return '';
  const s = SLOPE[r.e];
  if (r.ds?.one) return '<p class="note">This is the only study on the map reporting this environment in this unit, and all its samples used the same method, so they are compared as measured.</p>';
  if (!s) return '<p class="note">All Nurdle Patrol counts use the same 10-minute search, so they are compared as measured.</p>';
  if (r.cf == null) return '';
  const range = r.hi ? `${fmtVal(r.lo)}–${nf.format(r.hi)} µm` : `${fmtVal(r.lo)} µm and up (5,000 µm assumed as the upper limit)`;
  const floor = r.lo < ALIGN.lo ? ' Its filter is finer than 20 µm, so it is treated as 20 µm, the usual detection limit for identifying particles.' : '';
  const cf = r.cf >= 10 ? nf.format(Math.round(r.cf)) : String(+r.cf.toPrecision(2));
  return `<p class="note">Measured size range: ${esc(range)}.${floor} Rescaled to 20–5000 µm by ×${esc(cf)}, assuming a power-law size distribution with slope ${s[0]} (${esc(s[1])}; <a href="${KOOI}" target="_blank" rel="noopener">Kooi et al. 2021</a>), the method of <a href="${KOELMANS}" target="_blank" rel="noopener">Koelmans et al. 2020</a>.</p>`;
}

const popup = L.popup({ className: 'mp-popup', maxWidth: 380, minWidth: 260, autoPanPadding: [60, 60], offset: [0, -6] });
function openPopup(list, i = 0) {
  const r = list[i];
  const el = document.createElement('div');
  el.innerHTML = popupHTML(list, i);
  el.addEventListener('click', e => {
    const b = e.target.closest('button[data-go]');
    if (!b || b.disabled) return;
    L.DomEvent.stop(e);
    openPopup(list, +b.dataset.go);
  });
  popup.options.maxHeight = Math.max(260, window.innerHeight - 140);
  popup.setLatLng([r.lat, r.lon]).setContent(el);
  if (!map.hasLayer(popup)) popup.openOn(map);
  hideHover();
}

let touchMode = false;
window.addEventListener('touchstart', () => { touchMode = true; }, { passive: true });
map.on('click', e => {
  const list = points.hit(e.layerPoint, touchMode);
  if (list) openPopup(list);
});

const hoverEl = $('hover');
let hoverFrame = 0;
function hideHover() { hoverEl.hidden = true; map.getContainer().style.cursor = ''; }
map.on('mousemove', e => {
  if (touchMode) return;
  cancelAnimationFrame(hoverFrame);
  hoverFrame = requestAnimationFrame(() => {
    const list = points.hit(e.layerPoint, false);
    if (!list) return hideHover();
    const r = list[0];
    map.getContainer().style.cursor = 'pointer';
    hoverEl.innerHTML = `${esc(r.n)} · <b>${esc(fmtVal(shown(r)))}</b> <small>${esc(r.u)}${state.aligned && r.cf != null ? ' at 20–5000 µm' : ''}${list.length > 1 ? ` · ${list.length} samples here` : ''}</small>`;
    hoverEl.style.left = e.originalEvent.clientX + 'px';
    hoverEl.style.top = e.originalEvent.clientY + 'px';
    hoverEl.hidden = false;
  });
});
map.on('mouseout movestart zoomstart', hideHover);

function applyFilters() {
  const f = state.f;
  state.visible = state.all.filter(r =>
    f.env.has(r.e) && f.kind.has(r.k) && f.level.has(r.c) && !(r.ds?.rid && state.hiddenRegions.has(r.ds.rid)) &&
    (r.y ? (f.from == null || r.y >= f.from) && (f.to == null || r.y <= f.to) : f.noYear));
  $('shownCount').textContent = nf.format(state.visible.length);
  $('totalCount').textContent = nf.format(state.all.length);
  points.redraw();
}

function glyph(path) {
  return `<svg class="glyph" viewBox="0 0 24 24" fill="none" stroke="#b9c6cf" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
}
function shapeSVG(kind, color = '#5fd7ff') {
  const s = kind === 'gov' ? '<path d="M9 1.5 16.5 9 9 16.5 1.5 9z"/>' : kind === 'cit' ? '<rect x="2.5" y="2.5" width="13" height="13" rx="3"/>' : '<circle cx="9" cy="9" r="7"/>';
  return `<svg viewBox="0 0 18 18" aria-hidden="true"><g fill="${color}" stroke="#08141b" stroke-width="1.2">${s}</g></svg>`;
}

function buildFilters() {
  const count = key => state.all.filter(r => r.e === key).length;
  $('envList').innerHTML = ENVS.filter(e => count(e.key)).map(e => `<label class="check"><input type="checkbox" data-env="${e.key}" checked>${glyph(e.icon)}<span>${esc(e.label)}</span><small>${nf.format(count(e.key))}</small></label>`).join('');
  const kc = key => state.all.filter(r => r.k === key).length;
  $('kindList').innerHTML = KINDS.map(k => `<label class="check"><input type="checkbox" data-kind="${k.key}" checked>${shapeSVG(k.key, '#a7b4bd').replace('<svg', '<svg class="glyph"')}<span>${esc(k.label)}</span><small>${nf.format(kc(k.key))}</small></label>`).join('');
  $('yearFrom').placeholder = state.yearMin;
  $('yearTo').placeholder = state.yearMax;
  $('yearFrom').min = $('yearTo').min = state.yearMin;
  $('yearFrom').max = $('yearTo').max = state.yearMax;
}

$('filterPanel').addEventListener('change', e => {
  const t = e.target;
  if (t.dataset.env) t.checked ? state.f.env.add(t.dataset.env) : state.f.env.delete(t.dataset.env);
  if (t.dataset.kind) t.checked ? state.f.kind.add(t.dataset.kind) : state.f.kind.delete(t.dataset.kind);
  if (t.id === 'noYear') state.f.noYear = t.checked;
  if (t.id === 'alignSizes') setAligned(t.checked);
  if (t.id === 'yearFrom' || t.id === 'yearTo') {
    const v = parseInt(t.value, 10);
    state.f[t.id === 'yearFrom' ? 'from' : 'to'] = Number.isFinite(v) ? v : null;
  }
  applyFilters();
});
$('resetFilters').addEventListener('click', () => {
  state.f.env = new Set(ENVS.map(e => e.key));
  state.f.kind = new Set(KINDS.map(k => k.key));
  state.f.level = new Set(LEVELS.map(l => l.c));
  state.f.from = state.f.to = null;
  state.f.noYear = true;
  document.querySelectorAll('#filterPanel input[type=checkbox]').forEach(i => { i.checked = true; });
  if (!state.aligned) setAligned(true);
  $('yearFrom').value = $('yearTo').value = '';
  buildLegend();
  applyFilters();
});

function setAligned(on) {
  state.aligned = on;
  rank(state.all);
  map.closePopup();
  buildLegend();
  applyFilters();
}

function buildLegend() {
  $('levelList').innerHTML = LEVELS.filter(l => !l.aligned || state.aligned).map(l => `<li><button data-level="${l.c}" aria-pressed="${state.f.level.has(l.c)}" title="Show or hide ${esc(l.label.toLowerCase())} samples"><span class="sw" style="background:${l.color}${l.ring ? `;box-shadow:inset 0 0 0 1.5px ${l.ring}` : ''}"></span>${esc(l.label)}</button></li>`).join('');
  $('shapeList').innerHTML = KINDS.map(k => `<li><span>${shapeSVG(k.key)}${esc(k.label)}</span></li>`).join('');
}
$('levelList').addEventListener('click', e => {
  const b = e.target.closest('button[data-level]');
  if (!b) return;
  const c = +b.dataset.level;
  state.f.level.has(c) ? state.f.level.delete(c) : state.f.level.add(c);
  b.setAttribute('aria-pressed', state.f.level.has(c));
  applyFilters();
});

function buildSources() {
  const counts = new Map();
  for (const r of state.all) counts.set(r.ds, (counts.get(r.ds) || 0) + 1);
  const noaaLine = state.noaa.mode === 'live'
    ? `<p class="live">Queried live from NOAA’s API when this page opened.${state.noaa.lastEdit ? ` NCEI last edited the database on ${dayOf(state.noaa.lastEdit)}.` : ''}</p>`
    : `<p>Saved copy from ${state.noaa.taken ? dayOf(Date.parse(state.noaa.taken)) : 'the last build'}: NOAA’s live API isn’t reachable from this page.</p>`;
  const list = [NOAA_DATASETS.sci, NOAA_DATASETS.cit, ...state.datasets];
  $('sourcesBody').innerHTML = `<p>${nf.format(state.all.length)} samples from ${list.length} datasets. Government and research data only; every popup links back to its study and dataset.</p>`
    + list.map(d => `<div class="src">
      <h4><span>${esc(d.name)}</span><small>${nf.format(counts.get(d) || 0)}</small></h4>
      <p>${esc(d.org)}${d.region ? ' · ' + esc(d.region) : ''}</p>
      ${d.noaa ? noaaLine : `<p>${d.updated ? 'Published or updated ' + esc(fmtDate(d.updated)) + ' · ' : ''}${esc(d.license)}</p>`}
      ${d.note ? `<p>${esc(d.note)} <a href="${esc(d.noteUrl)}" target="_blank" rel="noopener">Riverkeeper’s post</a></p>` : ''}
      <p><a href="${esc(d.url)}" target="_blank" rel="noopener">Dataset page</a>${d.doi && d.doi !== d.url ? ` · <a href="${esc(d.doi)}" target="_blank" rel="noopener">Paper / DOI</a>` : ''}</p>
    </div>`).join('')
    + `<p class="src">Lake, river, sediment, soil and groundwater files were converted on ${state.built ? dayOf(Date.parse(state.built)) : 'the last build'} by <code>scripts/build_data.py</code>. Base map: Natural Earth (public domain).</p>`;
}

function search(q) {
  q = q.trim().toLowerCase();
  const out = $('searchResults');
  if (q.length < 2) { out.innerHTML = ''; return; }
  const groups = new Map();
  for (const r of state.all) {
    if (!r.n.toLowerCase().includes(q)) continue;
    const key = r.n + '|' + r.e;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  const top = [...groups.values()].sort((a, b) => b.length - a.length).slice(0, 12);
  out.innerHTML = top.length
    ? top.map((g, i) => `<li><button data-i="${i}">${esc(g[0].n)}<small>${esc(ENV[g[0].e].label)} · ${g.length} sample${g.length > 1 ? 's' : ''}</small></button></li>`).join('')
    : '<li class="none">No matching places</li>';
  out.onclick = e => {
    const b = e.target.closest('button[data-i]');
    if (!b) return;
    const g = top[+b.dataset.i];
    state.f.env.add(g[0].e);
    document.querySelectorAll(`#envList input[data-env="${g[0].e}"]`).forEach(i => { i.checked = true; });
    applyFilters();
    const bounds = L.latLngBounds(g.map(r => [r.lat, r.lon]));
    map.flyToBounds(bounds.pad(0.3), { maxZoom: 9, duration: 0.8 });
    map.once('moveend', () => openPopup([...g].sort((a, b) => (b.c - a.c) || (b.v - a.v))));
    if (window.innerWidth < 700) closePanels();
  };
}
$('searchInput').addEventListener('input', e => search(e.target.value));

const panels = { btnSearch: 'searchPanel', btnFilter: 'filterPanel', btnSources: 'sourcesPanel', btnHelp: 'helpPanel' };
function closePanels() {
  for (const [b, p] of Object.entries(panels)) { $(p).hidden = true; $(b).setAttribute('aria-pressed', 'false'); }
}
for (const [b, p] of Object.entries(panels)) {
  $(b).addEventListener('click', () => {
    const open = $(p).hidden;
    closePanels();
    if (open) {
      $(p).hidden = false;
      $(b).setAttribute('aria-pressed', 'true');
      if (p === 'searchPanel') $('searchInput').focus();
    }
  });
}
document.querySelectorAll('.panel .close').forEach(c => c.addEventListener('click', closePanels));
$('zoomIn').addEventListener('click', () => map.zoomIn());
$('zoomOut').addEventListener('click', () => map.zoomOut());
$('btnWorld').addEventListener('click', () => map.flyTo([28, -40], window.innerWidth < 700 ? 2 : 3, { duration: 0.8 }));
$('btnLegend').addEventListener('click', () => $('legend').classList.toggle('open'));
document.querySelector('.legend .close').addEventListener('click', () => $('legend').classList.remove('open'));
$('btnLayers').addEventListener('click', () => {
  const open = $('layerMenu').hidden;
  $('layerMenu').hidden = !open;
  $('btnLayers').setAttribute('aria-expanded', open);
});
$('layerMenu').addEventListener('click', e => {
  const b = e.target.closest('button[data-key]');
  if (b) setBasemap(b.dataset.key);
  const fly = e.target.closest('button[data-fly]');
  if (fly) {
    const pts = state.all.filter(r => r.ds?.rid === fly.dataset.fly).map(r => [r.lat, r.lon]);
    if (pts.length) map.flyToBounds(L.latLngBounds(pts).pad(0.6), { maxZoom: 14, duration: 0.8 });
    $('layerMenu').hidden = true;
    $('btnLayers').setAttribute('aria-expanded', false);
  }
});
$('layerMenu').addEventListener('change', e => {
  const id = e.target.dataset.region;
  if (!id) return;
  e.target.checked ? state.hiddenRegions.delete(id) : state.hiddenRegions.add(id);
  applyFilters();
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { closePanels(); $('layerMenu').hidden = true; map.closePopup(); }
});
for (const id of ['searchPanel', 'filterPanel', 'sourcesPanel', 'helpPanel', 'legend']) L.DomEvent.disableScrollPropagation($(id));

startAnalytics();
buildLayerMenu();
probeTiles().then(ok => { tilesOk = ok; buildLayerMenu(); });
document.fonts?.load('700 12px Barlow').then(() => points.redraw());
load();
}
