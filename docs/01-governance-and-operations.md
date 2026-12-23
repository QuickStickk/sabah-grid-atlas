# 01. Governance and operations

Status labels: Operational / Under construction / Planned / Proposed / Historical / Unverified. Source ids (S01...) and claim ids (C01...) point to `docs/SOURCES.md`.

## Who does what (verified)

| Role | Body | Status | Evidence |
|---|---|---|---|
| Regulator (electricity, gas, renewable energy) | Energy Commission of Sabah (ECoS) | Operational | Established 10 Jan 2023 under the ECoS Enactment 2023 (C03, S01). ECoS regulates electricity supply in Sabah **from 3 Jan 2024**: the State Assembly passed the bills that day (S05, S23), and ECoS's own notices say it is the electricity-supply regulator "with effect from 3rd January 2024" (S24, S20). **Suruhanjaya Tenaga keeps regulatory oversight in W.P. Labuan**: ST Annual Report 2024, printed p.122, section "SB and GSO Guidelines in Sabah and Labuan" (read directly, S33: in January 2024 the Federal Government handed over regulatory authority for Sabah to the Sabah State Government, "while regulatory oversight in Labuan remains under the jurisdiction of the Commission"), consistent with an ST newsletter excerpt saying ST would open a Labuan office because supply there stays under the Federal Government (C04a, S34). The legislative or gazette instrument is still unverified (G05). SESB's licensed area is described in SE-RAMP as Sabah and Labuan (S01). |
| Utility (generation, transmission, distribution, retail) | Sabah Electricity Sdn Bhd (SESB), sole utility for Sabah and Labuan, incorporated 1998 | Operational | C05 (S01, S06) |
| Generators | SESB plants plus independent power producers (IPPs) selling to SESB | Operational | C06, C07 |
| Local distributors | Independent power distributors with concession areas, e.g. Kota Kinabalu Industrial Park | Operational | C06 (S01 footnote 22) |
| Planning | SE-RAMP 2040 (ECoS, 2023); reviewed every 3 years by its own text | Operational document | S01 front matter |

Plain-language meaning: ECoS sets the rules and licenses; SESB owns most wires and some plants; IPPs own big gas plants and sell to SESB under power purchase agreements (the "single buyer" model, C07).

## Corrections to what was assumed

1. **Act 447 is the Electricity Supply Act 1990 (S03, excerpt only); Sabah's electricity supply is now under a state enactment.** The ECoS Sabah Distribution Code (S20) is made under section 99 of the Electricity Supply Enactment 2024 and is dated 3 Jan 2024. It sets the Sabah supply standard: LV nominal **230 V single-phase / 400 V three-phase, +10% / -6%**, frequency 50 Hz within +/-1% (49.5-50.5 Hz), sections 5.4.3-5.4.4 (C01). The same figures appear in federal guidance (S02, S22). ECoS confirms 240/415 V through 31 Dec 2007 and 230/400 V from 1 Jan 2008 (C01a, S49–50). I did not read how Act 447 and the Sabah enactment divide up, so I make no claim on that.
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
- **The cause is not confirmed by the utility.** The Star reports that a landslide in Penampang brought down a 275 kV transmission tower on the Kolopis-Segaliud line, affecting nearly 230,000 consumers, with four days to restore (S30, S27). That is the newspaper's description, not a published SESB technical investigation finding. CLAUDE.md's earlier "storm" wording is not supported and was removed (G06).

**Event B, November 2026 (separate).**
- Transmission tower **T313** beside **Sungai Liwagu** (the Liwagu River), Kampung Sagindai Lama along the Ranau-Telupid Road, collapsed shortly after 6am on Thursday 26 Nov 2026, severing two circuits linking the west and east coasts and cutting supply to eight east-coast districts (C31; S26, S27, S30, all The Star, read in full).
- Cause as given by SESB (via Bernama in The Star, 29 Nov): foundation erosion from continuous heavy rain and strong currents; erosion had been detected in Jan 2026 and temporary bank protection built in Mar 2026. This is the utility's own account, not an independent investigation.
- Impact and restoration: SESB's figure was 153,599 registered consumers affected (S26); The Star on 30 Nov says about 150,000 consumers were expected to be re-supplied (S27). I treat both as approximate and do not reconcile them. After **86 hours** of work (The Star, 30 Nov, citing SESB's CEO) SESB reconnected **one of the two circuits**, supplying the eight districts from 6.30pm on 29 Nov, ahead of the 2 Dec target; load shedding in three-hour rotations ran until then. A Bernama excerpt reports a second temporary tower completed on 4 December (C43, lead only). When the second circuit returned remains open.
- Event B is not Event A: different year, different tower and location, different reported trigger (landslide in Penampang versus riverbank erosion at Ranau). The Star itself links them as similar east-coast blackouts a year apart.
- Engineering lesson (reasoning, not a sourced fact): two circuits on one corridor share a **common-mode** risk, where one landslide or one tower failure removes both. SE-RAMP itself calls the corridor a security risk (S01 "Energy security" and "Strategic themes").

## What the atlas should say (governance layer)

Draw no operational boundaries from this doc. Use it for the Explainer tab text and popups. Use 2021 only for the corresponding C08, C09 and C11 figures. C10 has no observation year.
