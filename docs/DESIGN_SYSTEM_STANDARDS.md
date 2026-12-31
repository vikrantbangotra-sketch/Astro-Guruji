# Gajkesari Design System Standards (Primer, Carbon & WCAG 2.2)

This specification codifies the spacing, container width, fluid typography, and readability standards applied across `static/css/fluidic_sanctum.css`, `static/website.html`, `static/index.html`, `static/acharya.html`, and `static/legal.html`.

## Authentic Open Source References
1. **GitHub Primer Primitives (`github.com/primer/primitives`):** Base 4px/8px sizing scale (`--base-size-4`, `--base-size-8`, `--base-size-16`, `--base-size-24`, `--base-size-32`, `--base-size-48`), `rem` typography for browser zoom fidelity, and `<= 80ch` body measure.
2. **IBM Carbon Design System (`github.com/carbon-design-system/carbon`):** `@carbon/layout` 8px mini unit spacing progression (`$spacing-01` through `$spacing-10`), `@carbon/grid` constrained desktop container widths to prevent horizontal desert sprawl on ultrawide monitors, and `@carbon/type` productive vs. expressive fluid scale.
3. **W3C WCAG 2.2 AA/AAA (`w3.org/TR/WCAG22`):** Minimum `4.5:1` contrast for normal copy, `>= 44x44px` interactive targets, `1.5` body line height, and `60ch` to `72ch` optimal reading measure.

## 1. 8px Spacing Grid Tokens
| Token | Value | Usage |
| :--- | :--- | :--- |
| `--fl-space-1` | `4px` (`0.25rem`) | Micro icon gap, tight chip inner offset |
| `--fl-space-2` | `8px` (`0.5rem`) | Inline pill spacing, compact element pairs |
| `--fl-space-3` | `16px` (`1rem`) | Standard control gap, mobile side margin |
| `--fl-space-4` | `24px` (`1.5rem`) | Card padding, Bento column gutter, section gap |
| `--fl-space-5` | `32px` (`2rem`) | Major stage separation, dial to scrubber gap |
| `--fl-space-6` | `48px` (`3rem`) | Hero rhythm and major vertical section break |

## 2. Full Bleed Backdrop + CRED Architectural Full Span Frame
* **Backdrop (`#sanctumStarCanvas`):** Always `100vw x 100vh` fixed edge to edge so the Milky Way nebula fills any monitor seamlessly.
* **Architectural Outer Gutter (`--fl-edge-gutter: clamp(28px, 5.5vw, 124px)`):** Modeled directly on `https://cred.club/` (`82%` to `90%` viewport span with outer anchored edge padding). `.web-grid`, `#webTopBar`, and `#gatewayView` span **`89%` to `90.3%`** of the viewport width (`1,282px` at `1440px`, `1,709px` at `1920px`, `2,312px` at `2560px`) instead of squeezing into a narrow center column.

## 3. Monumental Fluid Root & Component Typography Scale
| Viewport | Root `html` | Hero H1 Display | Body Copy | Nav Icon | Navagraha Medallion | 24h Moving Dial |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Mobile (`390x844`) | `16px` | `32px` | `16px` | `25px` | `56px` | `216px` |
| Desktop (`1440x900`) | `16.0px` | `39.6px` | `16.8px` | `27px` | `75px` | `266px` |
| Full HD (`1920x1080`) | `19.8px` | `52.8px` | `20.8px` | `36px` | `100px` | `324px` |
| Ultrawide (`2560x1080`) | `23.0px` | `70.4px` | `24.2px` | `36px` | `114px` | `324px` |

* **Minimum Readable Floor:** All form inputs stay `>= 1rem` (`16px+`) and all UI labels stay `>= 0.85rem` across every desktop viewport, with wide `0.22em` uppercase eyebrows paired against tight display headlines.
