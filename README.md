<div align="center">

<img src="infra/api/static/favicon-192.png" width="96" alt="Right whale logo">

# North Atlantic Right Whale Exposure Explorer

**Where endangered right whales overlap ship traffic, fishing gear, and wind leases, month by month.**

[**Open the live map**](https://rightwhale.conklingeospatial.com) · [Sample area report](https://rightwhale.conklingeospatial.com/report?area=sma:cape-cod-bay) · [Get the data](#use-the-data) · [Methods](Documents/METHODS.md)

<img src="Documents/images/right_whale_mother_calf_noaa.jpg" alt="Drone photo of a North Atlantic right whale and her calf side by side at the surface of clear green water">

<sub>Black Heart (#3540) and her calf off Florida, January 29, 2025. Photo: NOAA Fisheries/Heather Foley, NOAA Permit 27066 (<a href="https://www.fisheries.noaa.gov/gallery/large-whale-research-photos">source</a>), cropped.</sub>

![PostGIS](https://img.shields.io/badge/PostGIS-336791?logo=postgresql&logoColor=white)
![QGIS](https://img.shields.io/badge/QGIS-589632?logo=qgis&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![MapLibre](https://img.shields.io/badge/MapLibre_GL-396CB2?logo=maplibre&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

<a href="https://rightwhale.conklingeospatial.com"><img src="Documents/images/explorer_map.jpg" alt="The dashboard: April right whale density around Cape Cod, with sightings colored by month, speed zones, critical habitat, wind leases, and shipping lanes"></a>

</div>

About 382 North Atlantic right whales were left in 2025 ([North Atlantic Right Whale Consortium](https://www.narwc.org) report card, November 2026). Vessel strikes and entanglement in fishing gear are two of the main threats to them. This project maps where and when the whales overlap those pressures, on a 5 km grid along the U.S. East Coast and into Canadian waters.

It covers the whole path from raw data to public map: a scripted GIS pipeline, a PostGIS database, cloud-native open data, and an interactive website.

> [!NOTE]
> This is an independent analysis by [Conklin Geospatial](https://conklingeospatial.com). It is not a regulatory product and not for navigation. Risk values are relative indices for comparing places and months, not strike probabilities.

## The year in twelve maps

<img src="Documents/images/whale_density_by_month.gif" alt="Animated map of modeled right whale density from January to December: high around Cape Cod and south of New England in winter and spring, then much lower there in summer and fall">

Modeled whale density, 2010–2019 average (Duke University model, v12.2). Blue outlines are U.S. seasonal speed zones, which fade in the months they are not active. The model covers the waters off Nova Scotia only in August and September, so whales that move into Canada are mostly not shown.

## What the analysis shows

| Finding | Detail |
|---|---|
| **Cape Cod Bay matters most in April** | Its seasonal speed zone holds about 15% of all modeled whales that month, and 27% of the modeled strike risk. |
| **Most risk falls outside active speed zones** | Only 27% of the year's speed-weighted strike risk in the U.S. model area falls inside a mandatory seasonal zone while it is active. |
| **Moving a shipping lane helped** | Relative risk per 1,000 km² is about 35% lower along today's Boston shipping lane than along the route used before 2007 (257 to 166). |
| **Deep Gulf of Maine water has cooled again** | From 9.6 °C in 2023 to 7.3 °C in 2026 (water years, GLORYS12 ocean model); bottom sensors on fishing gear also show the cooling. |

The assumptions and limits behind these numbers are in [METHODS.md](Documents/METHODS.md).

<img src="Documents/images/figure5_speed_zones.jpg" alt="Two maps: strike risk outside active U.S. speed zones along the East Coast, and Canada's 2026 Gulf of St. Lawrence speed zones with right whale sightings">

## What you can do on the map

<table>
<tr>
<td width="62%"><img src="Documents/images/explorer_area_results.jpg" alt="Results for the Cape Cod Bay speed zone beside the map"></td>
<td width="38%"><img src="Documents/images/explorer_report.jpg" alt="Printable report for the Cape Cod Bay speed zone"></td>
</tr>
<tr>
<td><b>Analyze any area.</b> Pick one of 98 ready-made areas or draw your own. Results cover whales with uncertainty, relative risk, vessel speeds, fishing gear, sightings, and ocean temperature.</td>
<td><b>Take it with you.</b> Print a report, or download the results with the map data clipped to your area.</td>
</tr>
</table>

- **Play the months** to watch whales, traffic, and risk move through the year.
- **See the Slow Zones in effect now**, read from NOAA's current list and refreshed through the day.
- **Compare scenarios** by changing the weights for vessels, gear, and wind leases.
- **Use it on a phone.** The panel becomes a sheet at the bottom of the screen.

## How it works

```mermaid
flowchart LR
    A["Public data<br>Duke, NOAA, BOEM, DFO,<br>OBIS, GEBCO, Copernicus"] --> B["Scripted pipeline<br>QGIS, GDAL, Python"]
    B --> C[("PostGIS<br>34 million grid values")]
    B --> D["Cloud-native files<br>COG, PMTiles,<br>GeoParquet, STAC"]
    C --> E["Martin<br>vector tiles"]
    C --> F["FastAPI<br>area analysis"]
    D --> G["TiTiler<br>raster tiles"]
    D --> H
    E --> H["Caddy"]
    F --> H
    G --> H
    H --> I["MapLibre dashboard,<br>reports, downloads"]
```

- **Reproducible:** every processing step is a script, and data versions are set in one file. A verification mode reruns the pipeline and compares it with the saved results; the latest full run passed 1,217 checks with no failed checks.
- **Tested:** automated checks cover the area calculations and the API, partly against independent GDAL and SQL results.
- **Hardened:** read-only database access, strict browser security rules, rate limits, and pinned container images.
- **Affordable:** it runs in Docker on one small Arm server.

## Use the data

No sign-up is needed. Browse the [STAC catalog](https://rightwhale.conklingeospatial.com/stac/catalog.json), or read the files in place:

```python
import duckdb

v = "ais2025_duke12.2_glorys2026-09_obis2026-12-04"
areas = f"https://rightwhale.conklingeospatial.com/parquet/{v}/areas_{v}.parquet"

# the ready-made areas with the highest relative strike risk
duckdb.sql(f"""
    SELECT name, round(risk_annual_per_1000km2) AS risk
    FROM '{areas}'
    WHERE risk_annual_per_1000km2 IS NOT NULL AND kind <> 'all'
    ORDER BY risk DESC LIMIT 5
""").show()
```

```python
import rasterio

v = "ais2025_duke12.2_glorys2026-09_obis2026-12-04"
url = f"https://rightwhale.conklingeospatial.com/cogs/{v}/duke/duke_density_2010_2019_month04.tif"
with rasterio.open(url) as src:
    april = src.read(1, masked=True)   # whales per 100 km², 5 km cells
```

## Explore the repository

| Folder | What is in it |
|---|---|
| [`Scripts/pipeline/`](Scripts/pipeline) | The processing steps, from downloads to published files |
| [`Scripts/tests/`](Scripts/tests) | Checks for the analysis engine, the API, and the live data feed |
| [`infra/`](infra) | The Docker stack: API, web page, tile servers, and deployment |
| [`sql/`](sql) | Database schema, views, and tile functions |
| [`RightWhaleMap/`](RightWhaleMap) | QGIS project, styles, and print layouts |
| [`Documents/`](Documents) | Methods, data sources, design notes, and work logs |

Good places to start: [methods and limits](Documents/METHODS.md), [area analysis](Documents/AREA_ANALYSIS.md), [dashboard design](Documents/DASHBOARD.md), [database](Documents/DATABASE.md), [species distribution model](Documents/SDM.md), and the [technical guide](Documents/README.md) to running the pipeline. The data itself is too large for GitHub, so the repository holds the code and the website serves the data.

<img src="Documents/images/figure1_habitat.jpg" alt="Map of right whale critical habitat in the U.S. and Canada, Canada's 2025 important habitat, and sightings colored by month">

## Credits and licenses

Built on public data from the Duke University Marine Geospatial Ecology Lab, NOAA, BOEM, Fisheries and Oceans Canada, Transport Canada, OBIS and its data providers, iNaturalist observers, GEBCO, the Copernicus Marine Service, and Natural Earth. Every source, with its license and required credit, is listed in [DATA_SOURCES.md](Documents/DATA_SOURCES.md) and on the map's [About tab](https://rightwhale.conklingeospatial.com/?tab=about).

- **Code:** [MIT License](LICENSE). It covers the code in `Scripts/`, `infra/`, and `sql/`. It does not cover the data, the map fonts (Noto Sans and Open Sans, under their own open licenses), the logo, or the photo.
- **Derived data:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Please credit "North Atlantic Right Whale Exposure Explorer, Conklin Geospatial".
- **Habitat suitability (SDM) layers:** [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
- **Sightings and source data:** each keeps its own license.
- **Whale photo:** NOAA Fisheries/Heather Foley. NOAA images are not subject to copyright in the United States.

---

<div align="center">

Made by [Stephen Conklin](https://github.com/stephenconklin) · [Conklin Geospatial](https://conklingeospatial.com)

</div>
