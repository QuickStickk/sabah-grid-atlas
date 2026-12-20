# 01. Governance and operations

Status labels: Operational / Under construction / Planned / Proposed / Historical / Unverified. Source ids (S01...) and claim ids (C01...) point to `docs/SOURCES.md`.

## Who does what (verified)

| Role | Body | Status | Evidence |
|---|---|---|---|
| Regulator (electricity, gas, renewable energy) | Energy Commission of Sabah (ECoS) | Operational | Established 10 Jan 2023 under the ECoS Enactment 2023 (C03, S01). On 3 Jan 2024 the State Assembly passed three bills moving electricity-supply and renewable-energy regulation from the federal Suruhanjaya Tenaga and SEDA to ECoS (C04, S05). |
| Utility (generation, transmission, distribution, retail) | Sabah Electricity Sdn Bhd (SESB), sole utility for Sabah and Labuan, incorporated 1998 | Operational | C05 (S01, S06) |
| Generators | SESB plants plus independent power producers (IPPs) selling to SESB | Operational | C06, C07 |
| Local distributors | Independent power distributors with concession areas, e.g. Kota Kinabalu Industrial Park | Operational | C06 (S01 footnote 22) |
| Planning | SE-RAMP 2040 (ECoS, 2023); reviewed every 3 years by its own text | Operational document | S01 front matter |

Plain-language meaning: ECoS sets the rules and licenses; SESB owns most wires and some plants; IPPs own big gas plants and sell to SESB under power purchase agreements (the "single buyer" model, C07).

## Corrections to what was assumed

1. **Federal Act 447 is not the Sabah law.** Act 447 (Electricity Supply Act 1990) is Suruhanjaya Tenaga's statute (S03). Sabah moved electricity regulation to ECoS in 2024 under a Sabah Electricity Supply Bill (C04). I read the Act 447 PDF only as a search excerpt, so which legal instrument now governs the 230 V / 400 V standard in Sabah is **Unverified**. The household voltage in `README.md` is sourced to the federal regulator's FAQ (C01, S02) and is nominal Malaysia-wide; I found nothing saying Sabah differs.
2. **Commencement is unconfirmed.** Passage on 3 Jan 2024 is verified (S05). The in-force/gazette date of the Sabah Electricity Supply Enactment is not (gap G05).
3. **Older law exists.** A Lembaga Letrik Sabah Act 1983 (Sabah Electricity Board) shows in a legislation mirror (S16, excerpt only). Treat as **Historical**; whether it was repealed is Unverified.

## Terminology (resolves the CLAUDE.md "verify SESB terminology" item)

SE-RAMP's own glossary (S01, "Glossary") expands: **PMU** = Pencawang Masuk Utama (main intake substation), **PPU** = Pencawang Pembahagian Utama (main distribution substation), **PE** = Pencawang Elektrik, **PP** = Pencawang Pembahagian (C14). So these are not only TNB words; ECoS uses them for Sabah.

How SE-RAMP uses them (C15): PMUs belong to the transmission theme ("132kV networks and PMUs at major towns"); new PPUs belong to the distribution theme ("Distribution (33kV & 11kV) upstream adequacy, new PPUs"). The glossary gives no voltage range for either. My working definition, labelled as a convention: **PMU = where transmission (275 or 132 kV) steps down into the area; PPU = where 33 kV steps down to 11 kV**. That fits the OSM tags (e.g. "PMU Kota Kinabalu" 132/33/11 kV; "PPU Beluran" 33/11 kV) but is not stated by S01.

**SSU** has zero occurrences in SE-RAMP (C16). Do not use it for Sabah until SESB documentation is found.

## Operations and performance (as published; all Historical)

- Dependable capacity 1,179 MW in 2021, incl. Labuan, excl. 50 MW Tadau solar (C08).
- Reserve margin: the same document gives 17.6%, 16.7% and 16.0% for 2021 and 16.9% for 2020 (C09). **Use "about 16-18%"** and cite the range, not one number. Target 30-35% by 2030 (C12, Proposed).
- Regional imbalance: West Coast +44% vs East Coast -55% (C10): the East Coast depends on imports over one 275 kV corridor (C17).
- Mix 2021: gas 86%, diesel/MFO 6.7%, renewables 7.3% (C11).
- SAIDI 332 minutes in 2021; target below 100 minutes by 2030 (C12).
- Subsidy dependence is large (SE-RAMP chart "Annual Subsidy Support for SESI"); I did not extract the figures, so none are quoted (gap G09).

None of these are 2026 numbers. A 2025-26 reserve margin of 17% was reported in a search excerpt of a Sabah Energy Council statement (not opened): **Unverified**.

## Reliability event: Sept 2025 east-coast outage

- Verified (Medium): a 275 kV Kolopis-Segaliud outage on about 13 Sep 2025 cut supply to much of the East Coast; the line was reconnected and supply restored by 17 Sep (S07, S08; C18).
- **Cause is not verified.** CLAUDE.md says "storm". Excerpts I saw say a landslide brought down a tower. A later (2026) news snippet mentions a tower collapse in Ranau from erosion; I did not open it and cannot tell whether it is the same event (gap G06).
- Engineering lesson (reasoning, not a sourced fact): two circuits on one corridor share a **common-mode** risk, where one landslide or one tower failure removes both. SE-RAMP itself calls the corridor a security risk (S01 "Energy security" and "Strategic themes").

## What the atlas should say (governance layer)

Draw no operational boundaries from this doc. Use it for the Explainer tab text and popups. Every figure above is dated; the map must show "2021 figure" labels where C08-C11 are used.
