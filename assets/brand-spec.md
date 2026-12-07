# FORMA — Brand & Visual Identity Specification

**Name:** FORMA  
**Tagline:** *Universal image conversion, stripped to essentials.*  
**Aesthetic:** Minimal Monochrome — pure black, white, and neutral grays, zero ornament.

---

## 1. Logo Mark — Interlocking F-Monogram

Built from **3 architectural bars** on a strict `512 × 512` grid:
- **Spine Bar:** `64px` wide vertical column (`x=136, y=104..408`)
- **Upper Bar:** `64px` tall horizontal beam (`x=136..376, y=104..168`)
- **Middle Bar:** `56px` tall stepped beam (`x=220..344, y=224..280`) separated by a `20px` architectural gap (`x=200..220`) with a subtle tonal interlock (`#D4D4D4` on dark, `#525252` on light)

### Files
| Asset | Purpose |
| :--- | :--- |
| `assets/forma-logo.svg` | Primary vector mark (dark tile) |
| `assets/forma-logo-light.svg` | Transparent vector mark for light surfaces |
| `assets/forma-logo.png` | `1024 × 1024` high-res raster mark |
| `assets/forma-icon.png` | `512 × 512` desktop app icon |
| `assets/forma.ico` | Multi-size Windows icon (`16, 24, 32, 48, 64, 128, 256`) |
| `assets/readme-hero.png` | `1280 × 640` README & GitHub social preview banner |

---

## 2. Color Palette (Minimal Monochrome)

### Dark Theme (Default)
| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--bg-primary` | `#0A0A0A` | Main window background |
| `--bg-surface` | `#141414` | Cards, panels, input wells |
| `--bg-elevated` | `#1C1C1C` | Hover states, dropdowns |
| `--border-subtle` | `#262626` | 1px hairlines, dividers |
| `--border-strong` | `#404040` | Focus rings, active outlines |
| `--text-primary` | `#FAFAFA` | Headings, primary labels |
| `--text-secondary` | `#A3A3A3` | Captions, metadata |
| `--text-muted` | `#525252` | Placeholders, disabled text |
| `--accent-solid` | `#FAFAFA` | Primary CTA fill (with `#0A0A0A` text) |

### Light Theme
| Token | Hex | Usage |
| :--- | :--- | :--- |
| `--bg-primary` | `#FAFAFA` | Main window background |
| `--bg-surface` | `#FFFFFF` | Cards, panels |
| `--border-subtle` | `#E5E5E5` | 1px hairlines |
| `--text-primary` | `#0A0A0A` | Headings, primary labels |
| `--text-secondary` | `#525252` | Captions, metadata |
| `--accent-solid` | `#0A0A0A` | Primary CTA fill (with `#FAFAFA` text) |

---

## 3. Typography

- **UI / Headings:** `Segoe UI` (Windows), `Inter`, `-apple-system`, `sans-serif`
  - Wordmark: Uppercase, wide tracking (`+0.18em`), SemiBold/Bold
  - Section headers: `11px`–`12px` uppercase, `+0.08em` tracking, `--text-secondary`
- **Paths / Formats / Logs:** `Cascadia Mono`, `JetBrains Mono`, `Consolas`, `monospace`
