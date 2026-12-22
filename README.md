# Microplastics Map

An interactive Leaflet map of measured microplastic levels in oceans, beaches, lakes, rivers, sediments, soils and groundwater. Design inspired by [AQmap](https://aqmap.ca)

**Open the map: <https://berkcoder.github.io/microplastics-map/>**

## Run it locally

To work on the map on your own computer, serve the folder instead of opening the file directly (the page loads its data with `fetch`):

```bash
cd microplastics-map
python3 -m http.server 8765
```

Then open <http://localhost:8765>.

## Where the data comes from

| Environment | Source | How it is loaded |
| --- | --- | --- |
| Ocean water, ocean sediment, beaches, beach nurdles | [NOAA NCEI Global Marine Microplastics Database](https://www.ncei.noaa.gov/products/microplastics) (29,000+ records) | **Live** from NOAA's ArcGIS REST API each time the page opens |
| Lakes | [Global lake surface-water synthesis](https://doi.org/10.5281/zenodo.24837452), 87 studies (Zenodo, CC BY 4.0) | Converted once into `data/samples.json` |
| Soil | [A global dataset of soil microplastics 2005–2026](https://doi.org/10.5281/zenodo.20806151) (Zenodo, CC BY 4.0) | Converted once |
| Rivers, lake and river sediment, groundwater | 10 U.S. Geological Survey data releases on [ScienceBase](https://www.sciencebase.gov) (public domain) | Converted once |
| Rivers (Türkiye) | [Gedik et al. 2026](https://doi.org/10.5281/zenodo.25364583) (Zenodo, CC BY 4.0) | Converted once |
| Lower Hudson River, NYC (regional layer) | Hudson River Park and Brooklyn College survey, 2016–2019: [data on Mendeley Data](https://doi.org/10.17632/32j6z6rcc2.1) (CC BY 4.0) for [Polanco et al. 2020](https://doi.org/10.1016/j.marpolbul.2020.111702) | Converted once from the copies in `sources/hudson/` |
| Base map | [Natural Earth](https://www.naturalearthdata.com) land, borders, lakes, rivers, cities (public domain) | Converted once into `data/basemap.json` |

Only NOAA offers a query API. The research and USGS datasets are published files, so `scripts/build_data.py` downloads them through the Zenodo and ScienceBase APIs and converts them into one format.

If the page can't reach NOAA's API (for example on a host that blocks outside requests), it falls back to `data/noaa_snapshot.json`, and the Data sources panel says so.

## Refresh the converted data

```bash
cd microplastics-map
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_data.py
```

Downloads are cached in `.cache/`. Delete that folder to fetch everything again. The NOAA snapshot is always refreshed.

## Regional layer: Lower Hudson River

The Layers menu (top right) has a **Regional studies** section. It turns on or off the Hudson River Park and Brooklyn College survey and zooms to it. The survey took 68 surface net tows between 2016 and 2019 at four stations off Manhattan: a channel and a near-shore station downtown and in midtown, between Chambers and 59th Streets. Concentrations are in particles per km² of water surface.

- **Corrected dates:** seven samples carry a year in the data file that doesn't match their file (for example 2019-10-10 in the 2018 file). They are dated to their file's year, and the popup shows the date as recorded.
- **Outlying position:** one sample (C1, June 12, 2019) has coordinates 3.5 km from its station's other samples. It is mapped where the file puts it, with a note in its popup.
- **Not rescaled:** the data release doesn't give the net's mesh size. These are the only river samples in particles/km², and they all come from one study using one method, so they are ranked among themselves as measured.

Lamont-Doherty Earth Observatory scientists also sampled water and sediment from Riverkeeper's patrol boat at seven New York City stops in July 2017 ([Riverkeeper's post](https://www.riverkeeper.org/news-and-events/news-and-updates/scientists-sample-hudson-river-nyc-waterways-study-microplastics-microbeads)). They found plastics at every stop, but published no counts or sample locations, so that pilot isn't on the map. The regional layer and the Data sources panel note it.

## Reading the map

- **Color** ranks a sample against other samples from the same environment and unit, in five equal groups (Very low to Very high), after rescaling every count to one particle-size range (see below). Light gray means none were detected; dark gray means the study didn't report its size range, so it isn't ranked. Units differ too much across environments for one absolute scale.
- **Shape**: diamond = government monitoring (USGS), circle = peer-reviewed research, square = citizen science.
- **Number** inside a marker (from zoom level 5) is the concentration rescaled to 20–5000 µm; the popup shows it next to the measured value. Click for the unit, polymer types, particle shapes, colors and sizes, sampling method, mesh size, and links to the study and dataset.

### Size alignment

Finer nets and filters catch more particles, so raw counts from a 0.45 µm filter and a 333 µm net can't be ranked together. The map rescales each count to the 20–5000 µm range with the correction factor of [Koelmans et al. (2020)](https://doi.org/10.1021/acs.est.0c02982), which assumes particle sizes follow a power law with slope α:

CF = (5000^(1−α) − 20^(1−α)) / (hi^(1−α) − lo^(1−α))

Here lo and hi are the smallest and largest particle sizes the study measured, in µm.

| Environment | α | Source |
|---|---|---|
| Ocean surface water | 2.07 | Kooi et al. 2021, marine surface water |
| Lake and river water | 2.64 | Kooi et al. 2021, freshwater surface water |
| Ocean sediment, beaches | 2.57 | Kooi et al. 2021, marine sediment |
| Lake and river sediment | 3.25 | Kooi et al. 2021, freshwater sediment |
| Groundwater | 2.68 | Kooi et al. 2021, average across water and sediment |
| Soil | 1.44 | Slope the global soil dataset's authors used for their own 20–5000 µm harmonization |

[Kooi et al. 2021](https://doi.org/10.1016/j.watres.2021.117429) is the source of the compartment slopes. Further rules:

- **Lower limit:** the reported mesh or filter size. Limits below 20 µm are raised to 20 µm, the usual detection limit for identifying particles.
- **Upper limit:** 5000 µm when the study reports none.
- **Nurdle Patrol counts:** all use the same 10-minute search, so they are compared as measured.
- **Missing size range:** samples without one aren't ranked.

The choice of target range doesn't change the ranking, only the displayed estimates. Turn rescaling off in Filters to rank the measured counts instead.

## Visitor numbers

The site counts visits with [GoatCounter](https://www.goatcounter.com). It sets no cookies, stores no IP addresses, and is free for sites of this size. Once set up, a badge in the bottom-left corner reads "Used by X visitors in Y countries". The numbers are refreshed once a day.

The GoatCounter API needs a secret token, so the page never calls it. Instead, `.github/workflows/pages.yml` deploys the site on every push and once a day. Each deploy runs `scripts/visitor_stats.py`, which fetches the totals with the token and writes `data/visitors.json`. The page reads that file. Nothing is committed back to the repository. If the API can't be reached, the deploy keeps the numbers from the live site.

Setup, done once:

1. Create a free account at [goatcounter.com](https://www.goatcounter.com/signup). Pick a site code, such as `microplastics-map`; your dashboard is then at `https://CODE.goatcounter.com`.
2. Put the code in `index.html`: `<meta name="goatcounter" content="CODE">`. Until it's set, nothing is tracked and the badge stays hidden.
3. In GoatCounter, open your username menu → **API**, and create a key that can read statistics.
4. On GitHub, open the repository's **Settings → Secrets and variables → Actions** and add a repository secret named `GOATCOUNTER_TOKEN` with that key.
5. Under **Settings → Pages → Build and deployment**, set **Source** to **GitHub Actions**.
6. Push. Visits from `localhost` aren't counted.

## Files

- `index.html`, `style.css`, `app.js`: the map (Leaflet 1.9.4 from cdnjs)
- `data/samples.json`: converted lake, river, sediment, soil and groundwater samples, one per line
- `data/meta.json`: dataset descriptions and references
- `data/noaa_snapshot.json`: fallback copy of the NOAA layer
- `data/basemap.json`: Natural Earth layers
- `scripts/build_data.py`: builds everything in `data/`
- `scripts/visitor_stats.py` and `.github/workflows/pages.yml`: daily deploy with fresh visitor numbers
- `sources/hudson/`: the Hudson River Park data files as published on Mendeley Data, kept here because Mendeley refuses scripted downloads

## License

The code (`index.html`, `style.css`, `app.js`, `scripts/`) is released under the [MIT License](LICENSE).

The files in `data/` are converted from other sources and keep those sources' licenses:

- NOAA NCEI marine database: CC0 1.0 (public domain)
- USGS data releases and Natural Earth: public domain
- Global lake synthesis, global soil dataset, Gedik et al. 2026 river data and the Hudson River Park survey (including the files in `sources/hudson/`): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Reuse requires crediting the original authors. Their citations are listed above and in each sample's popup.
