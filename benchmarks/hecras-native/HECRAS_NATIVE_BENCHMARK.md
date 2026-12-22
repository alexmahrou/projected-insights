# Pecos weather twin — native HEC-RAS 7.0.2 benchmark

Both Windows native runs completed, using the installed USACE HEC-RAS 7.0.2 solver, with SWE-ELM equations, a 20-ft computational mesh (3,680 real cells, 252 ghost boundary cells), 10-ft terrain, 4 CPU cores, one-second computational step and 62 mapping output frames from 01:00–03:02 UTC on June 26 2025 (19:00–21:02 MDT on June 25).

## Result (uncalibrated raw-rain sensitivity)

| Case | 20:00 MDT mainline maximum depth | End-of-window mainline max | Volume accounting error | Native solve |
|---|---:|---:|---:|---:|
| Native survey coordinates | 1.319 ft | 4.263 ft | 0.1521% | 27 s |
| Candidate 3D registration | 1.187 ft | 3.011 ft | 0.1550% | 28 s |

The NOAA report was approximately 1–2 ft at 20:00 MDT, not spatially surveyed and not a late-peak measurement. Both HEC-RAS outcomes are in this range without fitting against the flood report. This is evidence of physically plausible behavior, not calibration or validation. A later observed water depth is unavailable; the later peaks diverge. They are maxima within the output window, not proven storm peaks.

- Official HEC-RAS geometry and property tables succeeded after using the actual rectangular study extent with a 40-ft terrain-only guard band (outside the hydraulic domain), because the irregular scan-edge perimeter failed native mesh validation, and faces exactly at the raster boundary failed the vendor terrain coverage check.
- Both cases retain the 2025 INSIGHTS classification-based, 10-ft ground percentile data, bridge interpolation and isolated gap masks. Native rect has 1,283/14,720 (8.72%) cells filled with the 2020–2021 source; provisional case has 1,255/14,720 (8.53%). Old fallback uses inverse candidate translation in native coordinates and published NAD83(2011)/NAVD88 in provisional coordinates. The guard band consists of 2,080 archived cells and is excluded from computation. No 2026 geometry or current utility inventory entered. Original masked surfaces remain unchanged.
- All study coordinates are within original MRMS middle pixel; 29.09 mm (1.145276 inches) raw precipitation, 61 two-minute increments. HEC fixed-width precipitation serialization rounds total to 1.15 inches; native HDF verifies 1.150500 in in every real cell. No finer rain detail manufactured.
- Uniform assumed Manning n=.025, ZERO infiltration & explicit pipe losses, four open assumed 1% normal-depth edge boundaries; not equivalent to prior spatial roughness, runoff, or masked domain. Comparison with original finite-volume and ANUGA runs is **not** a controlled solver-only test. Next compare effective rain and spatial roughness with consistent terrain/domain and resolution; no post-event calibration.
- Depths are native HEC cell WSE sampled to original 10-ft terrain using nearest real computational cell and subtracting elevation with dry flag, not RAS Mapper's subgrid depth mapping. Highest event and final points are class 1 2025 observed-derived surface, not older fill. Exact metrics and coordinates in verified_summary.json. Horizontal absolute accuracy still unqualified; model results depend on candidate regridding and reference assumptions.

## Deployment

Use the same version of HEC-RAS Linux compute binaries for Render Workflows. Keep native input artifacts content-addressed, run each in isolated working directory, cap CPU/RAM, verify returned HDF messages / rainfall / mass balance, and persist only completed results. A native Linux HEC-RAS 7.0.2 run completed on Render Workflows on December 22, 2026, with 4 CPU / 8 GB. Solver time 13.59 s; task time 46.84 s; 62 native timestamps × 3,680 real cells. Both water-surface and cumulative-rainfall float32 arrays matched the qualified Windows/WSL baseline bit-for-bit. The verified result was persisted to private Postgres and is served by the [public replay endpoint](https://projected-insights-lab.onrender.com/api/weather/benchmark/run/hec-native-open). HEC-RAS redistribution is subject to USACE terms, so use official binaries, no modifications, preserve notices and avoid endorsement claims. Native precompute artifacts, if generated, are separately marked; do not treat Windows results as proof of Linux execution.


## Independent numerical control and spatial sensitivity

The [live benchmark documentation](https://projected-insights-lab.onrender.com/methods) distinguishes the open-edge cases from four matched closed-domain HEC-RAS/ANUGA controls. Uniform n = 0.025, identical pre-flood terrain file, 29.222698 mm delivered rain, dry initial state, no infiltration or pipe/outlet losses; nominal 10/20-ft meshes, distinct quadrilateral/subgrid vs triangular/centroid numerical geometry. At reported time: HEC 1.51/1.31 ft, ANUGA 0.69/0.77 ft. These are numerical sensitivity cases, not field forecasts.

The updated viewer subtracts HEC's actual quantized terrain (rather than the earlier unquantized terrain used above). Native/provisional display maxima are 1.3066/1.2007 ft at 20:00 MDT and 4.2505/2.9985 ft at the last frame. Deepest mainline cells at report time are 103 US survey ft (31.4 m) apart. Area ≥1 ft then is 500/400 ft²; at the last frame 15,300/17,100 ft². Neither matches independently measured spatial flood extent because that observation is unavailable. In the public viewer, archival gap-fill is an optional overlay. See [published replay format and catalog](https://github.com/alexmahrou/projected-insights/tree/main/data/benchmark).
