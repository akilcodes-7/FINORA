# FINORA — TYPOGRAPHY IDENTITY UPGRADE REPORT
## Phase 1: Product Font System ("IBM Plex Sans + IBM Plex Mono")

**Date**: 2026-11-28  
**Scope**: Global typography system upgrade across the FINORA frontend (no layout, chart, card, or backend logic redesign).

---

## 1. Previous Font Configuration

- **`frontend/src/app/layout.tsx`**: Loaded `Plus_Jakarta_Sans` via `next/font/google` (`--font-jakarta`).
- **`frontend/src/app/globals.css`**: Included a runtime external `@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:...')` and hardcoded `font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;`.
- Several Dashboard financial figures used `font-extrabold` (`800`), which triggered synthetic bolding when the font weight was not natively matched.

---

## 2. New Font Configuration & Loading Method

- **Self-Hosted Local Packages** (zero runtime external Google Fonts requests):
  - Installed `@fontsource/ibm-plex-sans` (weights `400`, `400-italic`, `500`, `600`, `700`; `font-display: swap`).
  - Installed `@fontsource/ibm-plex-mono` (weights `400`, `500`, `600`; `font-display: swap`).
- **Root Layout (`frontend/src/app/layout.tsx`)**: Imports the self-hosted `@fontsource` CSS weights directly so Next.js bundles `.woff2` files into `.next/static/media` across initial render, route transitions, refresh, authenticated views, and both light/dark themes.
- **Global Inheritance (`frontend/src/app/globals.css`)**:
  - Removed the external `fonts.googleapis.com` `@import`.
  - Configured `--font-sans` (`"IBM Plex Sans", ...`) across `body`, `button`, `input`, `select`, `textarea`, `table`, and Recharts SVG elements (`.recharts-wrapper`, `.recharts-text`, `.recharts-legend-item-text`).
  - Configured `--font-mono` (`"IBM Plex Mono", ...`) exclusively for `code`, `pre`, and `.font-mono` (transaction narrations, reference IDs, provenance/diagnostic identifiers).
  - Enforced `font-variant-numeric: tabular-nums; font-feature-settings: "tnum" 1;` on `.tabular-nums` and `.recharts-text`.

---

## 3. Typography Tokens (`frontend/src/app/globals.css`)

| Token / Class | Size | Weight | Usage |
|---|---:|---:|---|
| `--text-page-title` / `.finora-page-title` | `1.75rem` (28px) | `600` | Main page titles |
| `--text-figure-primary` / `.finora-figure-primary` | `2.5rem` (40px) | `700` | Primary financial figure (tabular-nums) |
| `--text-section-title` / `.finora-section-title` | `1.125rem` (18px) | `600` | Section titles |
| `--text-card-title` / `.finora-card-title` | `1rem` (16px) | `600` | Card / component titles |
| `--text-body` / `.finora-body` | `0.9375rem` (15px) | `400` | Body copy |
| `--text-supporting` / `.finora-supporting` | `0.8125rem` (13px) | `400` | Supporting descriptions |
| `--text-meta` / `.finora-meta` | `0.75rem` (12px) | `500` | Interface labels & technical metadata |

---

## 4. Files Changed

- `frontend/package.json` & `frontend/package-lock.json` (added `@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`)
- `frontend/src/app/layout.tsx`
- `frontend/src/app/globals.css`
- `frontend/src/components/dashboard/FinancialSummaryHero.tsx` (`font-extrabold` → `font-bold` `700`)
- `frontend/src/components/dashboard/CashFlowChart.tsx` (`font-extrabold` → `font-bold` `700`)
- `frontend/src/components/dashboard/SpendingBreakdownChart.tsx` (`font-extrabold` → `font-bold` `700`)
- `frontend/src/components/dashboard/InsightOfThePeriod.tsx` (`font-extrabold` → `font-bold` `700`)
- `frontend/src/components/dashboard/DashboardSecondScroll.tsx` (`font-extrabold` → `font-semibold` `600`)

---

## 5. Build, Lint & Font Asset Verification

- **ESLint (`npx eslint` on all changed `.tsx` files)**: Exit code `0` — **0 errors, 0 warnings**.
- **Frontend Production Build (`npm run build`)**: Exit code `0` — Next.js 16.4.6 (Turbopack) + TypeScript check succeeded.
- **Bundled Font Assets**: Verified `ibm-plex-sans` and `ibm-plex-mono` `.woff2` files emitted directly into `frontend/.next/static/media`.
- **Screenshots**: Live Chrome DevTools screenshot capture remains unavailable in this session because Google Chrome is not running with remote debugging enabled (`DevToolsActivePort` not found).
