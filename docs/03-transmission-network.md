# 03. Transmission network

Four ideas are kept apart on this page, because the atlas must not blur them:
**operational status** (is it in service), **project status** (planned, funded, under construction), **geometry provenance** (OSM, schematic, approximate) and **evidence confidence** (how well a claim is sourced). Source ids (S01...) and claim ids (C01...) point to `docs/SOURCES.md`.

## What counts as "transmission" in Sabah (verified, primary)

The ECoS **Sabah Distribution Code** (KOD(E)/ECoS/002/2024, S20) defines in section 1.2 (printed page 12):
- **1.2.1 Transmission System**: the part of the system operating at **66 kV and above**, owned and operated by SESB. SESB's Transmission Division also hosts the Grid System Operator and the Single Buyer.
- **1.2.2 Distribution System**: the part operating **below 66 kV** (33 kV, 11 kV, 230 V and 400 V). The text adds that another distributor may operate a distribution system at "132kV and below" (embedded distributors), and that the distributor buys power from the Grid System "at Transmission Main Intake Substations".

So **66 kV stays in the transmission scope**. This corrects my first-pass claim that 66 kV was unsupported in Sabah: the regulator's code defines the Transmission System from 66 kV, although it does not say which Sabah assets operate at 66 kV (C30).

Two layers inside "66 kV and above":
1. **The 275/132 kV backbone.** SE-RAMP 2040 (S01) describes the main grid as 275 kV and 132 kV linking all major towns (C13).
2. **66 kV assets.** No utility source I read names a single 66 kV line or substation in Sabah. The 7 OSM line ways and 5 OSM substations tagged 66 kV are **OSM-derived and individually unverified** until SESB or ECoS confirms them. They may be real 66 kV assets, mis-tags, or a different voltage; I cannot tell which.

33 kV and 11 kV are **distribution** levels by the same code (C30).

## Verified structure of the backbone

- Two halves: West Coast and East Coast grids joined by the 275 kV East-West Link (Kolopis-Segaliud). It is described as a single corridor, and was under upgrading in 2023 (C17, S01). A Nov 2026 report describes it as linking Kolopis, Penampang with Segaliud (S25).
- Regional reserve margin: West Coast +44%, East Coast -55% (C10, S01; year not stated near the figure).
- Kolopis-Segaliud has two circuits; both were out in Sept 2025 and in Nov 2026 (see doc 01; the two events are separate and the Sept 2025 cause is not established).
- **Sabah-Sarawak 275 kV tie (Lawas-Mengalong): Operational.** Power exchange began 13 Dec 2025 after the two grid operators synchronised the systems; the official energisation ceremony was held in Kota Kinabalu on 24 Jan 2026. It supplied up to 50 MW from Sarawak to Sabah **as reported on 24 Jan 2026** (not necessarily the current limit; two-way flow is described as a potential future capability); the Lawas substation was commissioned Nov 2025 (C20; S29, Sarawak Energy release dated 24 Jan 2026, full text read by the owner). The **326 km / 881-tower figure is the whole regional grid expansion, not the Lawas-Mengalong line length**. **Length discrepancy, not resolved:** SE-RAMP's 2023 design is 31 km double circuit (24 km Lawas-border plus 7 km border-Mengalong; C19, S01), while a Sarawak Energy release dated 13 May 2024 gives 34 km (S36: the Sarawak minister's 13 May 2024 winding-up speech, printed p.16 para 51, 275 kV, 34 km, read directly by ChatGPT through its web browser on 21 December 2026, not independently retrieved by Claude Code; also S35, an indexed excerpt of a Sarawak Energy release, page not retrieved). S36's Q4 2024 operating date was a forecast conditional on the Miri-Lawas Northern Grid Extension; actual exchange began 13 Dec 2025. In the dataset the tie is `way/1573388797`, 18.0 km in Sarawak; not reconciled with either figure.

## Sabah Southern Madani Link (SSML)

| Piece | Reported scope | Project status | Evidence |
|---|---|---|---|
| Phase 1A | PMU Mengalong (Sipitang) to PMU Upper Padas, about 60 km, 275 kV | **Under construction**: started September 2025, target completion September 2028; federal soft loan RM198 million | S25 (30 Nov 2026 report of remarks by Datuk Armizan Mohd Ali, identified in the article as GRS secretary-general; read in full); S06 (Borneo Post engineering column, 28 Jun 2026: "currently under construction", completion 2028). Confidence Medium (news; no SESB/ECoS primary read) |
| Phase 1B | Upper Padas to **Tawau**, about 270 km | **Planned/unfunded**: approval of about RM1.4 billion was still awaited as reported on 30 Nov 2026 | S25 only |

