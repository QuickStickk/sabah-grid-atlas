# 05. Source to socket: the household journey

This is the schematic chain in the explainer. Every stage lists what is verified and what is not. Do not add equipment ratings that are not in the "Verified" column.

| Stage | Typical voltage | Sabah example (verified) | Status | What is NOT verified |
|---|---|---|---|---|
| 1. Generation | not sourced | Gas CCGTs (Sepangar Bay 100 MW, Kimanis 285 MW, Ranhill Powertron I and II at 190 MW each per SE-RAMP labels, SPR 100 MW), Tenom Pangi hydro, East-Coast diesel (S01, 2021) | Unverified (listed as existing in SE-RAMP 2040, 2021 data) | Generator terminal voltage; current dependable MW (C08, C28). S44 and S45 identify I at Teluk Salut and II at Rugading. Exact polygon boundaries remain unverified (C40) |
| 2. Step-up and grid connection | 132 kV or 275 kV | OSM has 132 kV yards beside Powertron, Rogading, SPR, Sepangar Bay Power, TNPG Pangi | Unverified (OSM tag-only) | Which yard connects at 132 vs 275 kV; configuration |
| 3. 275 kV backbone | 275 kV | West-Coast 275 kV (Kimanis, Kolopis are 275 kV substations in OSM; InvestSabah excerpt says the backbone runs through Kota Kinabalu, Kimanis and Beaufort: Unverified) and the Kolopis-Segaliud East-West Link (two circuits); Lawas-Mengalong tie, Operational 13 Dec 2025 | Lawas-Mengalong tie: Operational (S29). Other OSM lines and substations: Unverified | Total length, circuit routes (G08) |
| 3a. Future 275 kV | 275 kV | SSML: Phase 1A (about 60 km Mengalong-Upper Padas) Under construction, project/loan commencement reported September 2025, over 30% progress reported on 29 Nov 2026 (S46), target Sept 2028; Phase 1B (about 270 km Upper Padas-Tawau) Planned, funding pending as reported 30 Nov 2026 | Under construction / Planned | Exact installation start, any route or waypoint for Phase 1B (C21-C23, G13) |
| 4. 66/132 kV regional transmission and PMU (main intake) | 132 kV (66 kV and above is transmission per S20), stepping to 33 kV (and 11 kV) | PMUs at major towns (S01); OSM: PMU Kota Kinabalu, PMU Minintod, PMU Nabawan | Unverified (names only; per-site status and role not established) | PMU voltages and transformers |
| 5. 33 kV distribution / PPU | 33 kV to 11 kV | PPUs (S01 glossary); OSM: PPU Beluran, Kiawayan, Kimanis, Kota Marudu, Lakut, Nawaban, Pegalan Keningau | Unverified (names only) | Capacity, feeders |
| 6. 11 kV feeders | 11 kV | Programme to replace AAC with ABC and build rings (S01) | Programme reported in 2023 | Network lengths and OSM coverage. The extract excludes 11 kV lines. |
| 7. Distribution transformer | 11 kV to 400/230 V (11/0.4 kV nominal) | "Pencawang ..." sites in OSM (unverified voltage) | Unverified (inferred) | Ratio, rating, pole-mount vs pad-mount |
| 8. Low-voltage supply | 230 V single-phase, 400 V three-phase, +10%/-6% | ECoS (S49) confirms 240/415 V through 31 Dec 2007 and 230/400 V from 1 Jan 2008 | Operational (standard) | Actual voltage at a particular home |
| 9. Meter and household DB | 230 V / 400 V | Smart/remote meters for selected customers (S01) | Reported in 2023 | DB specification, RCCB rules: need ST/ECoS guidelines (G12) |

## Teaching points the sources do support

- **Why many voltage levels.** Higher voltage means lower current for the same power, so lower I-squared-R heat loss. This is physics, not a Sabah claim.
- **Why the grid has two halves.** SE-RAMP reported regional reserve margins of +44% west and −55% east (C10, historical, observation year unspecified); one 275 kV corridor connects them (C17).
- **Common-mode risk.** Two circuits on one corridor can both fail from one cause. Both Kolopis-Segaliud circuits were lost in Sept 2025 (C18) and two circuits at Ranau (tower T313, Sungai Liwagu) in Nov 2026, a separate event (C31). The Star attributes the Sept 2025 loss to a Penampang landslide (not a confirmed SESB finding); SESB attributes the Nov 2026 collapse to riverbank erosion in heavy rain. The SSML is described as reducing reliance on a single corridor (S06, S25). "N-1" is the planning idea of surviving the loss of one element; I have no source showing SESB's design standard or whether any specific configuration meets it (doc 03).
- **Why 86% gas matters.** Gas is 86% of 2021 generation (C11); gas supply issues matter for the whole state.
- **The household end.** 230 V is the voltage between line and neutral; 400 V between phases in a three-phase supply. (A 400 V three-phase system has 400/sqrt(3) = 231 V per phase, which is why the two numbers go together; a calculation, not a Sabah claim.)

## Note on the LV standard

The household supply is nominal 230 V single-phase / 400 V three-phase (+10% / -6%), 50 Hz +/-1% (C01). A 240 V or 415 V equipment marking is still permitted under S49 item 2. An appliance label alone cannot tell you the nominal supply.

## Power and energy

Kubota had 64 MW installed and 45 MW dependable in 2022 (C39). Neither is a reading of actual output. A battery energy storage system has power in MW and stored energy in MWh. At rated power, Lahad Datu’s 400 MWh divided by 100 MW gives four hours (C25). Each planned RFP3 system gives two hours by the same calculation (C26). These ideal durations depend in practice on charge, losses and demand. See doc 02 for the separate Kimanis Power Dua construction update (C41).
