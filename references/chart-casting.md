# Casting a Chart & Running the Classical Rule Engine (`scripts/cast_chart.py`)

This is the honest core of the skill: a real chart computed from real ephemeris mathematics,
coupled with a deterministic classical Jyotisha rule engine. Use it whenever a student gives
birth details or asks a Prashna (horary) question. Never hand-estimate positions or invent yogas.

## Dependencies & Zero-Dependency Fallbacks

```
pip install pyswisseph reportlab --break-system-packages
```
- **Ephemeris:** Uses `pyswisseph` automatically when installed. If `pyswisseph` is absent (for example on a new Python build without C compilers), `cast_chart.py` automatically falls back to its built-in analytical **Meeus / VSOP87 / ELP2000** ephemeris engine and records `"ephemeris_backend"` in `"input"`.
- **PDF Rendering:** Uses `reportlab` automatically when installed. If `reportlab` is absent, `cast_chart.py` falls back to its built-in **native PDF 1.4 vector generator**, so `--pdf` always produces a valid print-ready A4 Kundali PDF.

## What `cast_chart.py` Computes Deterministically

1. **Core Natal Positions (`lagna`, `janma_nakshatra`, `planets`):**
   - Sidereal (Nirayana) longitudes for the nine grahas, rasi, nakshatra and pada, retrograde state, whole-sign house, navamsa (D9) sign, and **Vargottama**, **Pushkara Navamsa**, and **Gandanta** flags.
   - **Full Dignity (`dignity` and `dignity_detail`):** Exalted, Moolatrikona, Own sign, and 5-fold compound relationship (**Panchadha Maitri**: Great Friend, Friend, Neutral, Enemy, Great Enemy) + **Debilitated**.
   - **Combustion (`combust`, `solar_elongation`)** using classical solar degree orbs.
   - **Planetary States (`avasthas`):** *Baaladi* (5 degree states), *Jagradadi* (3 states), and *Deeptadi* (9 states).
   - **Functional Role (`houses_ruled`, `functional_role`):** Functional Benefic, Functional Malefic, **Yogakaraka**, Kendradhipati, or Parashraya status for the rising Lagna per *Laghu Parashari* and *BPHS*.
2. **Panchanga at Birth (`panchanga`):**
   - **Vara** (weekday and lord), **Tithi** (1–30, Shukla/Krishna Paksha, name, percent elapsed, Rikta flag), **Nakshatra** (name, pada, lord), **Yoga** (1–27), and **Karana** (1–60, Vishti/Bhadra flag).
3. **All 16 Divisional Charts (`vargas` & `vimsopaka_bala`):**
   - Full **Shodasavarga** placements (Lagna + all 9 planets) for **D1, D2, D3, D4, D7, D9, D10, D12, D16, D20, D24, D27, D30, D40, D45, and D60**.
   - **Vimsopaka Bala** (20-point weighted strength across the 16 vargas) and **Vaiseshikamsa** titles (*Parijata, Uttama, Gopura, Simhasana, Paravata, Devaloka, Brahmaloka*, etc.).
4. **Upagrahas (`upagrahas`) & Special Lagnas (`special_lagnas`):**
   - **Dhuma, Vyatipata, Parivesha, Indrachapa, Upaketu**, plus **Bhava Lagna**, **Hora Lagna**, and **Ghati Lagna**.
5. **BPHS & Jaimini Advanced Structures (`arudha_padas`, `jaimini`, `aspects_and_argala`):**
   - **Arudha Padas (`A1` / `AL` through `A12` / `UL` Upapada Lagna)** with BPHS Ch. 29 exception rules applied.
   - **Chara Karakas** (both 7-karaka and 8-karaka schemes, from **Atmakaraka AK** to **Darakaraka DK**) and **Karakamsa** (AK's Navamsa sign in D1 and D9).
   - **Jaimini Chara Dasa** (12-sign dasha sequence with calculated durations and dates).
   - **Aspects & Argala:** Full **Graha Drishti** (including Mars 4/8, Jupiter 5/9, Saturn 3/10 special aspects), **Rashi Drishti** (Jaimini sign aspects), and **Argala vs. Virodha Argala** on the Lagna.
6. **Ashtakavarga (`ashtakavarga`) & Sudarshana Chakra (`sudarshana_chakra`):**
   - **Bhinnashtakavarga (BAV)** for the 7 planets (totalling 48, 49, 39, 54, 56, 52, 39 bindus) and **Sarvashtakavarga (SAV)** across all 12 signs and houses (totalling **337 bindus**).
   - **Sudarshana Chakra:** 12-house triple overlay from **Natal Lagna**, **Chandra Lagna (Moon)**, and **Surya Lagna (Sun)**.
7. **Timing Engines (`dasa`, `active_dasa`, `yogini_dasa`):**
   - **Vimshottari Mahadasa** sequence with nested **Antardasas (Bhuktis)** for every period.
   - **Active Dasa (`active_dasa`)** pinpointing the running **Mahadasa $\rightarrow$ Antardasa $\rightarrow$ Pratyantardasa** on `--query-date` (defaults to today).
   - **Yogini Dasa** (36-year 8-Yogini cycle).
8. **Verified Classical Yoga Detector (`yogas`):**
   - Evaluates and outputs **only yogas actually present in the chart**, complete with both `description_saral` and `description_shastra`, classical citation (`source`), and **cancellation / bhanga verification** (*Kemadruma-Bhanga*, *Neecha-Bhanga Raja Yoga* across all 6 conditions, combustion moderation on *Budha-Aditya* and *Panchamahapurusha*, *Parivartana* subtypes, *Nabhasha* and *Pravrajya* clusters).
9. **Prashna Horary Mode (`--prashna` $\rightarrow$ `prashna_tajika`):**
   - Evaluates **Sirshodaya/Prishtodaya** nature of the Prashna Lagna, the **Four Pillars** (Moon as seed, Lagna as flower, Navamsa as fruit), and detects **Ithasala (Applying)**, **Ishrafa (Separating)**, **Kamboola**, and **Radda** warnings using *Prashna Tantra* Deeptamsa orbs.

## Running It

Positions, Vargas, Yogas, Ashtakavarga, Jaimini, and Dasa-Bhukti as JSON:
```bash
python scripts/cast_chart.py --date 1984-10-17 --time 16:45 --city Pathankot --tz 5.5
```

With a PDF kundali (North Indian by default; `--style south` for South Indian):
```bash
python scripts/cast_chart.py --date 1984-10-17 --time 16:45 --city Pathankot --tz 5.5 \
    --name "Full Name" --pdf kundali.pdf
```

For a Prashna (Horary) question cast for the moment of query:
```bash
python scripts/cast_chart.py --date 2026-11-22 --time 18:15 --city Delhi --tz 5.5 --prashna
```

## The Honesty Guardrails Still Apply to Computed Charts

A rich, precise computation can tempt false certainty. Hold the line:
- **No lifespan or death.** The engine deliberately excludes Ayurdaya and maraka-dasha death calculators. Never pronounce lifespan or death on a real person.
- **No medical, legal, or financial verdicts.** Share the classical view if asked, and remind the seeker it does not replace a qualified professional or their own judgment.
- **State the settings.** Always report the ayanamsa, house system, and node used.
- **Only what was computed.** Read the placements and verified yogas the engine returned. Never invent yogas or degrees.
