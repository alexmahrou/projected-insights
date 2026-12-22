# Independent hydraulic benchmark — I-70 / Pecos
This is an engineering experiment, not a certified model or a road closure tool.
Compare the deployed finite-volume Manning diffusion-wave model against ANUGA 4.2.0 (full shallow-water equations, Geoscience Australia/Australian National University and contributors, Apache-2.0).
The blocked-inlet assumption is shared; no calibration to NOAA's approximate 20:00 MDT flood report. All 8 INSIGHTS tiles were reprocessed; the NPZ and rainfall digests match the deployed task outputs exactly. Both retain the same 10 ft cell terrain (two equal-area triangles per valid cell, 26,874 triangles), assumed runoff fraction, Manning roughness, no outside inflows and approximate normal-depth edge extraction on the perimeter. ANUGA uses SI internally, 1200/3937 m per US survey foot, a uniform local vertical offset, and wet-cell average depth returned to the original grid. Only 2D overland physics differ; the treatment of the edge sink also differs numerically by evaluating triangle depths and the normal SI Manning coefficient.
 
## Reproduction
After generating the app's fixtures (see project README), install ANUGA 4.2.0 in an isolated Python 3.12 environment along with the app data-processing requirements. No changes to the production requirements or metered Render tasks.
```sh
pip install 'anuga==4.2.0'
python scripts/benchmark_anuga.py --fixtures fixtures --scenario blocked --algorithm DE0
python scripts/benchmark_anuga.py --fixtures fixtures --scenario blocked --algorithm DE1 --max-dt .5
python scripts/compare_anuga.py fixtures/weather-grid.npz fixtures/weather-blocked.json fixtures/anuga-de0-blocked.json fixtures/anuga-de0-blocked.npz
```
The adapter asserts input hashes, checks a closed-box exact rainfall calculation (36 mm/h for 100 seconds = 1 mm), verifies cumulative rainfall input and water volume at every output frame. An uncapped DE1 run encountered a large nonphysical water-volume gain on wetting and was rejected; the capped configuration is an independent sensitivity experiment, not automatic validation.
 
## Completed three-way comparison
| Time MDT | Original max road depth | ANUGA DE0 | ANUGA DE1 (0.5 s timestep cap) |
|---|---:|---:|---:|
| 20:00 (NOAA report) | 0.8448 ft | 0.5711 ft | 0.4950 ft |
| 21:02 | 2.6870 ft | 2.6723 ft | 2.6671 ft |

Both completed ANUGA configurations agree with the original late-event footprint: at 21:02, the >=1 ft mainline footprint gives intersection-over-union 97.32% (11,200 vs 10,900 square feet); the highest-depth grid cell agrees exactly. At 20:00 deepest-cell locations differ about 81 ft. First modeled >=1 ft cell: 20:02 original, 20:04 ANUGA. None matches the 1–2 ft approximate report at 20:00. The ANUGA DE0 and capped DE1 runs' absolute residuals across all 61 output times were <=1.23e-9 and <=1.92e-8 cubic meters, respectively; precipitation volume agrees within 0.00013 m³ (baseline stored rounded). The low-lying section is robust to engine choice; exact onset/time and depth are not measured validation. Later depths are unobserved. 
The benchmark does not establish adequacy of input terrain, bridge interpolation, inlet capacity, choice of domain or rainfall forcing. Next: refine grid/terrain and include upstream catchments, actual conveyance/pump data and independent depth observations; run published benchmarks (e.g. UK EA Test 8A/8B) and compare a HEC-RAS 2D project before operational acceptance.
 
- [ANUGA technical documentation](https://anuga.readthedocs.io/en/latest/mathematical_background.html)
- [ANUGA validation suite](https://anuga.readthedocs.io/en/stable/reference/validation.html)
- [HEC-RAS 2D verification and validation](https://www.hec.usace.army.mil/software/hec-ras/documentation/RD-52_HEC-RAS%20Verification%20and%20Validation.pdf)
- [UK Environmental Agency benchmarking](https://www.gov.uk/government/publications/benchmarking-the-latest-generation-of-2d-hydraulic-modelling-packages)
- [INSIGHTS source CC BY 4.0](https://registry.opendata.aws/arpa-i-insights/)
