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

## Files

- `index.html`, `style.css`, `app.js`: the map (Leaflet 1.9.4 from cdnjs)
- `data/samples.json`: converted lake, river, sediment, soil and groundwater samples, one per line
- `data/meta.json`: dataset descriptions and references
- `data/noaa_snapshot.json`: fallback copy of the NOAA layer
- `data/basemap.json`: Natural Earth layers
- `scripts/build_data.py`: builds everything in `data/`

## License

The code (`index.html`, `style.css`, `app.js`, `scripts/`) is released under the [MIT License](LICENSE).

The files in `data/` are converted from other sources and keep those sources' licenses:

- NOAA NCEI marine database: CC0 1.0 (public domain)
- USGS data releases and Natural Earth: public domain
- Global lake synthesis, global soil dataset and Gedik et al. 2026 river data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Reuse requires crediting the original authors. Their citations are listed above and in each sample's popup.
