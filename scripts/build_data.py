"""Download official microplastics datasets and build the map's data files.

Run from the MP_map folder:

    python scripts/build_data.py

Writes:
    data/samples.json   one array, one sample record per line
    data/meta.json      datasets, references, environment groups, build date
    data/basemap.json   Natural Earth land, borders, lakes, rivers and cities

Raw downloads are cached in .cache/ (delete it to force a fresh download).
Only needs openpyxl beyond the standard library.
"""

import csv
import datetime as dt
import io
import json
import math
import re
import time
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache"
OUT = ROOT / "data"
UA = {"User-Agent": "mp-map-builder/1.0 (research visualization)"}

NOAA_LAYER = (
    "https://services2.arcgis.com/C8EMgrsFcRFL6LrL/arcgis/rest/services/"
    "Hub_Microplastics_Replace/FeatureServer/0"
)
ZENODO = "https://zenodo.org/api/records/{rec}/files/{name}/content"
SCIENCEBASE = "https://www.sciencebase.gov/catalog/item/{id}?format=json"
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{name}.geojson"


# ---------------------------------------------------------------- helpers

def fetch(url, name=None, refresh=False):
    """Download url into the cache and return the file path."""
    CACHE.mkdir(exist_ok=True)
    name = name or re.sub(r"[^A-Za-z0-9._-]+", "_", url)[-120:]
    path = CACHE / name
    if path.exists() and path.stat().st_size > 0 and not refresh:
        return path
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                path.write_bytes(r.read())
            return path
        except Exception as e:  # network hiccup: retry with backoff
            if attempt == 3:
                raise
            print(f"  retry {url[:80]} ({e})")
            time.sleep(2 + attempt * 3)


def fetch_json(url, name=None, refresh=False):
    return json.loads(fetch(url, name, refresh).read_text(encoding="utf-8"))


