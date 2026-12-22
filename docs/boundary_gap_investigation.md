# Sabah boundary gap: ways 1120240919 and 1120240920

Investigated 2026-12-20. Status of the dataset: `boundary_coverage_status` = **COMPLETE_WITH_ACCEPTED_EXCEPTION**
(snapshot-specific; see "Outcome"). This is not a claim of overall completeness: `pbf_integrity_status` is MD5_VERIFIED (matched Geofabrik's published MD5 on 2026-12-22; UNVERIFIED when investigated) and
`osm_mapping_completeness` is UNKNOWN.

## What was missing
The Geofabrik PBF (header timestamp 2026-12-19T21:20:56Z) contains Sabah relation 3879783 but not two
of its 40 `outer` member ways: `way/1120240919` and `way/1120240920`. The other 38 outer ways close into
one ring with no dangling pieces.

## Evidence (OSM API, fetched 2026-12-20)
| | way/1120240919 | way/1120240920 |
|---|---|---|
| tags | `boundary=administrative, admin_level=2, border_type=territorial, maritime=yes` | same |
| current version | 5, 2026-05-23T10:50:22Z | 1, 2022-12-08T02:39:35Z |
| nodes | 1,277 | 1,988 |
| bounding box (lon, lat) | 114.193 to 115.001, 7.535 to 8.380 | 113.590 to 114.638, 7.178 to 8.369 |

- **Snapshot consistency:** both ways' latest versions, and relation 3879783 version 55 (2026-05-23T10:50:22Z, 48 members),
  are all older than the PBF timestamp, so the API geometry is the same edit state as the extract. Nothing mixed.
- **Relationship:** the last node of 919 is the first node of 920, and the last node of 920 is the first node of 919.
  Together they are a **single closed, valid ring on their own**: a separate outer polygon of about **10,050 km2**.
- **Not connected to the other 38 ways:** the ring does not intersect the 38-way Sabah polygon; its nearest approach is
  about 175 km. It lies in the sea north-west of Sabah. Whether it encloses any land (for example an offshore reef) is
  **not established here**; no identifying tags were checked.
- **Why absent from the extract:** the PBF contains **0 nodes** inside the ring's bounding box. The region is outside the
  Geofabrik extract polygon, so these are not damaged or invalid members, just out-of-extract.

## Quantified effect of adding the two ways
(Computed by rebuilding the Sabah polygon from 40 outer ways and re-running the full filter/clip on the same 10,492 elements.)
- Sabah polygon: 120,339 km2 (38 ways, 1 part) to 130,389 km2 (40 ways, 2 parts). Gained 10,050 km2, lost 0.
  (These areas include territorial sea, not only land.)
- Intersects the 5 km study buffer of the 38-way area: **no**.
- Sabah-Sarawak shared border: 177.1 km in both cases. Tie zone area unchanged (5,365 km2).
- All **290** extracted features: identical set, and **no change** to any inside/outside label, per-zone way-km, tie
  kilometres or clipped geometry. Filter statistics are identical. The one tie way (`way/1573388797`, 18.0 km in Sarawak) is unchanged.
- No power feature in the PBF lies within about 5 km of the ring.

## Limits of this evidence
- The result covers only features **present in the extract**. Any power feature mapped inside or near the offshore ring is
  invisible to this dataset (the extract has no data there) and was not checked.
- API data was read on 2026-12-20; edits after the PBF timestamp would not be visible as such, but the versions seen all
  predate it.

## Outcome (implemented 2026-12-20)
The INCOMPLETE flag was replaced by a named, snapshot-specific exception, not removed:
`scripts/fetch_osm_grid.py --accepted-absent-boundary-ways 1120240919,1120240920`.

- It applies only if the PBF SHA-256 and header timestamp, the relation version (55) and the exact absent-way set all
  match this investigation. A different extract, a third missing way, only one of the two missing, or a different
  relation version is rejected and requires a fresh investigation.
- `data/extraction_report.json` records the exception, versions, source URLs, finding, area, distance, buffer result and the
  290-feature comparison. The four completeness fields stay separate: `boundary_coverage_status`
  = COMPLETE_WITH_ACCEPTED_EXCEPTION, `extraction_coverage_status` = COMPLETE_WITHIN_SOURCE_COVERAGE,
  `pbf_integrity_status` = UNVERIFIED (MD5_VERIFIED from 2026-12-22), `osm_mapping_completeness` = UNKNOWN.
- The ring is described only as a separate offshore outer ring in the OSM administrative relation. Nothing here asserts
  legal Sabah territory, and infrastructure outside the Geofabrik extract coverage still cannot be assessed.
