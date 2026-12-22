# Projected INSIGHTS Lab

A standalone transport-infrastructure inspection and evidence-triage demonstrator. No employer data or code, no private digital-twin engine. This lab uses the June 2025 USDOT ARPA-I INSIGHTS open dataset maintained by MIT Lincoln Laboratory, CC BY 4.0. [Data registry](https://registry.opendata.aws/arpa-i-insights/) · [Technical documentation and class maps](https://github.com/VolpeUSDOT/ARPA-I_INSIGHTS_Documentation) · [Dataset paper](https://arxiv.org/abs/2612.17098).

## Before the failure: incident case studies

- Salt Lake City, Aug 16, 2026: water-main break and flooding near 500 South / Emery Street. Pre-event raw tile `SLC_X053_Y014` contains the authoritative street-centerline junction proxy and 3,114,732 source points. [City response](https://www.slc.gov/council/october-6-2026-meeting-recap/).
- I-80 Parleys Canyon, Sep 3, 2026: median sinkhole near Exit 132. The official UDOT Ranch Exit Overpass center is in pre-event tile `I80P1_X046_Y039`, 1,600,440 source points. [Incident reporting](https://www.kpcw.org/summit-county/2026-09-03/sinkhole-reduces-i-80-lanes-through-parleys-canyon-cause-under-investigation).

Both source surveys are June 16, 2025. Location markers are junction/overpass proxies, not actual surveyed defect footprints. Raw intensity bands are not semantic labels, material classifications or distress measurements. The business outcome: preserve a defensible baseline, scope a targeted resurvey and provide measurable context for recovery. No post-event scan is included and neither incident is claimed predictable.

## Real acceptance tests
- DRCOG_X169_Y037, curated QC tier 1: 2,065,672 decoded points; 8 labeled classes. 500,000 display points, including all 236 light-pole points and 990 utility-box points.
- I70H_X018_Y049, confirmed-empty QC tier 0: 270,764 decoded points, all unclassified; 120,000 sampled. This is a negative-control label tile, not evidence of no assets in the real world.

The viewer groups selected roadside classes into candidate clusters using neighboring 1.5-foot horizontal display grid cells with at least 8 points. Selecting an evidence candidate frames its bounding box, reports its vertical point span, and supports CSV export of coordinates, label, source and QC tier. Candidate groups are not a verified asset count or a defect assessment.

The first two views are bounded, preprocessed snapshots with original source URLs, published normalization offsets, full source class counts and source LAS header coordinate metadata. The demo also retrieves additional curated tiles by HTTPS on demand from the public index when available. For Colorado, the canonical raw header indicates NAD83(2011) Colorado North ftUS (EPSG:6430) and NAVD88 ftUS (EPSG:6360). Coordinates for labels are restored by applying the publisher's inverse normalization. Relative distances are approximate; georegistration and field survey precision have not been independently validated. Point-level labels are not counts of discrete assets. A single snapshot cannot establish pavement condition, structural safety or change.

## Run

Python 3.12: `pip install -r requirements.txt`, `python scripts/prepare.py`, `python app.py`, open `http://127.0.0.1:10000`.
Hosted on Render with a single free web service, no datastore or secrets. Pinned Three.js 0.169.0 assets are downloaded and SHA-256 verified at build time; runtime loads them locally. The original full LiDAR tile remains in the publisher's public bucket; snapshots are reproduced during build from the exact public source, not committed wholesale to GitHub. They contain subsampled point records and are attributed, modified derivatives, CC BY 4.0. See fixtures metadata for exact source links.


## I-70 / Pecos weather replay (Denver, 2025-06-25)

The forecast question is retrospective: does independent historical rainfall on a pre-event terrain survey reproduce observable susceptibility? The June 13 INSIGHTS GIS-surface mosaic contains 8,541,808 returns, of which 2,407,365 are road labeled. NAD83(2011) Colorado North, US survey ft (EPSG 6430), NAVD88 US survey ft (EPSG 6360). The scene samples 910,000 returns; analysis uses all qualifying input points. GIS labels identify surface classes, not condition. The lower roadway is occluded at the bridge: interpolate explicitly between observed low approaches, retain large unobserved cells as barriers, and fill small isolated gaps only.

Rain is a 61-frame actual 2-minute NOAA MRMS radar-only archive (nine grid pixels, June 26 01:00–03:00 UTC), with independent hourly MultiSensor QPE Pass2 totals. Radar is an instantaneous estimate held for each following two-minute step. The NOAA reported incident at 19:00 local standard time corresponds to 20:00 MDT / 02:00 UTC. The report (~1–2 ft standing water near the interchange) is NOT a calibration input; it is an approximate held-out comparison. Current Denver stormwater GIS CC BY 3.0 inlets and mains are spatial context; inlet capacities at event time are not known.

The server-side solver uses a 10-ft finite-volume terrain raster, 0.125-second timestep with face-head limiter and donor-volume cap, spatial MRMS nearest-cell forcing, assumed runoff coefficients 0.45–0.95, roughness 0.015–0.035, Manning diffusive flux and donor-volume limiting. Drainage sensitivity: 0, 0.5, 2 cfs per mapped inlet. Grid mass balance is asserted. Free outflow at domain edges; no upstream external runoff, pipe or pump hydraulics, dynamic sewer surcharge, field validation or post-event depth map. Local maximum depth does not demonstrate lane-wide flooding; later high modeled peaks are unvalidated. Research prototype, not a certified hydraulic model or road-closure tool.

Run `python scripts/prepare.py` to reconstruct source data and the deterministic fallback runs. `python workflows.py` registers a bounded Render workflow that fans out three scenario tasks, stores reproducible results in PostgreSQL when configured, and returns a summary. Free web service serves read-only results and view/measurement; no public endpoint starts paid jobs. `DATABASE_URL` is set privately on both services, never committed. The task definition is ready; actual durable task service requires a Render billing method. On the free web service the build itself computes real scenarios, then startup registers checked outputs into private Postgres. The free PostgreSQL trial expires after 30 days; the build-generated snapshots remain available.

Run `python -m unittest discover -s tests -v` after data preparation. See `/api/weather/grid`, `/api/weather/rain`, `/api/weather/run/{blocked,limited,open}` and `/api/weather/runs`. Credits: [USDOT ARPA-I INSIGHTS](https://registry.opendata.aws/arpa-i-insights/) CC BY 4.0; [City of Denver Open Data Catalog](https://data.denvergov.org/) CC BY 3.0; [NOAA MRMS](https://vlab.noaa.gov/web/wdtd/-/multi-sensor-qpe-2); [NOAA Storm Events](https://www.ncei.noaa.gov/stormevents/).


## Orthophotography and engineering reference
The optional, pre-event USDA NAIP RGB aerial drape is a 1600×920 JPEG export of the exact EPSG:6430 study area, September 25, 2023, native 0.3m, resampled to one US survey foot per pixel. The matching GeoTIFF's geotransform was independently verified. Geometry remains the 2025 LiDAR-derived grid; orthophotography supplies optical context only. The bridge occlusion is masked in the texture mesh. Current CDOT camera location proxies are not 2025 footage; neither camera elevations nor field of view are calibrated. See `/methods` for the physical formulation, numerical checks, sources, and validation plan. Workflow outputs are selected only when their solver version and input grid and rainfall fingerprints match the active build.

## Regional orientation
Background only: DRCOG 2024 roofprint polygons with mapped height/ground elevations, USGS 3DEP coarse 40-ft terrain, Overture December 16, 2026 z14 road-centerline tiles compiled from bounded PMTiles range reads. The complete outer region is 7,600 × 6,600 ft, in EPSG:6430; omit measured foreground from context meshes. No interpolation of historical conditions or mixing into runoff physics. The separate read-only `/api/weather/context` exports the compiled contextual meshes and source provenance. Overture/OSM ODbL, DRCOG CC BY 3.0, USGS public-domain elevation.
