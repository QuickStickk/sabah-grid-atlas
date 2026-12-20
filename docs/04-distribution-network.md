# 04. Distribution network (33 kV, 11 kV and the low-voltage last mile)

Scope reminder: the atlas does **not** map street-level 11 kV or 415/400 V poles. This page supports the schematic explainer only. Evidence here is thinner than for transmission; limits are stated per item.

## Verified (S01 unless stated)

| Item | Status | Detail | Claim |
|---|---|---|---|
| Distribution voltages | Operational | 33 kV and 11 kV ("Distribution (33kV & 11kV)") | C13 |
| Main distribution substation | Operational | PPU = Pencawang Pembahagian Utama; SE-RAMP plans "new PPUs and injection points ... to cater for load growth" | C14, C15 |
| 33 kV rural feeders | Operational | Palm-oil mills and plantations sit 30-90 km from the grid; a 33 kV line is typically used to connect them (S01 "Remote Locality and Limitation of Distribution Grid") | C28 area |
| 11 kV reliability programme | Under way (SE-RAMP programme, 2023) | Replace bare overhead conductor (AAC) with aerial bundled cable (ABC) where interruptions occur; ring systems in urban/suburban areas; faster fault detection | S01 "Strategic Theme 2" |
| Voltage support | Planned/under way (2023) | STATCOM at transmission level and VAR compensators at distribution level | S01 "Strategic Theme 3" |
| Losses | Operational | SESB splits losses into non-technical (pilferage, meter tampering, billing) and technical; remote meter reading and smart meters for selected customers | S01 "Winning the War on T&D Losses" |
| Households | Operational | 230 V single-phase / 400 V three-phase nominal, +10%/-6% | C01 (S02) |
| Reliability | Historical | SAIDI 332 min (2021); target <100 min by 2030 (Proposed) | C12 |
| Rural access | Proposed target | 100% rural electrification by 2030; some islands/rural areas on off-grid SESB stations | S01 front matter; C06 |

SAIDI = System Average Interruption Duration Index: total minutes of supply interruption per customer in a year. 332 min is about 5.5 hours.

## OSM distribution content (what the dataset can and cannot say)

- 68 of 112 substations are proposed as distribution (`docs/feature_ledger.md`): 7 named `PPU ...` at 33/11 kV (Beluran, Kiawayan, Kimanis, Kota Marudu, Lakut, Nawaban, Pegalan Keningau), a few `Pencawang Pembahagi Utama` and `Pencawang` sites, and about 55 unnamed-voltage "Pencawang ..." sites, mostly Kota Kinabalu and Labuan housing, malls and schools.
- The PPU names agree with S01's glossary (strong), and their `33000;11000` tags are plausible for a 33/11 kV substation (Unverified per site).
- The "Pencawang" sites (e.g. "Pencawang Taman Perdana") are almost certainly 11/0.415 kV distribution substations serving a neighbourhood or building. **Not in scope; exclude.**
- The 14 OSM 33 kV ways are probably feeders, not a mapped 33 kV network. Real 33 kV and 11 kV mapping is far from complete (OSM mapping completeness is UNKNOWN by design, see `extraction_report.json`).

## Not verified (do not state as fact in the explainer)

- The exact **11/0.415 kV** ratio of a pole or pad-mount transformer in Sabah, and the 400/230 V phase-to-neutral structure beyond the nominal values above. 415/240 V is the figure still in CLAUDE.md; the regulator's FAQ (S02) gives 400/230. 415/240 as a historical value is Unverified.
- Typical customer connection sizes (single-phase vs three-phase thresholds), meter type, DB/RCCB requirements. These need ECoS/ST technical guidelines (a Suruhanjaya Tenaga residential wiring guideline appeared in search but was not read): gap G12.
- Number of feeders, PPUs, customers, line-km of 33/11 kV: none found in S01 in a usable table (G09).
- Whether SESB uses "PP" (distribution substation) in the field the same way S01's glossary does: usage in S01 only.

## Engineering reasoning for the explainer (standard physics, not Sabah-specific; Unverified for SESB practice)

Power loss in a line is I-squared-R. For the same power, higher voltage means lower current, so transmission uses 275/132 kV and distribution steps down in stages: 132 kV to 33 kV to 11 kV to 400/230 V. Long rural 33 kV feeders (30-90 km to mills, S01) have more voltage drop and exposure to faults, which is part of why Sabah's SAIDI is high.