- This is a statement reported from one politician's remarks, not a funding decision. The atlas must say "funding pending, as reported 30 Nov 2026".
- **Endpoint correction.** The June 2026 column (S06) names the end of Phase 1B as PMU Kalumpang; the Nov 2026 report (S25) says Tawau. The newer report is used. Older reporting differs on waypoints (Tenom, Kalumpang, Upper Padas appear in different documents), and **no alignment or intermediate waypoint beyond Mengalong and Upper Padas is established**. Do not draw an SSML route or connector from the current evidence: no route geometry is included, and Upper Padas could not be located defensibly (S37), so each Phase 1A/1B link would lack a second endpoint. SSML appears only as no-geometry project records and a Tawau town-centre locality marker in the off-by-default Projects layer (`docs/06-overlay-inclusion-policy.md`).
- 2023 plan (S01): Phase 1 by 2024, Phase 2 to PMU Tawau by 2027 (C24). The schedule has slipped.
- The project is described as an alternative path to the East-West Link and a way to reduce dependence on that single corridor (S25, S06). That is the stated purpose, not a verified SESB design standard.

## What OSM shows (145 line features, mapped way-km, not circuit-km)

| Max tagged kV | Ways | Mapped km (Sabah) | Notes |
|---|---|---|---|
| 275 | 16 | ~411 | + 8 km in buffer, 18 km Sarawak tie context |
| 132 | 108 | ~968 | + 23 km in Labuan |
| 66 | 7 | ~19 | OSM-derived, individually unverified (transmission class by the Distribution Code) |
| 33 | 14 | ~46 | Distribution voltage; feeders, outside transmission scope |

Only 1 of 145 ways is named, 33 have an operator, 12 have circuits. No source gives a line list with voltages and lengths, so no way is verified individually (gap G07). Mapped length is not circuit length, and OSM voltage tags are contributors' claims.

## Substations (112): voltage tag and name-indicated role are separate

Both columns are in `docs/feature_ledger.md`. Neither infers ownership or function.

| Basis | Result |
|---|---|
| **OSM voltage tag vs the 66 kV threshold** (S20 s1.2.1; the tag says nothing about ownership or system role) | 42 carry a voltage tag at or above 66 kV (5 at 275 kV, 32 at 132 kV, 5 at 66 kV); 12 carry a tag below 66 kV (33 kV); 58 have no voltage tag |
| **Name-indicated role** (S01 glossary only) | 5 names say PMU (main intake: Mengalong, Kota Kinabalu, Minintod, Tuaran, Nabawan); 9 say PPU / "Pencawang Pembahagi(an) Utama" (main distribution); 46 are local "Pencawang ..." names; 5 are tagged as cable terminations; 47 have no role-indicating name |

Reading the two together:
- A PMU is where the Transmission System meets the Distribution System ("Transmission Main Intake Substations", S20 s1.2.2). Name-indicated PMUs are therefore transmission-interface sites. "PMU Tuaran" is tagged 66 kV only, and "PMU Kota Kinabalu" carries 132, 33 and 11 kV together, which is consistent with a step-down site, but I verified neither.
- A tag at or above 66 kV does **not** put a site in SESB's Transmission System: s1.2.2 lets another distributor operate a distribution system at 132 kV and below. A 132 kV or 275 kV tag also does **not** tell whether a site is a transmission substation, a plant's grid-connection yard or a customer-owned site. Sites beside plants (Powertron, Rogading, SPR, Sepangar Bay Power, TNPG Pangi) may be plant connection yards (not established).
- One 132 kV way is tagged `substation=distribution` in OSM (`way/562731234`). Its `substation=distribution` value sits oddly with a 132 kV voltage tag; neither tag is trusted.
- The 46 local "Pencawang" sites have no voltage tag. Their transformation ratio and ownership are unverified; they are low-voltage-level sites and outside scope.
- "Segaliud" (275 and 132 kV tags, OSM `substation=transition`) is the East-West Link's eastern end; the meaning of `transition` is unclear.

Recommendation for the next phase (a recommendation, not a fact): carry the 275/132 kV sites and PMU-named sites as "OSM-derived, role unverified"; carry 66 kV features separately, dashed and labelled unverified; exclude local "Pencawang" and unnamed low-voltage sites.

## Redundancy (concept only; no SESB design standard is established)

N-1 is the common planning idea that a network keeps serving load after losing one element (line, transformer or generator); N-2 is two elements. SE-RAMP uses "N-1 contingency for source of power" and "N-2 contingency for transmission line system security" as aims of the Southern Link (S01, Southern Link slide), which are goals, not a statement of a verified SESB planning standard. Two circuits on one corridor can fail together (common-mode failure), which is what both reported tower collapses illustrate. Whether a given network configuration meets N-1 depends on load, generation and dispatch at the time, so adding a second route does not by itself guarantee it, and I have no source showing whether the East-West Link met or failed any specific criterion.

## Gaps

G07 (SESB line list, voltages, circuits), G08 (lengths: Kolopis-Segaliud, Lawas-Mengalong 31 vs 34 km), G10 (which Sabah assets are at 66 kV; remaining site-level question), G13 (SSML primary source, alignment, Phase 1B funding outcome).
