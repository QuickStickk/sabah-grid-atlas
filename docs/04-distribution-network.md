# 04. Distribution network (33 kV, 11 kV and the low-voltage last mile)

Scope reminder: the atlas does **not** map street-level 11 kV or 400/230 V poles. This page supports the schematic explainer only. Evidence here is thinner than for transmission; limits are stated per item.

## Verified (S01 unless stated)

| Item | Status | Detail | Claim |
|---|---|---|---|
| Distribution voltages | Operational | The ECoS Sabah Distribution Code defines the Distribution System as below 66 kV: 33 kV, 11 kV, 230 V and 400 V (S20 s1.2.2, printed p.12). SE-RAMP likewise says "Distribution (33kV & 11kV)" (S01). 66 kV is transmission (doc 03) | C13, C30 |
| Main distribution substation | Operational | PPU = Pencawang Pembahagian Utama; SE-RAMP plans "new PPUs and injection points ... to cater for load growth" | C14, C15 |
| 33 kV rural feeders | Operational | A 33 kV line is typically used to connect bioenergy power stations to a substation, but 33 kV supply is limited to about a 30 km radius because of voltage drop. Palm-oil mills and plantations are typically 30-90 km from the grid, and those beyond 30 km would need a 132 kV line (S01 "Remote Locality and Limitation of Distribution Grid") | C38 |
| 11 kV reliability programme | Under way (SE-RAMP programme, 2023) | Replace bare overhead conductor (AAC) with aerial bundled cable (ABC) where interruptions occur; ring systems in urban/suburban areas; faster fault detection | S01 "Strategic Theme 2" |
| Voltage support | Planned/under way (2023) | STATCOM at transmission level and VAR compensators at distribution level | S01 "Strategic Theme 3" |
| Losses | Operational | SESB splits losses into non-technical (pilferage, meter tampering, billing) and technical; remote meter reading and smart meters for selected customers | S01 "Winning the War on T&D Losses" |
| Households | Operational | 230 V single-phase / 400 V three-phase nominal, +10%/-6%; frequency 50 Hz +/-1% (S20 s5.4.3-5.4.4; S02; S22) | C01 |
| Reliability | Historical | SAIDI 332 min (2021); target <100 min by 2030 (Proposed) | C12 |
| Rural access | Proposed target | 100% rural electrification by 2030; some islands/rural areas on off-grid SESB stations | S01 front matter; C06 |

SAIDI = System Average Interruption Duration Index: total minutes of supply interruption per customer in a year. 332 min is about 5.5 hours.

## OSM distribution content (what the dataset can and cannot say)

- The ledger keeps the **OSM voltage tag relative to the 66 kV threshold** (S20) and the **name-indicated role** (S01 glossary) in separate columns and assigns no combined role. Voltage tags: 12 substations are tagged below 66 kV and 58 carry no voltage tag. Name-indicated role: 9 are named PPU / "Pencawang Pembahagi(an) Utama" and 46 are local "Pencawang ..." sites (counts in doc 03).
- PPU names agree with S01's glossary (strong); their `33000;11000` tags are plausible for 33/11 kV (Unverified per site).
- Local "Pencawang" sites (e.g. "Pencawang Taman Perdana") are very likely low-voltage distribution substations serving a neighbourhood or building, but the ratio and ownership of each is **unverified**. Not in scope; exclude.
- The 14 OSM 33 kV ways are probably feeders, not a mapped 33 kV network. Real 33 kV and 11 kV mapping is far from complete (OSM mapping completeness is UNKNOWN by design, see `extraction_report.json`).

## Not verified (do not state as fact in the explainer)

- The ratio of any individual pole or pad-mount transformer in Sabah. The current nominal LV standard is 11 kV to **400/230 V** (11/0.4 kV nominal); a particular transformer's rated secondary may differ and is unverified. 240/415 V is the pre-2008 nominal per the owner; I did not retrieve the dated source (G12).
- Typical customer connection sizes (single-phase vs three-phase thresholds), meter type, DB/RCCB requirements. These need ECoS/ST technical guidelines (a Suruhanjaya Tenaga residential wiring guideline appeared in search but was not read): gap G12.
- Number of feeders, PPUs, customers, line-km of 33/11 kV: none found in S01 in a usable table (G09).
- Whether SESB uses "PP" (distribution substation) in the field the same way S01's glossary does: usage in S01 only.

## Engineering reasoning for the explainer (standard physics, not Sabah-specific; Unverified for SESB practice)

Power loss in a line is I-squared-R. For the same power, higher voltage means lower current, so transmission uses 275/132 kV and distribution steps down in stages: 132 kV to 33 kV to 11 kV to 400/230 V. Voltage drop grows with line length, which is why S01 puts the 33 kV supply limit at about 30 km from a substation (C38).
