---
name: "rubric.cloud — Corporate White & Slate"
description: "A crisp, white-dominant corporate cloud workspace design system for educators refining course outcomes, pairing pure white surfaces and sleek sans-serif typography with restrained slate-ink actions and whisper-soft gradient accents."
---

## Overview

**rubric.cloud** is a sleek, corporate cloud workspace designed for university faculty, K-12 teachers, and curriculum leads who refine, align, and update course learning outcomes. Inspired by Notion's crisp white document workspace and Sarvam's structured enterprise clarity, the system pairs pure white card surfaces and subtle hairline gray borders with tasteful, multi-color **northern-lights** gradient washes along the top and bottom edges of UI containers.

The aesthetic is **Rounded Corporate Minimalist with Northern-Lights Edge Gradients**: distinctly white canvas, generous rounded corners and pill controls, subtle gray hairline borders (no black borders), solid ink/white buttons (no button gradients), and soft aurora-inspired multi-color gradients (mint, ocean blue, lavender, and warm coral) fading cleanly into pure white.

## Colors

The palette is **white-dominant with northern-lights pastel accents**: pure white (`#FFFFFF`) card surfaces framed by subtle `light-outline-variant` (`#E5E7EB`) borders, accented by tasteful multi-color aurora gradient washes at the top or bottom of cards, active rows, and table headers—blending soft mint (`#D1FAE5`), ocean sky (`#BAE6FD`), lavender (`#DDD6FE`), and warm coral (`#FED7AA`) into `#FFFFFF`.

- **No Button Gradients:** Keep all `<button>` fills solid (`light-primary` `#111827` or pure white `#FFFFFF` with `light-outline-variant` border).
- **Northern-Lights Edge Washes:** Apply multi-color aurora gradients only as subtle background washes at the top or bottom edges of cards, active outcome rows, and table headers.
- **Semantic Status:** `success` and `success-container` indicate aligned outcomes; `error` indicates unmapped standards.

```yaml
colors:
  primary-tint: "#F1F5F9"
  secondary-tint: "#E0F2FE"
  success: "#15803D"
  on-success: "#FFFFFF"
  success-container: "#F0FDF4"
  on-success-container: "#166534"
  light:
    primary: "#111827"
    on-primary: "#FFFFFF"
    primary-container: "#1E293B"
    on-primary-container: "#FFFFFF"
    secondary: "#334155"
    on-secondary: "#FFFFFF"
    secondary-container: "#F1F5F9"
    on-secondary-container: "#1E293B"
    tertiary: "#0369A1"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#E0F2FE"
    on-tertiary-container: "#0C4A6E"
    error: "#B91C1C"
    on-error: "#FFFFFF"
    error-container: "#FEF2F2"
    on-error-container: "#991B1B"
    background: "#FFFFFF"
    on-background: "#111827"
    surface: "#FFFFFF"
    surface-dim: "#F3F4F6"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F9FAFB"
    surface-container: "#F3F4F6"
    surface-container-high: "#E5E7EB"
    surface-container-highest: "#D1D5DB"
    on-surface: "#111827"
    surface-variant: "#F1F5F9"
    on-surface-variant: "#4B5563"
    outline: "#6B7280"
    outline-variant: "#E5E7EB"
    inverse-surface: "#111827"
    inverse-on-surface: "#F9FAFB"
    inverse-primary: "#E5E7EB"
  dark:
    primary: "#F9FAFB"
    on-primary: "#111827"
    primary-container: "#1F2937"
    on-primary-container: "#F9FAFB"
    secondary: "#CBD5E1"
    on-secondary: "#0F172A"
    secondary-container: "#1E293B"
    on-secondary-container: "#F1F5F9"
    tertiary: "#A5B4FC"
    on-tertiary: "#1E1B4B"
    tertiary-container: "#312E81"
    on-tertiary-container: "#E0E7FF"
    error: "#FCA5A5"
    on-error: "#7F1D1D"
    error-container: "#991B1B"
    on-error-container: "#FEE2E2"
    background: "#0B0F17"
    on-background: "#F3F4F6"
    surface: "#0B0F17"
    surface-dim: "#0B0F17"
    surface-bright: "#1F2937"
    surface-container-lowest: "#070A10"
    surface-container-low: "#111827"
    surface-container: "#161E2E"
    surface-container-high: "#1F2937"
    surface-container-highest: "#374151"
    on-surface: "#F3F4F6"
    surface-variant: "#1E293B"
    on-surface-variant: "#9CA3AF"
    outline: "#6B7280"
    outline-variant: "#374151"
    inverse-surface: "#F9FAFB"
    inverse-on-surface: "#111827"
    inverse-primary: "#111827"
```

## Typography

**Plus Jakarta Sans** (`600` weight) provides clean, corporate sans-serif display and section headings. **Inter** handles all workspace UI, outcome statements, and body copy with crisp legibility. **Outfit** (`500` weight) is used specifically for sleek, sentence-case table headers instead of all-caps block letters. **JetBrains Mono** renders tabular figures where needed.

Every display and headline level above `32px` defines a `-mobile` counterpart.