def num(x):
    """Parse a number, returning None for blanks, NA, ND and the like."""
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return None if (isinstance(x, float) and math.isnan(x)) else float(x)
    s = str(x).strip().replace(",", "")
    if s.lower() in ("", "na", "nd", "n/a", "none", "-", "not applicable"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def clean(x):
    if x is None:
        return None
    s = str(x).strip()
    return s or None


def pct(counts):
    """Turn {label: count} into {label: percent} rounded, dropping zeros."""
    tot = sum(v for v in counts.values() if v)
    if not tot:
        return None
    out = {k: round(100 * v / tot, 1) for k, v in counts.items() if v}
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def mdy(s):
    """'7/16/2018' -> '2018-07-16'."""
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", str(s or ""))
    return f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m else clean(s)


def ymd(s):
    """'20250506' -> '2025-05-06'."""
    s = str(s or "").strip()
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if re.fullmatch(r"\d{8}", s) else clean(s)


def year_of(s):
    m = re.search(r"(19|20)\d{2}", str(s or ""))
    return int(m[0]) if m else None


def sig(v):
    """Round to 4 significant figures to keep the JSON small."""
    if v is None or v == 0:
        return v
    return float(f"{v:.4g}")


class Refs:
    """Deduplicated reference list; records point at an index."""

    def __init__(self):
        self.items, self.index = [], {}

    def add(self, text, doi=None, url=None):
        text = clean(text)
        if not text:
            return None
        key = (text, doi)
        if key not in self.index:
            self.index[key] = len(self.items)
            ref = {"t": text}
            if doi:
                ref["doi"] = doi if doi.startswith("http") else f"https://doi.org/{doi}"
            if url:
                ref["url"] = url
            self.items.append(ref)
        return self.index[key]


REFS = Refs()
DATASETS = []
RECORDS = []


def dataset(**kw):
    DATASETS.append(kw)
    return len(DATASETS) - 1


SIZE_RE = re.compile(r"(\d*\.?\d+)\s*(?:[–-]\s*(\d*\.?\d+)\s*)?(mm|µm|μm|um)\b")


def size_range(text):
    """Smallest and largest particle size in µm named in a text such as
    "0.355–5.6 mm", "106 µm and larger" or "50 μm field screen; 0.45 μm final filter".
    The upper limit is None when only a lower limit is given."""
    los, his = [], []
    for a, b, unit in SIZE_RE.findall(str(text or "")):
        k = 1000 if unit == "mm" else 1
        los.append(float(a) * k)
        if b:
            his.append(float(b) * k)
    return (min(los) if los else None), (max(his) if his else None)


def add(rec):
    if rec.get("lat") is None or rec.get("lon") is None:
        return
    if not (-90 <= rec["lat"] <= 90 and -180 <= rec["lon"] <= 180):
        return
    rec["lat"], rec["lon"] = round(rec["lat"], 5), round(rec["lon"], 5)
    rec["v"] = sig(rec["v"])
    rec["u"] = rec["u"].replace("items", "particles")
    rec["y"] = rec.get("y") or year_of(rec.get("t"))
    rec["f"] = {k: v for k, v in (rec.get("f") or {}).items() if v not in (None, "", "NA")}
    if rec.get("lo") is None:
        f = rec["f"]
        rec["lo"], rec["hi"] = size_range(f.get("Size range") or f.get("Size fractions") or f.get("Mesh / filter size"))
    for k in ("lo", "hi"):
        if rec.get(k) is None:
            rec.pop(k, None)
        else:
            rec[k] = round(rec[k], 3)
    for k in ("p", "sh", "f", "r", "t", "n"):
        if rec.get(k) in (None, {}, ""):
            rec.pop(k, None)
    RECORDS.append(rec)


# ------------------------------------------------- USGS site coordinates

_site_cache = {}


def usgs_sites(ids):
    """Look up decimal lat/lon for USGS station ids through the NWIS site service."""
    want = [i for i in ids if i not in _site_cache]
    for k in range(0, len(want), 80):
        chunk = want[k:k + 80]
        url = ("https://waterservices.usgs.gov/nwis/site/?format=rdb&siteOutput=basic&siteStatus=all&sites="
               + ",".join(chunk))
        try:
            text = fetch(url, f"nwis_{abs(hash(','.join(chunk)))}.rdb").read_text()
        except Exception as e:
            print("  NWIS lookup failed:", e)
            continue
        lines = [l for l in text.splitlines() if l and not l.startswith("#")]
        if len(lines) < 3:
            continue
        head = lines[0].split("\t")
        for line in lines[2:]:
            row = dict(zip(head, line.split("\t")))
            _site_cache[row["site_no"]] = (num(row["dec_lat_va"]), num(row["dec_long_va"]), row["station_nm"])
    for i in ids:  # 15-digit ids encode the location: DDMMSS DDDMMSS NN
        if i not in _site_cache and re.fullmatch(r"\d{15}", i):
            lat = int(i[0:2]) + int(i[2:4]) / 60 + int(i[4:6]) / 3600
            lon = -(int(i[6:9]) + int(i[9:11]) / 60 + int(i[11:13]) / 3600)
            _site_cache[i] = (lat, lon, None)
    return {i: _site_cache.get(i) for i in ids}


def station(sid):
    """USGS ids lose their leading zero in spreadsheets: 4024000 -> 04024000."""
    sid = re.sub(r"\D", "", str(sid))
    return sid.zfill(8) if len(sid) < 8 else sid


def sciencebase(item_id):
    """Return (item json, {file name: url}) for a ScienceBase data release."""
    item = fetch_json(SCIENCEBASE.format(id=item_id), f"sb_{item_id}.json")
    return item, {f["name"]: f["url"] for f in item.get("files", [])}


def usgs_dataset(item_id, short, region):
    item, files = sciencebase(item_id)
    doi = None
    for ident in item.get("identifiers", []):
        if ident.get("type") == "DOI":
            doi = ident["key"].replace("doi:", "")
    cite = item.get("citation") or item["title"]
    ds = dataset(
        id=f"usgs-{item_id[:8]}", name=item["title"], short=short, org="U.S. Geological Survey",
        kind="gov", url=f"https://www.sciencebase.gov/catalog/item/{item_id}", license="Public domain (U.S. Government)",
        region=region, doi=f"https://doi.org/{doi}" if doi else None,
        updated=(item.get("provenance") or {}).get("lastUpdated", "")[:10] or None,
    )
    ref = REFS.add(cite, doi)
    return ds, ref, files


def read_csv(path, skip=0, delim=","):
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    head = [h.strip() for h in rows[skip]]
    return [dict(zip(head, r)) for r in rows[skip + 1:] if any(c.strip() for c in r)]


SHAPE_NAMES = {
    "fragments": "Fragment", "fragment": "Fragment", "pellets": "Pellet/bead", "pellets/beads": "Pellet/bead",
    "beads/pellets": "Pellet/bead", "bead/pellet": "Pellet/bead", "fibers/lines": "Fiber/line",
    "fiberslines": "Fiber/line", "fiber/line": "Fiber/line", "fibers": "Fiber/line", "fiber": "Fiber/line",
    "films": "Film", "film": "Film", "foams": "Foam", "foam": "Foam", "foam/rubber": "Foam/rubber",
    "tire-like foams": "Tire-like foam", "aggregate": "Aggregate", "sphere": "Sphere",
}


def shape_name(s):
    s = s.strip().lower()
    return SHAPE_NAMES.get(s, s.capitalize())


# ----------------------------------------------------- NOAA NCEI (marine)

NOAA_FIELDS = [
    "ObjectId", "Latitude__degree_", "Longitude_degree_", "Medium", "Microplastics_measurement", "Unit",
    "Date__MM_DD_YYYY_", "Study_Type", "Short_Reference", "DOI", "Location_Oceans", "Location_Regions",
    "Location_SubRegions", "Country", "State", "Beach_Location", "Sampling_Method", "Mesh_size__mm_",
    "Water_Sample_Depth__m_", "Sediment_Sample_Depth__m_", "Ocean_Bottom_Depth__m_", "Volunteers_Number",
    "Collecting_Time__min_", "Standardized_Nurdle__Amount", "Concentration_class_text", "Concentration_class_range", "ORGANIZATION",
    "NCEI_Accession_No",
]


def noaa_snapshot():
    """Save a compact copy of the NOAA layer. The map queries NOAA's API live;
    this copy is only used where the page cannot reach the API (sandboxed hosts)."""
    print("NOAA NCEI snapshot (fallback for offline use) …")
    meta = fetch_json(NOAA_LAYER + "?f=json", "noaa_layer.json", refresh=True)
    edited = meta.get("editingInfo", {}).get("dataLastEditDate")
    count = fetch_json(NOAA_LAYER + "/query?where=1%3D1&returnCountOnly=true&f=json", "noaa_count.json", refresh=True)["count"]
    page = meta.get("maxRecordCount", 1000)
    rows = []
    for off in range(0, count, page):
        q = urllib.parse.urlencode({
            "where": "1=1", "outFields": ",".join(NOAA_FIELDS), "returnGeometry": "false",
            "orderByFields": "ObjectId", "resultOffset": off, "resultRecordCount": page, "f": "json",
        })
        feats = fetch_json(f"{NOAA_LAYER}/query?{q}", f"noaa_{off}.json", refresh=True)["features"]
        rows += [[f["attributes"].get(k) for k in NOAA_FIELDS] for f in feats]
    q = urllib.parse.urlencode({"where": "1=1", "outFields": "Short_Reference,DOI,Long_Reference",
                                "returnDistinctValues": "true", "returnGeometry": "false", "f": "json"})
    refs = [f["attributes"] for f in fetch_json(f"{NOAA_LAYER}/query?{q}", "noaa_refs.json", refresh=True)["features"]]
    # Text columns repeat a lot: store each as a list of distinct values plus indexes.
    dicts = {}
    for j, field in enumerate(NOAA_FIELDS):
        if any(isinstance(r[j], str) for r in rows):
            values = sorted({r[j] for r in rows if r[j] is not None})
            pos = {v: i for i, v in enumerate(values)}
            for r in rows:
                r[j] = None if r[j] is None else pos[r[j]]
            dicts[field] = values
    snap = {"taken": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), "lastEdit": edited,
            "fields": NOAA_FIELDS, "dicts": dicts, "rows": rows, "refs": refs}
    (OUT / "noaa_snapshot.json").write_text(json.dumps(snap, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"  {len(rows)} of {count} records, {len(refs)} references")


# --------------------------------------------- Global lake synthesis (Zenodo)

def build_lakes(geo):
    print("Global lake surface-water synthesis …")
    path = fetch(ZENODO.format(rec=24837452, name="lake_water_microplastics_synthesis.csv"), "lake_water.csv")
    rows = read_csv(path)
    ds = dataset(id="lakes", name="Global lake surface-water microplastics synthesis (87 studies)",
                 short="Global lake synthesis (Zenodo)", org="Nankai University (Hu lab), compiled from 87 peer-reviewed studies",
                 kind="sci", url="https://doi.org/10.5281/zenodo.24837452", doi="https://doi.org/10.5281/zenodo.24837452",
                 license="CC BY 4.0", region="Global lakes", updated="2026-12-04")
    for i, r in enumerate(rows):
        lat, lon = num(r["lat"]), num(r["lon"])
        if lat is None:
            continue
        lake, country = geo.lake(lon, lat), geo.country(lon, lat)
        name = lake or (f"{r['Lake_Type'].split(',')[0].strip()} lake" if r.get("Lake_Type") else "Lake")
        if country:
            name += f", {country}"
        add({
            "id": f"lake-{i}", "e": "lake", "k": "sci", "lat": lat, "lon": lon,
            "v": num(r["MPs"]), "u": "items/m³", "t": clean(r["Sampling Time"]), "n": name, "s": ds,
            "r": REFS.add(r["Reference"]),
            "f": {
                "Water type": r["Environmental Matrix"], "Lake type": r["Lake_Type"],
                "Climate zone": r["Climate_Zone"], "Sampling method": r["Sampling Type"] + (f" ({r['Sampling_Method_Category']})" if r.get("Sampling_Method_Category") else ""),
                "Mesh / filter size": r["Mesh Size"], "Samples": r["Samples and Replicate"],
                "Volume sampled": f"{r['Sampled_Volume_m3']} m³" if num(r["Sampled_Volume_m3"]) else None,
                "Sampling depth": f"{r['Sampling_Depth_m']} m" if num(r["Sampling_Depth_m"]) is not None else None,
                "Digestion": r["Digested Solution"], "Density separation": r["Floated Solution"],
                "Polymer identification": r["Detection Method"],
            },
        })


# ---------------------------------------------- Global soil dataset (Zenodo)

def build_soil():
    print("Global soil microplastics dataset …")
    name = "A%20global%20dataset%20of%20soil%20microplastics%20(2005-2026).xlsx"
    path = fetch(ZENODO.format(rec=20806151, name=name), "soil.xlsx")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    info = list(wb["information"].iter_rows(values_only=True))
    char = list(wb["characteristics"].iter_rows(values_only=True))
    head = info[0]
    groups, labels = char[0], char[1]
    group_of, cur = [], None
    for g in groups:
        cur = g or cur
        group_of.append(cur)
    chars = {}
    for row in char[2:]:
        if row[0] is None:
            continue
        d = {"size": {}, "shape": {}, "poly": {}}
        for j, val in enumerate(row):
            v = num(val)
            if j < 2 or not v:
                continue
            key = {"Size (%)": "size", "Shape (%)": "shape", "Composition(%)": "poly"}.get(group_of[j])
            if key:
                d[key][labels[j]] = round(v, 1)
        chars[row[0]] = d
    ds = dataset(id="soil", name="A global dataset of soil microplastics (2005–2026)", short="Global soil dataset (Zenodo)",
                 org="Wu, Su et al., compiled from peer-reviewed studies", kind="sci",
                 url="https://doi.org/10.5281/zenodo.20806151", doi="https://doi.org/10.5194/essd-2026-536",
                 license="CC BY 4.0", region="Global soils, 49 countries", updated="2026-06-23")
    for row in info[1:]:
        r = dict(zip(head, row))
        if r["ID"] is None:
            continue
        c = chars.get(r["ID"], {})
        depth = f"{r['Upper depth (cm)']}–{r['Lower depth (cm)']} cm" if r.get("Upper depth (cm)") is not None else None
        size = f"{r['Size min(μm)']}–{r['Size max(μm)']} µm" if r.get("Size min(μm)") is not None else None
        tex = [f"{k} {r[k + ' (%)']}%" for k in ("Clay", "Silt", "Sand") if num(r.get(k + " (%)")) is not None]
        add({
            "id": f"soil-{r['ID']}", "e": "soil", "k": "sci",
            "lat": num(r["Latitude"]), "lon": num(r["Longitude"]),
            "v": num(r["abundance_numeric"]), "u": "items/kg", "t": clean(r["Sampling date"]),
            "y": year_of(r["Sampling date"]) or year_of(r["Publication year"]),
            "n": clean(r["Location"]) or "Soil site", "s": ds,
            "r": REFS.add(f"{r['Author']} ({r['Publication year']}). {r['Title']}. {r['Journal']}."),
            "lo": num(r.get("Size min(μm)")), "hi": num(r.get("Size max(μm)")),
            "p": c.get("poly") or ({str(r["Dominant polymer"]): None} if r.get("Dominant polymer") else None),
            "sh": c.get("shape") or None, "sz": c.get("size") or None,
            "f": {
                "Land use": r["Land use"], "Original land use": r["Original Land use"],
                "Soil layer depth": depth, "Particle size range studied": size,
                "Dominant polymer": clean(r["Dominant polymer"]), "Dominant shape": clean(r["Dominant shape"]),
                "Dominant size": clean(r["Dominant size range"]),
                "Extraction": clean(r["Sample pretreatment"]),
                "Identification": clean(r["Identification and Quantification of MPs"]),
                "Soil organic carbon/matter": f"{r['SOC/SOM (g/kg)']} g/kg" if num(r.get("SOC/SOM (g/kg)")) else None,
                "Soil texture": ", ".join(tex) or None,
                "Soil pH": clean(r["pH"]),
            },
        })


# ------------------------------------------------------- USGS data releases

def build_usgs_gl_tributaries():
    ds, ref, files = usgs_dataset("5748a29be4b07e28b664dd62", "USGS · 29 Great Lakes tributaries", "Great Lakes basin, USA")
    name = next(n for n in files if n.endswith(".csv"))
    text = fetch(files[name], "usgs_gl_trib.csv").read_text(encoding="utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(text)))
    head = rows[4]
    recs = []
    for row in rows[5:]:
        if row and row[0].strip().upper().startswith("BLANK"):
            break
        r = dict(zip(head, row))
        if r.get("Particle size category") == "total_all":
            recs.append(r)
    sites = usgs_sites(sorted({station(r["USGS station ID"]) for r in recs}))
    for i, r in enumerate(recs):
        sid = station(r["USGS station ID"])
        loc = sites.get(sid)
        if not loc:
            continue
        shapes = {"Fragment": num(r["Count of fragments"]), "Pellet/bead": num(r["Count of pellets/beads"]),
                  "Fiber/line": num(r["Count of fibers/lines"]), "Film": num(r["Count of films"]), "Foam": num(r["Count of foams"])}
        add({
            "id": f"usgsgl-{i}", "e": "river", "k": "gov", "lat": loc[0], "lon": loc[1],
            "v": num(r["Concentration total/m3"]), "u": "particles/m³", "t": mdy(r["Date"]),
            "n": r["Station name"], "s": ds, "r": ref, "sh": pct(shapes),
            "f": {"USGS station": sid, "Flow condition": r["Hydrologic condition"],
                  "Sampling method": f"333 µm neuston net ({r['Sampling method'].lower()})",
                  "Volume sampled": f"{r['Volume sampled (m3)']} m³", "Particles counted": r["Count total"],
                  "Size range": "0.333 mm and larger", "Field notes": r["Water conditions"]},
        })


def build_usgs_delaware():
    ds, ref, files = usgs_dataset("5f57e8b482cea1f95a61a7c1", "USGS · Delaware River 2018", "Delaware River, USA")
    rows = read_csv(fetch(files["Delaware_River_Microplastics_Results.csv"], "usgs_delaware.csv"), skip=3)
    groups = defaultdict(list)
    for r in rows:
        if r["Sample type"].strip() != "regular" or r["Environmental compartment"] not in ("water", "sediment"):
            continue
        groups[(r["Sample name"], r["Environmental compartment"])].append(r)
    cols = {"Pellet/bead": "Concentration of beads/pellets", "Fiber/line": "Concentration of fibers", "Film": "Concentration of films",
            "Foam": "Concentration of foams", "Tire-like foam": "Concentration of tire-like foams", "Fragment": "Concentration of fragments"}
    for (sample, comp), rs in groups.items():
        r0 = rs[0]
        totals = [r for r in rs if "total" in r["Size fraction, micrometers"].lower()]
        fractions = [r for r in rs if r not in totals]
        use = totals[:1] or fractions
        total = sum(num(r["Concentration total"]) or 0 for r in use)
        shapes = {k: sum(num(r[c]) or 0 for r in use) for k, c in cols.items()}
        water = comp == "water"
        add({
            "id": f"usgsdel-{sample}", "e": "river" if water else "riversed", "k": "gov",
            "lat": num(r0["Latitude, decimal degrees"]), "lon": num(r0["Longitude, decimal degrees"]),
            "v": total, "u": "particles/m³" if water else "particles/kg (dry)", "t": mdy(r0["Sample date"]),
            "n": r0["Site name"], "s": ds, "r": ref, "sh": pct(shapes),
            "f": {"Sample": sample, "Size fractions": ", ".join(sorted({r['Size fraction, micrometers'] + ' µm' for r in fractions})),
                  "Volume filtered": f"{r0['Volume filtered, cubic meters']} m³" if water else None,
                  "Dry weight": f"{r0['Dry weight, grams']} g" if not water else None,
                  "Field notes": clean(r0.get("Field comments"))},
        })


def build_usgs_galveston():
    ds, ref, files = usgs_dataset("6aa027f41ba49bc7511509d7", "USGS · Galveston Bay tributaries", "Galveston Bay, Texas, USA")
    sites = {r["site_no"]: r for r in read_csv(fetch(files["MP_SiteInformation.txt"], "usgs_gal_sites.txt"), delim="\t")}
    poly_rows = read_csv(fetch(files["MP_BySizeAndPolymer_980to5600.txt"], "usgs_gal_poly.txt"), delim="\t")
    morph_rows = read_csv(fetch(files["MP_BySizeAndMorphology_980to5600.txt"], "usgs_gal_morph.txt"), delim="\t")
    samples = {}
    for r in poly_rows:
        if r["sample_type"] != "Environmental":
            continue
        key = (r["site_no"], r["date"])
        s = samples.setdefault(key, {"r": r, "poly": defaultdict(float), "shape": defaultdict(float)})
        s["poly"][r["polymer_type"]] += num(r["particle_count"]) or 0
    for r in morph_rows:
        key = (r["site_no"], r["date"])
        if key in samples:
            samples[key]["shape"][shape_name(r["morphology"])] += num(r["particle_count"]) or 0
    for (site, date), s in samples.items():
        r, info = s["r"], sites.get(site)
        if not info:
            continue
        count = sum(s["poly"].values())
        vol = num(r["water_vol_m3"])
        add({
            "id": f"usgsgal-{site}-{date}", "e": "river", "k": "gov",
            "lat": num(info["latitude"]), "lon": num(info["longitude"]),
            "v": count / vol if vol else None, "u": "particles/m³", "t": date,
            "n": info["site_nm"], "s": ds, "r": ref, "p": pct(s["poly"]), "sh": pct(s["shape"]),
            "f": {"USGS station": site, "Flow condition": r["hydrologic_cond"], "Size range": "0.98–5.6 mm",
                  "Volume sampled": f"{r['water_vol_m3']} m³", "Particles counted": int(count),
                  "Discharge": f"{r['discharge']} ft³/s" if num(r["discharge"]) else None},
        })


def build_usgs_ne_streams():
    ds, ref, files = usgs_dataset("5ea07ab282cefae35a135323", "USGS · Northeastern US streams", "Northeastern USA")
    rows = read_csv(fetch(files["Microplastics_Summary_Data.txt"], "usgs_ne.txt"))
    groups = defaultdict(list)
    for r in rows:
        groups[(r["Station number"].strip(), r["Sampling date"])].append(r)
    sites = usgs_sites(sorted({station(k[0]) for k in groups}))
    cols = ["Fiber/Line", "Fragment", "Bead/Pellet", "Film", "Foam/Rubber"]
    for (sid, date), rs in groups.items():
        loc = sites.get(station(sid))
        if not loc:
            continue
        r0 = rs[0]
        vol = num(r0["Volume filtered"])
        total = sum(num(r["Total particles"]) or 0 for r in rs)
        shapes = {shape_name(c): sum(num(r[c]) or 0 for r in rs) for c in cols}
        add({
            "id": f"usgsne-{sid}-{date}", "e": "river", "k": "gov", "lat": loc[0], "lon": loc[1],
            "v": total / vol if vol else None, "u": "particles/m³", "t": ymd(date),
            "n": r0["Station name"], "s": ds, "r": ref, "sh": pct(shapes),
            "f": {"USGS station": station(sid), "Flow condition": r0["Sampling conditions"],
                  "Sampling method": f"{r0['Type of net'].strip()} net from {r0['Sampling platform']}",
                  "Volume filtered": f"{vol} m³", "Particles counted": int(total), "Size range": "0.355–5.6 mm"},
        })


def build_usgs_alplaus():
    ds, ref, files = usgs_dataset("640f569fd34e254fd352e1b3", "USGS · Alplaus Kill, NY", "Alplaus Kill, New York, USA")
    rows = read_csv(fetch(files["AK_Microplastics.csv"], "usgs_ak.csv"))
    loc = usgs_sites(["01355470"])["01355470"]
    groups = defaultdict(list)
    for r in rows:
        if r["Sample_Type"] == "Environmental":
            groups[r["Sample_Name"]].append(r)
    for name, rs in groups.items():
        r0 = rs[0]
        vol_l = num(r0["Total Volume Sampled (liters)"])
        count = sum(num(r["Particle_Count"]) or 0 for r in rs)
        shapes, colors = defaultdict(float), defaultdict(float)
        for r in rs:
            shapes[shape_name(r["Particle_Type"])] += num(r["Particle_Count"]) or 0
            colors[r["Particle_Color"]] += num(r["Particle_Count"]) or 0
        add({
            "id": f"usgsak-{name}", "e": "river", "k": "gov", "lat": loc[0], "lon": loc[1],
            "v": count / vol_l * 1000 if vol_l else None, "u": "particles/m³", "t": mdy(r0["Date"]),
            "n": "Alplaus Kill at Glenridge, NY", "s": ds, "r": ref, "sh": pct(shapes), "col": pct(colors),
            "f": {"Sample": name, "USGS station": "01355470", "Volume sampled": f"{vol_l / 1000:.1f} m³" if vol_l else None,
                  "Discharge": f"{r0['Discharge (cfs)']} ft³/s", "Particles counted": int(count), "Size range": "0.355–5.6 mm"},
        })


def build_usgs_milwaukee():
    ds, ref, files = usgs_dataset("5cb0d7bfe4b0c3b0065741b0", "USGS · Milwaukee streams, harbor & Lake Michigan", "Milwaukee, Wisconsin, USA")
    rows = read_csv(fetch(files["water_and_sed_data.csv"], "usgs_milw.csv"))
    groups = defaultdict(list)
    for r in rows:
        if r["Sample_type"] == "regular":
            groups[(r["USGS_site_ID"], r["Field_ID"], r["Sample_media"], r["Date"])].append(r)
    sites = usgs_sites(sorted({station(k[0]) for k in groups}))
    cols = {"Fragment": "Result_fragments", "Pellet/bead": "Result_pellets", "Fiber/line": "Result_FibersLines",
            "Film": "Result_films", "Foam": "Result_foams"}
    for (sid, fid, media, date), rs in groups.items():
        loc = sites.get(station(sid))
        if not loc:
            continue
        totals = [r for r in rs if r["Particle_size_range"].startswith("total")]
        use = totals or rs
        total = sum(num(r["Result_total"]) or 0 for r in use)
        shapes = {k: sum(num(r[c]) or 0 for r in use) for k, c in cols.items()}
        site = rs[0]["Site_name"].strip()
        lake = "Lake Michigan" in site or "Outer Harbor" in site
        water = media == "water"
        env = ("lake" if lake else "river") if water else ("lakesed" if lake else "riversed")
        add({
            "id": f"usgsmke-{fid}-{date}", "e": env, "k": "gov", "lat": loc[0], "lon": loc[1],
            "v": total, "u": "particles/m³" if water else "particles/kg (dry)", "t": mdy(date),
            "n": site, "s": ds, "r": ref, "sh": pct(shapes),
            "f": {"Sample": fid, "USGS site": station(sid), "Sample depth": f"{rs[0]['Sample_depth_ft']} ft" if num(rs[0]["Sample_depth_ft"]) is not None else None,
                  "Water depth": f"{rs[0]['Water_depth_ft']} ft" if num(rs[0]["Water_depth_ft"]) is not None else None,
                  "Volume filtered": f"{rs[0]['Volume_filtered_in_cubic_meters']} m³" if water else None,
                  "Size range": "0.333 mm and larger" if water else "0.125 mm and larger"},
        })


def build_usgs_lake_sediment():
    ds, ref, files = usgs_dataset("5d4203c6e4b01d82ce8da886", "USGS · Lake Michigan & Lake Erie sediment", "Lake Michigan and Lake Erie")
    rows = read_csv(fetch(files["MIandER_SedData.csv"], "usgs_mier.csv"))
    groups = defaultdict(list)
    for r in rows:
        if r["Sample Type"] == "regular":
            groups[(r["USGS Site ID"], r["Field ID"], r["Collection Date"])].append(r)
    sites = usgs_sites(sorted({k[0] for k in groups}))
    cols = {"Fragment": "Concentration Fragments", "Pellet/bead": "Concentration Pellets", "Fiber/line": "Concentration Fibers/Lines",
            "Film": "Concentration Films", "Foam": "Concentration Foams"}
    for (sid, fid, date), rs in groups.items():
        loc = sites.get(sid)
        if not loc:
            continue
        total = sum(num(r["Concentration Total"]) or 0 for r in rs)
        add({
            "id": f"usgsmier-{fid}", "e": "lakesed", "k": "gov", "lat": loc[0], "lon": loc[1],
            "v": total, "u": "particles/kg (dry)", "t": mdy(date), "n": f"{rs[0]['Lake']} lakebed",
            "s": ds, "r": ref, "sh": pct({k: sum(num(r[c]) or 0 for r in rs) for k, c in cols.items()}),
            "f": {"Sample": fid, "USGS site": sid, "Dry weight": f"{rs[0]['Dry Weight (g)']} g",
                  "Particles counted": int(sum(num(r["Count Total"]) or 0 for r in rs)), "Size range": "0.355 mm and larger"},
        })


def build_usgs_mn_lakes():
    ds, ref, files = usgs_dataset("6835f288d4be024d4d218c8b", "USGS · Minnesota inland lakes 2023", "Minnesota, USA")
    sites = {r["FieldID"]: r for r in read_csv(fetch(files["Table_2_Site_Information.csv"], "usgs_mn_sites.csv"))}
    conc = read_csv(fetch(files["Table_3_Concentrations.csv"], "usgs_mn_conc.csv"))
    parts = read_csv(fetch(files["Table_4_Individual_Particles.csv"], "usgs_mn_parts.csv"))
    poly, shape, colors = defaultdict(lambda: defaultdict(float)), defaultdict(lambda: defaultdict(float)), defaultdict(lambda: defaultdict(float))
    for p in parts:
        poly[p["FieldID"]][p["Polymer_Composition"]] += 1
        shape[p["FieldID"]][shape_name(p["Visual_Morphology"])] += 1
        colors[p["FieldID"]][p["Color"]] += 1
    per = defaultdict(float)
    count = defaultdict(float)
    for r in conc:
        per[r["FieldID"]] += num(r["Concentration_Microplastic_per_Liter"]) or 0
        count[r["FieldID"]] += num(r["Total_Microplastic_Count_Filter_Corrected"]) or 0
    for fid, v in per.items():
        s = sites.get(fid)
        if not s:
            continue
        add({
            "id": f"usgsmn-{fid}", "e": "lake", "k": "gov", "lat": num(s["Latitude"]), "lon": num(s["Longitude"]),
            "v": v * 1000, "u": "particles/m³", "t": ymd(s["Sample_Collection_Date"]),
            "n": f"{s['Sample_Location_Name']} Lake, {s['County']} County, MN", "s": ds, "r": ref,
            "p": pct(poly[fid]), "sh": pct(shape[fid]), "col": pct(colors[fid]),
            "f": {"Lake area": f"{s['Lake_Area_square_kilometers']} km²", "Mean depth": f"{s['Mean_depth_meters']} m",
                  "Watershed population": s["Watershed_Total_Population"], "Size range": "106 µm and larger (two sieve fractions)",
                  "Particles counted": int(count[fid]), "Polymer identification": "FTIR spectroscopy (particle by particle)"},
        })


def build_usgs_stcroix():
    ds, ref, files = usgs_dataset("58e7d00ae4b09da6799c0f8a", "USGS · St. Croix & Mississippi rivers 2015", "Minnesota & Wisconsin, USA")
    rows = read_csv(fetch(files["SACN_MISS_Microplastics_2015.csv"], "usgs_sacn.csv"))
    cols = {"Fragment": "Fragments concentration", "Pellet/bead": "Pellets and beads concentration",
            "Fiber/line": "Fibers and lines concentration", "Film": "Films concentration", "Foam": "Foams concentration"}
    for i, r in enumerate(rows):
        if r["Size fraction of Particles"] != "all sizes total" or r["Sample type"] not in ("water", "sediment"):
            continue
        water = r["Sample type"] == "water"
        add({
            "id": f"usgssacn-{i}", "e": "river" if water else "riversed", "k": "gov",
            "lat": num(r["Latitude"]), "lon": num(r["Longitude"]), "v": num(r["Total plastics concentration"]),
            "u": "particles/m³" if water else "particles/L (wet sediment)", "t": "2015", "n": r["Site"],
            "s": ds, "r": ref, "sh": pct({k: num(r[c]) for k, c in cols.items()}),
            "f": {"Sample number": r["Sample number"], "Size range": "0.333 mm and larger"},
        })


def build_usgs_groundwater():
    ds, ref, files = usgs_dataset("6a0ddd9fb66b016aadaa781b", "USGS · Missouri River alluvial aquifer 2025", "Missouri, USA")
    polys = ["PA", "PVC", "PO", "PU", "PMMA", "POM", "PTFE", "PET", "PC", "PS", "PLA", "PP", "PE", "ABS", "Rubber"]
    bins = [("20–50 µm", "MP_count_20_50um"), ("50–100 µm", "MP_count_50_100um"), ("100–150 µm", "MP_count_100_150um"),
            ("150–200 µm", "MP_count_150_200um"), ("200–250 µm", "MP_count_200_250um"), ("250–300 µm", "MP_count_250_300um"),
            ("300–350 µm", "MP_count_300_350um"), ("350–400 µm", "MP_count_350_400um"), ("400–450 µm", "MP_count_400_450um"),
            (">450 µm", "MP_count_gt_450um")]
    for fname in ("Independence_Microplastics_summary_data.csv", "McBaineBottoms_Microplastics_summary_data.csv"):
        for r in read_csv(fetch(files[fname], f"usgs_{fname}")):
            if r["Sample_type"] != "Environmental":
                continue
            site = r["Site_name"]
            surface = "OUTFLOW" in site
            count = num(r["MP_total_count"])
            if "COMPOSITE" in site:
                label = "Independence municipal well field (composite), MO"
            else:
                label = re.sub(r"\bMw\b", "well", site.title()).replace("Stp", "sewage plant").replace("Usgs", "USGS well") + ", MO"
            add({
                "id": f"usgsgw-{r['Site_id']}-{r['Collection_date']}", "e": "river" if surface else "ground", "k": "gov",
                "lat": num(r["Latitude"]), "lon": num(r["Longitude"]),
                "v": count * 1000 if surface else count, "u": "particles/m³" if surface else "particles/L",
                "t": ymd(r["Collection_date"]), "n": label,
                "s": ds, "r": ref, "p": pct({p: num(r[f"MP_{p}_count"]) for p in polys}),
                "sz": pct({b: num(r[c]) for b, c in bins}),
                "f": {"Water source": "Outflow canal (surface water)" if surface else ("Municipal supply wells (composite, before treatment)" if "COMPOSITE" in site else "Alluvial aquifer monitoring well"),
                      "USGS site": r["Site_id"], "Sample volume": "1 L", "Particles counted": int(count), "Size range": "20 µm and larger",
                      "Non-plastic particles found": r["Other_total_count"], "Polymer identification": "Laser direct infrared imaging (LDIR)"},
            })


# ------------------------------------------------- Turkish rivers (Zenodo)

def build_turkey():
    print("Turkish river mouths …")
    path = fetch(ZENODO.format(rec=25364583, name="Gedik_et_al_riverine_microplastics_dataset.xlsx"), "turkey.xlsx")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    def sheet(name, skip=0):
        rows = [r for r in wb[name].iter_rows(values_only=True) if any(c is not None for c in r)][skip:]
        return [dict(zip(rows[0], r)) for r in rows[1:]]

    stations = {r["ID"]: r for r in sheet("Stations_Gauges")}
    conc = sheet("MP_Concentrations", skip=1)
    comp = {}
    for kind in ("Polymer", "Shape", "Color"):
        for r in sheet(kind):
            comp[(kind, r["Season"], r["Basin"])] = {k.replace(" (%)", ""): v for k, v in r.items() if k not in ("Season", "Basin") and num(v)}
    ds = dataset(id="turkey", name="Riverine microplastics in 10 Turkish Aegean and Mediterranean drainage basins (2025)",
                 short="Gedik et al. 2026 (Zenodo)", org="Recep Tayyip Erdoğan University and partners", kind="sci",
                 url="https://doi.org/10.5281/zenodo.25364583", doi="https://doi.org/10.5281/zenodo.25364583",
                 license="CC BY 4.0", region="Türkiye", updated="2026-12-18")
    ref = REFS.add("Gedik, K., Akdemir, T., İşseven, N., Eryaşar, A.R., Terzi, Y., Gündoğdu, S., Öztürk, R.Ç., Mutlu, T., and Dalgıç, G. (2026). "
                   "Riverine microplastic concentrations and characterization in 10 Turkish Aegean and Mediterranean drainage basins. iScience.",
                   "10.5281/zenodo.25364583")
    for r in conc:
        st = stations.get(r["ID"])
        if not st:
            continue
        for season, col, sd, date in (("Winter", "Winter (Feb 2025) mean (MP m^-3)", "Winter SD (MP m^-3)", "2025-02"),
                                      ("Summer", "Summer (Jul 2025) mean (MP m^-3)", "Summer SD (MP m^-3)", "2025-07")):
            basin = st["Basin"]
            add({
                "id": f"tr-{r['ID']}-{season}", "e": "river", "k": "sci",
                "lat": st["Station latitude (°N)"], "lon": st["Station longitude (°E)"], "v": num(r[col]),
                "u": "particles/m³", "t": date, "n": f"{st['River (sampling station)']} river mouth, Türkiye", "s": ds, "r": ref, "lo": 200,
                "p": comp.get(("Polymer", season, basin)), "sh": comp.get(("Shape", season, basin)), "col": comp.get(("Color", season, basin)),
                "f": {"Season": season, "Standard deviation": f"± {r[sd]} particles/m³", "Drainage basin": basin,
                      "Flows into": st["Receiving sea"], "Sampling method": "Three replicate 200 µm plankton nets",
                      "Size range": "200 µm and larger",
                      "Composition shown": f"Basin average, {season.lower()} 2025"},
            })


# ------------------------------------- Lower Hudson River (Mendeley Data)

HUDSON_SITES = {
    "C1": ("Downtown channel", "Channel"), "NS1": ("Downtown near-shore", "Near-shore"),
    "C2": ("Midtown channel", "Channel"), "NS2": ("Midtown near-shore", "Near-shore"),
}


def hudson_position(text):
    t = str(text or "").upper()
    how = "CTD probe" if "CTD" in t else "Google Maps" if "GOOGLE" in t else "Phone GPS" if "GPS" in t else None
    if not how:
        return None
    return how + (", start of tow" if "START" in t else ", end of tow" if "END" in t else "")


def build_hudson():
    print("Lower Hudson River (Hudson River Park & Brooklyn College) …")
    # Mendeley Data refuses scripted downloads, so the four CC BY 4.0 spreadsheets and the
    # dataset record are kept in sources/hudson/ as downloaded from doi.org/10.17632/32j6z6rcc2.1.
    folder = Path(__file__).resolve().parent.parent / "sources" / "hudson"
    meta = json.loads((folder / "mendeley_record.json").read_text(encoding="utf-8"))
    ds = dataset(id="hudson", name="Microplastics in the Lower Hudson River Estuary, 2016–2019",
                 short="Hudson River Park & Brooklyn College (Mendeley Data)",
                 org="Hudson River Park Trust and Brooklyn College (CUNY)", kind="sci",
                 url="https://doi.org/10.17632/32j6z6rcc2.1", doi="https://doi.org/10.1016/j.marpolbul.2020.111702",
                 license="CC BY 4.0", region="Hudson River Park waters, Chambers St to 59th St, Manhattan",
                 updated=meta["publish_date"][:10], rid="hudson", rlabel="Lower Hudson River, NYC", one=True,
                 note="Related work: Lamont-Doherty Earth Observatory scientists sampled water and sediment from "
                      "Riverkeeper’s patrol boat at seven New York City stops in July 2017 and found plastics at all of them. "
                      "That pilot published no counts or sample locations, so it can’t be mapped.",
                 menuNote="Lamont-Doherty and Riverkeeper's 2017 NYC sampling published no counts, so it isn't shown.",
                 noteUrl="https://www.riverkeeper.org/news-and-events/news-and-updates/scientists-sample-hudson-river-nyc-waterways-study-microplastics-microbeads")
    ref = REFS.add("Polanco, H., Hayes, S., Roble, C., Krupitsky, M., and Branco, B. (2020). The presence and significance of "
                   "microplastics in surface water in the Lower Hudson River Estuary 2016–2019: A research note. "
                   "Marine Pollution Bulletin 161, 111702.", "10.1016/j.marpolbul.2020.111702")
    for f in sorted(meta["files"], key=lambda f: f["filename"]):
        year = int(re.search(r"20\d\d", f["filename"]).group())
        path = folder / f["filename"]
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        rows = [r for r in ws.iter_rows(values_only=True)]
        head = [str(h or "").strip() for h in rows[0]]
        for i, row in enumerate(rows[1:]):
            r = dict(zip(head, row))
            site = HUDSON_SITES.get(str(r.get("Sample Name") or "").strip())
            when = r.get("Date")
            if not site or not hasattr(when, "year"):
                continue
            lon = num(re.sub(r"[^0-9.\-]", "", str(r.get("Longitude"))))
            day = when.date()
            fixed = None
            if day.year != year:
                fixed = day.isoformat()
                day = day.replace(year=year)
            note = str(r.get("Notes") or r.get("Notes:") or "").strip()
            borrowed = year == 2016 and day.month in (8, 9)
            add({
                "id": f"hudson-{year}-{i}", "e": "river", "k": "sci", "lat": num(r.get("Latitude")), "lon": lon,
                "v": num(r.get("Concentration (microplastics/ km ²)")), "u": "particles/km²", "t": day.isoformat(),
                "n": f"Hudson River, {site[0]}, Manhattan", "s": ds, "r": ref,
                "f": {
                    "Site": f"{r['Sample Name']} ({site[1].lower()} station)",
                    "Sampling method": "Surface net tow; particles counted by stereo microscope following NOAA methods",
                    "Mesh size": "Not reported in the data release",
                    "Position recorded by": hudson_position(r.get("Coord_Type") or r.get("Coordinate Type")),
                    "Position note": "Coordinates from an earlier sampling at this site" if borrowed else None,
                    "Date note": f"Recorded as {fixed} in the {year} data file" if fixed else None,
                    "Field note": note if note and not borrowed and not note.startswith("October") and len(note) < 160 else None,
                },
            })
    hudson = [r for r in RECORDS if r["id"].startswith("hudson-")]
    for code in HUDSON_SITES:
        site = [r for r in hudson if r["f"]["Site"].startswith(code + " ")]
        lat = sorted(r["lat"] for r in site)[len(site) // 2]
        lon = sorted(r["lon"] for r in site)[len(site) // 2]
        for r in site:
            km = math.hypot((r["lat"] - lat) * 111.2, (r["lon"] - lon) * 111.2 * math.cos(math.radians(lat)))
            if km > 1.5:
                r["f"]["Position note"] = f"Recorded position is {km:.1f} km from this station’s other samples, as given in the data file"


# ----------------------------------------------- geography (Natural Earth)

def ring_contains(ring, x, y):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


class Polys:
    """Point-in-polygon lookup over a GeoJSON layer with bounding-box prefilter."""

    def __init__(self, gj, label):
        self.items = []
        for f in gj["features"]:
            g = f["geometry"]
            if not g:
                continue
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for p in polys:
                xs = [c[0] for c in p[0]]
                ys = [c[1] for c in p[0]]
                self.items.append(((min(xs), min(ys), max(xs), max(ys)), p, label(f["properties"])))

    def find(self, x, y):
        for (x0, y0, x1, y1), p, name in self.items:
            if x0 <= x <= x1 and y0 <= y <= y1 and ring_contains(p[0], x, y) and not any(ring_contains(h, x, y) for h in p[1:]):
                return name
        return None


class Geo:
    def __init__(self):
        countries = fetch_json(NE.format(name="ne_50m_admin_0_countries"), "ne_50m_admin_0_countries.geojson")
        lakes = fetch_json(NE.format(name="ne_10m_lakes"), "ne_10m_lakes.geojson")
        self.c = Polys(countries, lambda p: p.get("NAME") or p.get("NAME_EN"))
        self.l = Polys(lakes, lambda p: p.get("name_en") or p.get("name"))

    def country(self, x, y):
        return self.c.find(x, y)

    def lake(self, x, y):
        name = self.l.find(x, y)
        # Natural Earth often gives bare names ("Erie"); add "Lake" unless the name already says what it is.
        if name and not re.search(r"lake|lago|lac\b|loch|reservoir|res\.|pond|sea|see\b|meer|nuur|köl|göl|ozero|vodokhranilishche|hu\b|tso\b|co\b",
                                  name, re.I):
            name = f"Lake {name}"
        return name


def simplify(coords, digits):
    """Round coordinates and drop consecutive duplicates (keeps rings closed)."""
    if coords and isinstance(coords[0], (int, float)):
        return [round(coords[0], digits), round(coords[1], digits)]
    out = []
    for c in coords:
        s = simplify(c, digits)
        if not out or s != out[-1] or not isinstance(s[0], (int, float)):
            out.append(s)
    return out


def build_basemap():
    print("Natural Earth basemap …")
    layers = {
        "land": ("ne_50m_land", []),
        "borders": ("ne_50m_admin_0_boundary_lines_land", []),
        "states": ("ne_50m_admin_1_states_provinces_lines", []),
        "lakes": ("ne_50m_lakes", ["name"]),
        "rivers": ("ne_50m_rivers_lake_centerlines", ["name", "scalerank"]),
    }
    out = {}
    for key, (name, props) in layers.items():
        gj = fetch_json(NE.format(name=name), f"{name}.geojson")
        feats = []
        for f in gj["features"]:
            if not f["geometry"]:
                continue
            feats.append({"type": "Feature", "properties": {p: f["properties"].get(p) for p in props},
                          "geometry": {"type": f["geometry"]["type"], "coordinates": simplify(f["geometry"]["coordinates"], 2)}})
        out[key] = {"type": "FeatureCollection", "features": feats}
    places = fetch_json(NE.format(name="ne_50m_populated_places_simple"), "ne_50m_populated_places_simple.geojson")
    out["cities"] = sorted(
        ([p["properties"]["name"], round(p["properties"]["latitude"], 3), round(p["properties"]["longitude"], 3), p["properties"]["scalerank"]]
         for p in places["features"]), key=lambda c: c[3])
    (OUT / "basemap.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ output

def write():
    """Ranking and environment labels live in app.js, so NOAA's live records
    and these files are classed together in the browser."""
    OUT.mkdir(exist_ok=True)
    with open(OUT / "samples.json", "w", encoding="utf-8") as fh:
        fh.write("[\n")
        fh.write(",\n".join(json.dumps(r, separators=(",", ":"), ensure_ascii=False) for r in RECORDS))
        fh.write("\n]\n")
    meta = {
        "built": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"),
        "datasets": DATASETS,
        "refs": REFS.items,
    }
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    counts = defaultdict(int)
    for r in RECORDS:
        counts[r["e"]] += 1
    print(f"Wrote {len(RECORDS)} samples:", dict(counts))


def main():
    OUT.mkdir(exist_ok=True)
    geo = Geo()
    noaa_snapshot()
    build_lakes(geo)
    build_soil()
    print("USGS data releases …")
    for fn in (build_usgs_gl_tributaries, build_usgs_delaware, build_usgs_galveston, build_usgs_ne_streams,
               build_usgs_alplaus, build_usgs_milwaukee, build_usgs_lake_sediment, build_usgs_mn_lakes,
               build_usgs_stcroix, build_usgs_groundwater):
        before = len(RECORDS)
        try:
            fn()
        except Exception as e:  # one broken source should not sink the build
            print(f"  ! {fn.__name__} failed: {e}")
        print(f"  {fn.__name__[6:]}: {len(RECORDS) - before}")
    build_turkey()
    build_hudson()
    RECORDS[:] = [r for r in RECORDS if r["v"] is not None]
    write()
    build_basemap()


if __name__ == "__main__":
    main()
