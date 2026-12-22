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

