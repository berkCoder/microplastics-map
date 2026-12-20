# Microplastics Map

An interactive Leaflet map of measured microplastic levels in oceans, beaches, lakes, rivers, sediments, soils and groundwater. Its design follows [AQmap](https://aqmap.ca): a dark map, numbered markers colored by level, marker shapes by source type, and a detail popup for every sample.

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

If the page can't reach NOAA's API (for example on a host that blocks outside requests), it falls back to `data/noaa_snapshot.json`, and the status box in the bottom-left corner says so.

## Refresh the converted data

```bash
cd microplastics-map
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/build_data.py
```

Downloads are cached in `.cache/`. Delete that folder to fetch everything again. The NOAA snapshot is always refreshed.

## Reading the map

- **Color** ranks a sample against other samples from the same environment and unit, in five equal groups (Very low to Very high). Gray means none were detected. Units and methods differ too much across environments for one absolute scale.
- **Shape**: diamond = government monitoring (USGS), circle = peer-reviewed research, square = citizen science.
- **Number** inside a marker (from zoom level 5) is the measured concentration. Click for the unit, polymer types, particle shapes, colors and sizes, sampling method, mesh size, and links to the study and dataset.
- Compare samples with care: a study filtering down to 20 µm finds far more particles than a 333 µm net tow.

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
