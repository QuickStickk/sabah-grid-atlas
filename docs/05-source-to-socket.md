# 05. Source to socket: the household journey

This is the schematic chain the Explainer tab will show. Every stage lists what is verified and what is not. Do not add equipment ratings that are not in the "Verified" column.

| Stage | Typical voltage | Sabah example (verified) | Status | What is NOT verified |
|---|---|---|---|---|
| 1. Generation | not sourced | Gas CCGTs (Sepangar Bay 100 MW, Kimanis 285 MW, Rugading/Teluk Salut 190 MW each, SPR 100 MW), Tenom Pangi hydro, East-Coast diesel (S01, 2021) | Operational (2021 data) | Generator terminal voltage; current dependable MW (C08, C28) |
| 2. Step-up and grid connection | 132 kV or 275 kV | OSM has 132 kV yards beside Powertron, Rogading, SPR, Sepangar Bay Power, TNPG Pangi | Unverified (OSM tag-only) | Which yard connects at 132 vs 275 kV; configuration |
| 3. 275 kV backbone | 275 kV | West-Coast 275 kV (Kimanis, Kolopis are 275 kV substations in OSM; InvestSabah excerpt says the backbone runs through Kota Kinabalu, Kimanis and Beaufort: Unverified) and the Kolopis-Segaliud East-West Link (two circuits); Lawas-Mengalong tie, Operational 13 Dec 2025 | Operational | Total length, circuit routes (G08) |
| 3a. Future 275 kV | 275 kV | SSML: Phase 1A (60 km Mengalong-Upper Padas) Under construction; Phase 1B (270 km Upper Padas-Kalumpang) Planned | Under construction / Planned | Phase 1A actual construction progress, Kalumpang-Tawau (G13) |
| 4. 132 kV regional network and PMU | 132 kV, stepping to 33 kV (and 11 kV) | PMUs at major towns (S01); OSM: PMU Kota Kinabalu, PMU Minintod, Nabawan, Keningau etc. | Operational (names); per-site role Unverified | PMU voltages and transformers |
| 5. 33 kV sub-transmission / PPU | 33 kV to 11 kV | PPUs (S01 glossary); OSM: PPU Beluran, Kiawayan, Kimanis, Kota Marudu, Lakut, Nawaban, Pegalan Keningau | Operational (names) | Capacity, feeders |
| 6. 11 kV feeders | 11 kV | Programme to replace AAC with ABC and build rings (S01) | Operational / improvement Under way | Network lengths; mapped in OSM? No |
| 7. Distribution transformer | 11 kV to 400/230 V | "Pencawang ..." sites in OSM (unverified voltage) | Unverified (inferred) | Ratio, rating, pole-mount vs pad-mount |
| 8. Low-voltage supply | 230 V single-phase, 400 V three-phase, +10%/-6% | Regulator FAQ (S02) | Operational (standard) | Whether CLAUDE.md's 415/240 V is a legacy figure |
| 9. Meter and household DB | 230 V / 400 V | Smart/remote meters for selected customers (S01) | Under way | DB specification, RCCB rules: need ST/ECoS guidelines (G12) |

## Teaching points the sources do support

- **Why many voltage levels.** Higher voltage means lower current for the same power, so lower I-squared-R heat loss. This is physics, not a Sabah claim.
- **Why the grid has two halves.** The West Coast has surplus capacity (+44% reserve) and the East Coast a deficit (-55%) (C10); one 275 kV corridor connects them (C17).
- **Common-mode risk.** The two Kolopis-Segaliud circuits were both lost in Sept 2025 (C18); the SSML is meant to give a second 275 kV path (S06). A "loop" gives N-1: the grid keeps working if one line fails.
- **Why 86% gas matters.** Gas is 86% of 2021 generation (C11); gas supply issues matter for the whole state.
- **The household end.** 230 V is the voltage between line and neutral; 400 V between phases in a three-phase supply. (A 400 V three-phase system has 400/sqrt(3) = 231 V per phase, which is why the two numbers go together; a calculation, not a Sabah claim.)

## Correction to CLAUDE.md (offered, not applied)

CLAUDE.md lines 4 and 6 still say "415/240 V" / "240 V household socket". The README was corrected to 230 V single-phase / 400 V three-phase (C01). CLAUDE.md is the owner's instruction file, so I have **not** edited it. Recommend updating it.
