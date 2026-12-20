# 01. Governance and operations

Status labels: Operational / Under construction / Planned / Proposed / Historical / Unverified. Source ids (S01...) and claim ids (C01...) point to `docs/SOURCES.md`.

## Who does what (verified)

| Role | Body | Status | Evidence |
|---|---|---|---|
| Regulator (electricity, gas, renewable energy) | Energy Commission of Sabah (ECoS) | Operational | Established 10 Jan 2023 under the ECoS Enactment 2023 (C03, S01). ECoS regulates electricity supply in Sabah **from 3 Jan 2024**: the State Assembly passed the bills that day (S05, S23), and ECoS's own notices say it is the electricity-supply regulator "with effect from 3rd January 2024" (S24, S20). Suruhanjaya Tenaga keeps the regulatory role for W.P. Labuan: **owner-stated; I found no source for it** (C04, G05). SESB's licensed area is described in SE-RAMP as Sabah and Labuan (S01). |
| Utility (generation, transmission, distribution, retail) | Sabah Electricity Sdn Bhd (SESB), sole utility for Sabah and Labuan, incorporated 1998 | Operational | C05 (S01, S06) |
| Generators | SESB plants plus independent power producers (IPPs) selling to SESB | Operational | C06, C07 |
| Local distributors | Independent power distributors with concession areas, e.g. Kota Kinabalu Industrial Park | Operational | C06 (S01 footnote 22) |
| Planning | SE-RAMP 2040 (ECoS, 2023); reviewed every 3 years by its own text | Operational document | S01 front matter |

Plain-language meaning: ECoS sets the rules and licenses; SESB owns most wires and some plants; IPPs own big gas plants and sell to SESB under power purchase agreements (the "single buyer" model, C07).

## Corrections to what was assumed

1. **Federal Act 447 is the Suruhanjaya Tenaga statute (S03, excerpt only); Sabah's electricity supply is now under a state enactment.** The ECoS Sabah Distribution Code (S20) is made under section 99 of the Electricity Supply Enactment 2024 and is dated 3 Jan 2024. It sets the Sabah supply standard: LV nominal **230 V single-phase / 400 V three-phase, +10% / -6%**, frequency 50 Hz within +/-1% (49.5-50.5 Hz), sections 5.4.3-5.4.4 (C01). The same figures appear in federal guidance (S02, S22). The owner states that 240/415 V were the nominal values until 31 Dec 2007 and 230/400 V apply from 1 Jan 2008; I did **not** retrieve a source with those dates (G12). I did not read how Act 447 and the Sabah enactment divide up, so I make no claim on that.
2. **Commencement date.** ECoS says it took the electricity-supply role on 3 Jan 2024 (S24, S20). The Distribution Code is dated that day and the ECoS fees order "comes into operation on 3 January 2024". I did not read the gazette notice itself (G05).
3. **Older law exists.** A Lembaga Letrik Sabah Act 1983 (Sabah Electricity Board) shows in a legislation mirror (S16, excerpt only). Treat as **Historical**; whether it was repealed is Unverified.

## Terminology (resolves the CLAUDE.md "verify SESB terminology" item)

SE-RAMP's own glossary (S01, "Glossary") expands: **PMU** = Pencawang Masuk Utama (main intake substation), **PPU** = Pencawang Pembahagian Utama (main distribution substation), **PE** = Pencawang Elektrik, **PP** = Pencawang Pembahagian (C14). ECoS therefore uses these terms for Sabah; they are not exclusively TNB/Peninsular terms. The ECoS Distribution Code also refers to "Transmission Main Intake Substations" as the point where a distributor buys power from the Transmission System (S20 s1.2.2).

How SE-RAMP uses them (C15): PMUs belong to the transmission theme ("132kV networks and PMUs at major towns"); new PPUs belong to the distribution theme ("Distribution (33kV & 11kV) upstream adequacy, new PPUs"). The glossary gives no voltage range for either. My working definition, labelled as a convention: **PMU = where transmission (66 kV and above) steps down into the area; PPU = where 33 kV steps down to 11 kV**. That fits the OSM tags (e.g. "PMU Kota Kinabalu" 132/33/11 kV; "PPU Beluran" 33/11 kV) but is not stated by S01 or S20.

**SSU** has zero occurrences in SE-RAMP (C16). Do not use it for Sabah until SESB documentation is found.

## Operations and performance (as published; all Historical)

- Dependable capacity 1,179 MW in 2021, incl. Labuan, excl. 50 MW Tadau solar (C08).
- Reserve margin: the same document gives 17.6%, 16.7% and 16.0% for 2021 and 16.9% for 2020 (C09). **Use "about 16-18%"** and cite the range, not one number. Target 30-35% by 2030 (C12, Proposed).
- Regional imbalance: West Coast +44% vs East Coast -55% (C10): the East Coast depends on imports over one 275 kV corridor (C17).
- Mix 2021: gas 86%, diesel/MFO 6.7%, renewables 7.3% (C11).
- SAIDI 332 minutes in 2021; target below 100 minutes by 2030 (C12).
- Subsidy dependence is large (SE-RAMP chart "Annual Subsidy Support for SESI"); I did not extract the figures, so none are quoted (gap G09).

None of these are 2026 numbers. A 2025-26 reserve margin of 17% was reported in a search excerpt of a Sabah Energy Council statement (not opened): **Unverified**.

## Reliability events: two separate east-coast outages

**Event A, September 2025.**
- Verified (Low-Medium, excerpts): a 275 kV Kolopis-Segaliud outage on about 13 Sep 2025 cut supply to much of the East Coast; both circuits were lost; supply was restored by about 17 Sep (S07, S08; C18).
- **The cause is not established.** CLAUDE.md's earlier "storm" wording was removed. Search excerpts mention a tower and a landslide; a politician later called it a natural disaster (S25, "bencana alam"), which is a description, not an investigation finding. I do not infer a cause (G06).

**Event B, November 2026 (separate).**
- Transmission tower T313 in Ranau collapsed on Thursday 26 Nov 2026, severing two circuits and cutting supply to 8 East Coast districts (153,599 consumers); SESB aimed to repair it within six days using an emergency restoration system (ERS) temporary tower (C31; S26, aggregator summary of The Star reports, excerpt-level). A low-confidence social-media excerpt says supply returned about 87 hours later. The owner calls the site "Liwagu River"; that name is in none of the sources I read (G06).
- Event B is not Event A: different year, a different reported tower location and cause type.
- Engineering lesson (reasoning, not a sourced fact): two circuits on one corridor share a **common-mode** risk, where one landslide or one tower failure removes both. SE-RAMP itself calls the corridor a security risk (S01 "Energy security" and "Strategic themes").

## What the atlas should say (governance layer)

Draw no operational boundaries from this doc. Use it for the Explainer tab text and popups. Every figure above is dated; the map must show "2021 figure" labels where C08-C11 are used.
