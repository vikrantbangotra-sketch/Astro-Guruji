# Modern Synthesis: K.S. Charak's *Elements of Vedic Astrology*

Source: *Elements of Vedic Astrology* (Volumes 1 & 2, 4th Revised Edition, 518 pp.) by Dr. K.S. Charak (Bharatiya Vidya Bhavan, New Delhi). This text bridges classical Parasari shastra (*Brihat Parasara Hora Sastra*, *Phaladeepika*, *Saravali*) with systematic modern pedagogy.

## Contents
1. Shodasavarga construction rules and Vimsopaka Bala weights
2. The Upagrahas (Sub-planets) and Gulika / Mandi
3. Neecha-Bhanga Raja Yoga (Cancellation of Debilitation)
4. Dasa interpretation principles and the Yogini Dasa (36-year cycle)
5. Gochara (Transits from the Moon) and the Vedha (Obstruction) matrix
6. Ashtakavarga (337 Bindus, Bhinnashtakavarga, Sarvashtakavarga, Kakshya)
7. Sudarshana Chakra (Triple-Lagna synthesis and annual progression)
8. Medical Astrology (*Roganirnaya*) and the honesty guardrail

---

## 1. Shodasavarga construction rules and Vimsopaka Bala

While `references/strength-states-panchanga-vargas.md` lists what each of the 16 divisional charts signifies, Charak (Ch. X) details the exact mathematical mapping from a planet's longitude in a sign ($0^\circ\text{--}30^\circ$) to its varga sign:

| Varga | Part Size | Mapping Rule from Natal Sign ($S \in \{1..12\}$) and Part Index ($k \in \{0..N-1\}$) |
|---|---|---|
| **D1 (Rasi)** | $30^\circ$ | The natal sign $S$ itself. |
| **D2 (Hora)** | $15^\circ$ | Odd signs: $0^\circ\text{--}15^\circ \rightarrow$ Simha (Sun), $15^\circ\text{--}30^\circ \rightarrow$ Karkataka (Moon). Even signs: reversed ($0^\circ\text{--}15^\circ \rightarrow$ Karkataka, $15^\circ\text{--}30^\circ \rightarrow$ Simha). |
| **D3 (Drekkana)** | $10^\circ$ | 1st ($0^\circ\text{--}10^\circ$): same sign ($S$). 2nd ($10^\circ\text{--}20^\circ$): 5th from $S$. 3rd ($20^\circ\text{--}30^\circ$): 9th from $S$. |
| **D4 (Chaturthamsa)** | $7^\circ30'$ | Parts $1,2,3,4$ fall in the 1st, 4th, 7th, and 10th signs (the kendras) from $S$. |
| **D7 (Saptamamsa)** | $4^\circ17'8.57''$ | Odd signs: count 7 signs continuously from $S$. Even signs: count 7 signs continuously starting from the 7th sign from $S$. |
| **D9 (Navamsa)** | $3^\circ20'$ | Fire signs (1,5,9) start from Mesha; Earth signs (2,6,10) start from Makara; Air signs (3,7,11) start from Thula; Water signs (4,8,12) start from Karkataka. Equivalently, $\lfloor \text{abs\_lon} / 3^\circ20' \rfloor \bmod 12$. |
| **D10 (Dasamsa)** | $3^\circ$ | Odd signs: count 10 signs continuously from $S$. Even signs: count 10 signs continuously starting from the 9th sign from $S$. |
| **D12 (Dwadasamsa)** | $2^\circ30'$ | For all signs (odd or even), count 12 signs continuously starting from $S$ itself ($S + k$). |
| **D16 (Shodasamsa)** | $1^\circ52'30''$ | Movable signs (1,4,7,10) start from Mesha; Fixed signs (2,5,8,11) start from Simha; Dual signs (3,6,9,12) start from Dhanus. |
| **D20 (Vimsamsa)** | $1^\circ30'$ | Movable signs start from Mesha; Fixed signs start from Dhanus; Dual signs start from Simha. |
| **D24 (Chaturvimsamsa)** | $1^\circ15'$ | Odd signs start from Simha (5) and advance continuously; Even signs start from Karkataka (4) and advance continuously (not reversed in standard Parasari calculation). |
| **D27 (Bhamsa)** | $1^\circ06'40''$ | Fire signs start from Mesha; Earth signs start from Karkataka; Air signs start from Thula; Water signs start from Makara. Equivalently, $\lfloor \text{abs\_lon} / 1^\circ06'40'' \rfloor \bmod 12$. |
| **D30 (Trimsamsa)** | Unequal | **Odd signs**: Mars $5^\circ$ (Mesha), Saturn $5^\circ$ (Kumbha), Jupiter $8^\circ$ (Dhanus), Mercury $7^\circ$ (Mithuna), Venus $5^\circ$ (Thula). **Even signs**: Venus $5^\circ$ (Vrishabha), Mercury $7^\circ$ (Kanya), Jupiter $8^\circ$ (Meena), Saturn $5^\circ$ (Makara), Mars $5^\circ$ (Vrischika). |
| **D40 (Khavedamsa)** | $0^\circ45'$ | Odd signs start from Mesha; Even signs start from Thula. |
| **D45 (Akshavedamsa)** | $0^\circ40'$ | Movable signs start from Mesha; Fixed signs start from Simha; Dual signs start from Dhanus. |
| **D60 (Shashtiamsa)** | $0^\circ30'$ | Ignore the integer degree's sign-offset; multiply degree-within-sign by 2, take the $0..59$ index $k$, and count $k$ signs forward from the natal sign $S$ itself: $(S + k) \bmod 12$. |