```yaml
typography:
  display-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 38px
    fontWeight: 600
    lineHeight: 44px
    letterSpacing: -0.6px
  display-lg-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.3px
  headline-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 30px
    fontWeight: 600
    lineHeight: 36px
    letterSpacing: -0.4px
  headline-lg-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 24px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.2px
  headline-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 21px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: -0.2px
  title-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.1px
  title-md:
    fontFamily: "Inter"
    fontSize: 15px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

The workspace uses a **Focused Document Canvas** centered at `max-w-6xl` (`1152px`) on desktop (`1280px+`) with generous `32px`–`48px` vertical section rhythm and `24px` horizontal page gutters. Multi-column comparison cards and pricing tiers use CSS Grid (`grid-cols-1 md:grid-cols-2` and `lg:grid-cols-3`) with `gap-*` spacing and collapse cleanly to single-column stacks on mobile.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **Pure White Surfaces, Rounded Corners, Subtle Gray Hairline Borders, and Northern-Lights Edge Gradients**. All cards, outcome rows, secondary buttons, and rounded comparison tables sit on pure white `light-surface-container-lowest` (`#FFFFFF`) framed by subtle `1px` gray hairline borders (`light-outline-variant` `#E5E7EB`)—never black borders. Emphasis is conveyed through tasteful multi-color northern-lights gradient washes along the top or bottom edges of featured containers.

## Shapes

**Soft Rounded Pill & Card Geometry**: generous `20px` (`rounded-lg`) and `28px` (`rounded-xl`) corners for workspace cards, rounded outcome rows, and pricing containers, `16px` (`rounded-md`) for inner callouts, `12px` (`rounded`) for compact containers, and `9999px` (`rounded-full`) for all primary/secondary buttons, segmented tabs, and status pills.

```yaml
rounded:
  sm: 8px
  DEFAULT: 12px
  md: 16px
  lg: 20px
  xl: 28px
  full: 9999px
```

## Motion & Micro-interaction

Motion is calm and deliberate. Interactive buttons, outcome rows, and billing toggles respond within `120ms` (`ease-out`), while tab panels and inline diff previews settle over `220ms`. Only `transform`, `opacity`, and color properties animate; nothing loops or pulses decoratively.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **No Black Borders Anywhere (Strict Rule):** Never use black borders (`light-primary` `#111827`) on cards, outcome rows, buttons, or tables—not even for emphasis. Use subtle hairline gray borders (`light-outline-variant` `#E5E7EB`) consistently.
- **Northern-Lights Edge Gradients & Pop of Color (Strict Rule):** Add tasteful, multi-color northern-lights gradient washes (blending soft aurora mint, ocean sky, lavender, and warm coral into `#FFFFFF`) at the top or bottom edges of cards, active rows, and table headers. Never apply gradients to buttons.
- **Rounded Comfortable Tables (Strict Rule):** Avoid standard flat spreadsheet tables. Present selectable outcome lists as comfortable rounded card/pill rows and comparison tables inside clean, unbroken rounded containers (`rounded-xl`) with subtle `light-outline-variant` borders and generous padding.
- **No Icons Inside Buttons (Strict Rule):** All `<button>` elements—including primary/secondary CTAs, header actions, and tab/toggle buttons—must be strictly text-only. Never place icons inside buttons.
- **No Block-Letter Titles or All-Caps Headers (Strict Rule):** Use sentence case for all headings, table headers, and card labels (never `uppercase` block letters). Use `Outfit` (`500` weight) for sleek sentence-case table headers, and `Plus Jakarta Sans` (`600` weight) with `Inter` (`400`–`600`) for the rest of the workspace.
- **No Decorative Info Chips (Strict Rule):** Do not place pill chips or status tags in card corners or inside data tables.
- **No Redundant Descriptive Text (Strict Rule):** Do NOT add descriptive metadata or eyebrow lines above headers (such as course/lead/date lines above page titles or category eyebrows above card titles), do NOT add explanatory subtitle paragraphs below self-explanatory section headers, and do NOT add summary or percentage-score footers below cards (such as `Average Alignment Confidence 58%`). Keep copy minimal, direct, and strictly functional.
- **No Monospace Codes in UI Copy or Tables (Strict Rule):** Do NOT display monospace course or outcome codes (`ENG-110`, `CLO-101`, `ELA-11.1`) in tables, card headers, or body text, and do NOT include a `Code` column in outcome tables. Present outcomes in plain, readable prose.
- **Clean Header Brand & Actions (Strict Rule):** Do NOT place trailing slash/code/term metadata next to the brand mark (`rubric.cloud`), and do NOT place inline percentage/alignment status indicators (such as `86% Aligned`) in the top navigation bar or beside primary action buttons.
- **Tone of voice:** Scholarly, clear, and practical—written for busy faculty and K-12 curriculum leads. Avoids marketing buzzwords ("Reimagine", "Seamlessly", "Elevate").
- **Capitalisation:** Sentence case for headings, buttons, and table headers.
- **Button and action labels:** Action-outcome verbs (`Apply Refined Outcome`, `Compare Workflows`, `Start Department Trial`, `Export Syllabus`).
- **Numbers and metrics:** Always use `tabular-nums` for pricing figures.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-secondary`, `button-tertiary`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Table** → `@components/table.html` — `table-standard`, `table-interactive`, `table-selectable`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`