### Vimsopaka Bala (20-point divisional strength)
In the full 16-varga (*Shodasavarga*) scheme, Parasara assigns maximum weight to D60 and D1/D9/D3:
- **D60 (Shashtiamsa)**: 4.0 points
- **D1 (Rasi)**, **D9 (Navamsa)**, **D3 (Drekkana)**: 3.5 points each
- **D12 (Dwadasamsa)**, **D30 (Trimsamsa)**: 2.0 points each (some tables give 1.5/1.0 across the remaining 10 vargas; total = 20 points).

---

## 2. The Upagrahas (Sub-planets) and Gulika / Mandi

Charak (Ch. XI) splits the non-luminous sensitive points into two groups:

### A. Solar mathematical Upagrahas (derived purely from Sun's longitude $\lambda_\odot$)
1. **Dhuma** (Smoke, Mars-like malefic): $\lambda_{\text{Dhuma}} = (\lambda_\odot + 133^\circ20') \bmod 360^\circ$.
2. **Vyatipata** (Calamity, Rahu-like): $\lambda_{\text{Vyatipata}} = (360^\circ - \lambda_{\text{Dhuma}}) \bmod 360^\circ$.
3. **Parivesha** (Halo): $\lambda_{\text{Parivesha}} = (\lambda_{\text{Vyatipata}} + 180^\circ) \bmod 360^\circ$.
4. **Indrachapa / Kodanda** (Rainbow): $\lambda_{\text{Indrachapa}} = (360^\circ - \lambda_{\text{Parivesha}}) \bmod 360^\circ$.
5. **Upaketu** (Comet/Tail): $\lambda_{\text{Upaketu}} = (\lambda_{\text{Indrachapa}} + 16^\circ40') \bmod 360^\circ$. (Check: adding $30^\circ$ to Upaketu restores the Sun's longitude $\lambda_\odot$.)

### B. Vara-kala Upagrahas (sons of planets, derived from day/night eighths)
Divide the diurnal duration (sunrise to sunset for a day birth) or nocturnal duration (sunset to next sunrise for a night birth) into **8 equal parts**. Seven parts belong to the 7 weekdays starting from the weekday lord at sunrise (or the 5th lord from weekday lord at sunset); the 8th part is lordless.
- **Gulika** (son of Saturn): The ascendant rising at the **beginning** of Saturn's 1/8th part (some Kerala traditions use the end, or distinguish Mandi at the middle/beginning; Charak notes the classical distinction while observing that many texts treat Gulika and Mandi as practical synonyms).
- **Kala** (Sun's part), **Mrityu** (Mars's part), **Ardhaprahara** (Mercury's part), **Yamaghantaka** (Jupiter's part — the only benefic among them).

---

## 3. Neecha-Bhanga Raja Yoga (Cancellation of Debilitation)

A debilitated (*neecha*) planet loses its weakness and can confer **Neecha-Bhanga Raja Yoga** (rise after initial struggle) when one or more of the following classical conditions hold (Charak Ch. XXI, synthesized from *Phaladeepika* and *BPHS*):

1. The **lord of the sign of debilitation** is placed in a kendra (1, 4, 7, 10) from the **Lagna** or the **Moon**.
2. The **lord of the sign where the debilitated planet would be exalted** (its *uchcha-natha*) is in a kendra from the **Lagna** or the **Moon**.
3. The debilitated planet is **aspected by** (or conjoined with) the lord of its debilitation sign.
4. The planet that **gets exalted in that debilitation sign** is in a kendra from the Lagna or the Moon (e.g., for Mars debilitated in Karkataka, Jupiter—who is exalted in Karkataka—sits in a kendra from Lagna or Moon).
5. The debilitated planet is in a **kendra** from the Lagna or Moon while simultaneously **exalted in the Navamsa (D9)**.
6. Two debilitated planets **mutually aspect** each other (mentioned in *Saravali* / commentary tradition, though weighed carefully).

**Teaching note:** Neecha-bhanga does not erase the early friction of debilitation; rather, it turns that friction into resilience and eventual achievement during the planet's dasha/bhukti.

---

## 4. Dasa Interpretation & the Yogini Dasa (36-Year Cycle)

### Principles for judging any Vimshottari Mahadasa / Antardasa (Ch. XV)
1. **Static Promise first:** A planet cannot deliver in its dasha what is denied in the natal chart (and confirmed in Navamsa).
2. **Mahadasa Lord sets the stage; Antardasa Lord delivers the event:**
   - Look at the Antardasa lord's placement **both from the Natal Lagna** and **from the Mahadasa Lord (treating the Mahadasa lord as a temporary lagna, *Dasa-Pravesha*)**.
   - An Antardasa lord placed in the **6th, 8th, or 12th from the Mahadasa lord** (or mutually enemies without sambandha) produces friction even if both planets look individually decent.
3. **Rahu and Ketu in Dasa:** Give results of (a) the planets they conjoin, (b) the planets that aspect them, and (c) their sign dispositor, modified by the house they occupy.

### Yogini Dasa (36-Year Cycle, Ch. XIV)
A popular secondary Nakshatra dasha in North India and hills traditions. Count the Janma Nakshatra number $N \in \{1..27\}$ (Ashwini = 1), add 3, and divide by 8: $(N + 3) \bmod 8$ gives the starting Yogini:

| Remainder | Yogini | Ruled By | Years | Classical Tone |
|---|---|---|---|---|
| 1 | **Mangala** | Chandra (Moon) | 1 | Auspicious, mental peace, good beginnings |
| 2 | **Pingala** | Ravi (Sun) | 2 | Heat, authority struggles, mixed effort |
| 3 | **Dhanya** | Guru (Jupiter) | 3 | Prosperity, learning, dharma |
| 4 | **Bhramari** | Kuja (Mars) | 4 | Wandering, displacement, energetic strife |
| 5 | **Bhadrika** | Budha (Mercury) | 5 | Skill, friends, recognition, trade |
| 6 | **Ulka** | Sani (Saturn) | 6 | Hard toil, anxiety, discipline required |
| 7 | **Siddha** | Sukra (Venus) | 7 | Accomplishment, comfort, relationships |
| 8 (or 0) | **Sankata** | Rahu (or Ketu) | 8 | Obstacles, upheaval (softened if lord is well-dignified) |

---

## 5. Gochara (Transits from the Natal Moon) and Vedha

Classically, transits (*Gochara*) are judged primarily from the **Natal Moon (Janma Rasi)**, though modern practice checks the Lagna as well. Each planet produces favourable transit results in specific houses from the Natal Moon, **unless obstructed (Vedha)** by another planet simultaneously transiting the paired Vedha house:

| Planet | Favourable Houses from Natal Moon (with Paired Vedha House in parentheses) | Exception to Vedha |
|---|---|---|
| **Ravi (Sun)** | **3** (9), **6** (12), **10** (4), **11** (5) | **No Vedha between Sun and Saturn** (father and son do not obstruct each other). |
| **Chandra (Moon)** | **1** (5), **3** (9), **6** (12), **7** (2), **10** (4), **11** (8) | **No Vedha between Moon and Mercury** (parent and child). |
| **Kuja (Mars)** | **3** (12), **6** (9), **11** (5) | — |
| **Budha (Mercury)** | **2** (5), **4** (3), **6** (9), **8** (1), **10** (8), **11** (12) | **No Vedha between Mercury and Moon.** |
| **Guru (Jupiter)** | **2** (12), **5** (4), **7** (3), **9** (10), **11** (8) | — |
| **Sukra (Venus)** | **1** (8), **2** (7), **3** (1), **4** (10), **5** (9), **8** (5), **9** (11), **11** (6), **12** (3) | — |
| **Sani (Saturn)** | **3** (12), **6** (9), **11** (5) | **No Vedha between Saturn and Sun.** |
| **Rahu / Ketu** | **3** (12), **6** (9), **11** (5) (treated like Mars/Saturn) | — |

### Sade Sati (Saturn's 7.5-year transit)
When Saturn transits the **12th, 1st, and 2nd houses from the Natal Moon** (approx. 2.5 years per sign), it forms *Sade Sati*. Saturn in the **4th or 8th from the Natal Moon** is called *Dhaiya* or *Kantaka / Ashtama Sani*.
- **Honest framing:** Never use Sade Sati to frighten a seeker. Explain that its actual experience depends heavily on the running **Mahadasa-Antardasa**, the **Ashtakavarga bindus** in those three signs, and the Moon's natal strength. Often people achieve their most enduring career milestones through disciplined effort during Sade Sati.

---

## 6. Ashtakavarga (The Eight-Source Point System)

Ashtakavarga (Charak Ch. XXX, BPHS Ch. 66–72) quantifies how supported each of the 12 signs is by the **7 planets + the Lagna** (8 reference points, hence *Ashta-varga*).

### Bhinnashtakavarga (BAV) Benefic Bindu Table
Each planet receives 1 benefic point (*bindu* / *rekha*) in the houses listed below, counted from each of the 8 reference bodies in the natal chart:

| Planet's BAV | Total Bindus | Houses from Sun | From Moon | From Mars | From Mercury | From Jupiter | From Venus | From Saturn | From Lagna |
|---|---|---|---|---|---|---|---|---|---|
| **Sun** | **48** | 1,2,4,7,8,9,10,11 | 3,6,10,11 | 1,2,4,7,8,9,10,11 | 3,5,6,9,10,11,12 | 5,6,9,11 | 6,7,12 | 1,2,4,7,8,9,10,11 | 3,4,6,10,11,12 |
| **Moon** | **49** | 3,6,7,8,10,11 | 1,3,6,7,10,11 | 2,3,5,6,9,10,11 | 1,3,4,5,7,8,10,11 | 1,4,7,8,10,11,12 | 3,4,5,7,9,10,11 | 3,5,6,11 | 3,6,10,11 |
| **Mars** | **39** | 3,5,6,10,11 | 3,6,11 | 1,2,4,7,8,10,11 | 3,5,6,11 | 6,10,11,12 | 6,8,11,12 | 1,4,7,8,9,10,11 | 1,3,6,10,11 |
| **Mercury** | **54** | 5,6,9,11,12 | 2,4,6,8,10,11 | 1,2,4,7,8,9,10,11 | 1,3,5,6,9,10,11,12 | 6,8,11,12 | 1,2,3,4,5,8,9,11 | 1,2,4,7,8,9,10,11 | 1,2,4,6,8,10,11 |
| **Jupiter** | **56** | 1,2,3,4,7,8,9,10,11 | 2,5,7,9,11 | 1,2,4,7,8,10,11 | 1,2,4,5,6,9,10,11 | 1,2,3,4,7,8,10,11 | 2,5,6,9,10,11 | 3,5,6,12 | 1,2,4,5,6,7,9,10,11 |
| **Venus** | **52** | 8,11,12 | 1,2,3,4,5,8,9,11,12 | 3,5,6,9,11,12 | 3,5,6,9,11 | 5,8,9,10,11 | 1,2,3,4,5,8,9,10,11 | 3,4,5,8,9,10,11 | 1,2,3,4,5,8,9,11 |
| **Saturn** | **39** | 1,2,4,7,8,10,11 | 3,6,11 | 3,5,6,10,11,12 | 6,8,9,10,11,12 | 5,6,11,12 | 6,11,12 | 3,5,6,11 | 1,3,4,6,10,11 |

- **Sarvashtakavarga (SAV)** = sum of all 7 BAVs per sign. Grand total across all 12 signs is always **337 bindus** (average **28 bindus** per sign).
- **Reading SAV:** A sign/house with **28+ bindus** is well-supported; **30+ bindus** is strong; **below 25 bindus** requires extra effort. A classical benchmark welcomes a rising ladder from the 10th (effort/karma) to the 11th (gains/laabha) and fewer bindus in the 12th (expenditure) than the 11th.
- **Reading BAV:** In a planet's individual BAV (0 to 8 bindus per sign), **4 bindus** is neutral/average, **5–8 bindus** is strong for transits and dasha effects in that sign, and **0–3 bindus** is weak.
- **Kakshya (Sub-division of $3^\circ45'$):** Each $30^\circ$ sign is divided into 8 *Kakshyas* of $3^\circ45'$ each, ruled in fixed orbital order from slowest to fastest: **Saturn, Jupiter, Mars, Sun, Venus, Mercury, Moon, Lagna**. When a transiting planet passes through a Kakshya whose lord contributed a bindu in that planet's BAV, the sub-window is supportive.

---

## 7. Sudarshana Chakra (Triple-Lagna Synthesis)

Described in BPHS Ch. 65 and Charak Ch. XXXI:
- Draw three concentric 12-house charts aligned so that:
  - Inner ring 1st house = **Natal Lagna** (Body / Self)
  - Middle ring 1st house = **Chandra Lagna** (Natal Moon sign — Mind / Emotions)
  - Outer ring 1st house = **Surya Lagna** (Natal Sun sign — Soul / Vitality)
- Every house (1st through 12th) is thus a **composite of three signs** (e.g., the composite 7th house combines the 7th from Lagna, the 7th from Moon, and the 7th from Sun).
- **Convergence principle:** When a house is occupied or aspected by benefics across **all three rings** (from Lagna, Moon, and Sun simultaneously), its promise is unmistakable. When one ring is afflicted and two are supported, the outcome is mixed and moderated.
- **Sudarshana Dasa (Annual Progression):** Each year of life advances the progression by one house from the Lagna (Year 1 = 1st house, Year 2 = 2nd house, ..., Year 13 = 1st house again), subdivided into 12 months of 1 month per house.

---

## 8. Medical Astrology (*Roganirnaya*) & the Honesty Guardrail

> **Honesty Guardrail:** Teach the symbolic correspondence between grahas, rasis, bhavas, and the human body (*Kalapurusha*) as traditional Ayurvedic-Jyotisha theory. **Never diagnose a disease, predict illness, or offer medical advice from a birth chart.** Always direct health questions to qualified physicians.

As classical theory (Charak Ch. XXIV):
- **Tridosha mapping of the Grahas:**
  - **Pitta (fire/bile):** Sun, Mars
  - **Vata (wind/nervous):** Saturn, Rahu (and airy Mercury/Venus partly)
  - **Kapha (water/phlegm):** Moon, Venus, Jupiter
  - **Tridosha (mixed):** Mercury
- **Dhatus (seven body tissues):** Sun = Asthi (bones); Moon = Rakta (blood/plasma); Mars = Majja (marrow); Mercury = Twak (skin); Jupiter = Meda (fat/adipose); Venus = Shukra (reproductive tissue); Saturn = Snayu/Mamsa (muscles/nerves/sinews).
- **Houses of health:** The 1st house (overall constitution), 6th house (acute illness), 8th house (chronic/long-term vulnerability), and 12th house (hospitalization/confinement).
