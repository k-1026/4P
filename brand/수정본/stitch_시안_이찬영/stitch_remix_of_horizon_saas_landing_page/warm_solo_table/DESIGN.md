---
name: Warm Solo Table
colors:
  surface: '#fff8f6'
  surface-dim: '#e7d7d2'
  surface-bright: '#fff8f6'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#fff1ec'
  surface-container: '#fbeae5'
  surface-container-high: '#f5e5e0'
  surface-container-highest: '#f0dfda'
  on-surface: '#221a17'
  on-surface-variant: '#59413c'
  inverse-surface: '#382e2b'
  inverse-on-surface: '#feede8'
  outline: '#8c716b'
  outline-variant: '#e0bfb8'
  surface-tint: '#ac331b'
  primary: '#a93119'
  on-primary: '#ffffff'
  primary-container: '#cb492f'
  on-primary-container: '#fffbff'
  inverse-primary: '#ffb4a4'
  secondary: '#8e4e1a'
  on-secondary: '#ffffff'
  secondary-container: '#ffab6f'
  on-secondary-container: '#783d09'
  tertiary: '#48624d'
  on-tertiary: '#ffffff'
  tertiary-container: '#607b65'
  on-tertiary-container: '#f6fff4'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#ffdad3'
  primary-fixed-dim: '#ffb4a4'
  on-primary-fixed: '#3e0500'
  on-primary-fixed-variant: '#8b1b05'
  secondary-fixed: '#ffdcc6'
  secondary-fixed-dim: '#ffb785'
  on-secondary-fixed: '#301400'
  on-secondary-fixed-variant: '#703703'
  tertiary-fixed: '#cceacf'
  tertiary-fixed-dim: '#b1ceb4'
  on-tertiary-fixed: '#072010'
  on-tertiary-fixed-variant: '#334d39'
  background: '#fff8f6'
  on-background: '#221a17'
  surface-variant: '#f0dfda'
typography:
  headline-xl:
    fontFamily: Plus Jakarta Sans
    fontSize: 40px
    fontWeight: '700'
    lineHeight: 48px
    letterSpacing: -0.02em
  headline-xl-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 30px
    fontWeight: '700'
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '700'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 22px
    fontWeight: '600'
    lineHeight: 30px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 26px
  body-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 17px
    fontWeight: '400'
    lineHeight: 26px
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 23px
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 19px
  label-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 14px
    fontWeight: '600'
    lineHeight: 20px
    letterSpacing: 0.01em
  label-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.02em
  label-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.03em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-md: 1.5rem
  gutter-lg: 2rem
  margin: 1.25rem
  margin-md: 2rem
  margin-lg: 3rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

## Brand & Style

This design system is tailored for solo diners (*honbap*), celebrating the peaceful ritual of eating alone without friction, hesitation, or self-consciousness. The emotional objective is radical comfort: entering the interface should feel like pulling back the noren curtain of an intimate neighborhood eatery on a brisk evening—steamy, grounded, gentle, and utterly accepting.

The design philosophy blends **Japanese warm-minimalism** (folk craft warmth, honest materiality, deliberate negative space) with **soft modern tactile design**. It rejects the hurried, sterile efficiency of typical delivery and reservation interfaces in favor of calm pacing, generous whitespace, and organic softness. 

Visual characteristics include:
- Softened contours (pill counters, deeply radiused containers) that eliminate sharp, stressful edges.
- Unhurried spatial composition mimicking a quiet wooden counter seat with dedicated personal space.
- Atmospheric warmth using layered oatmeal, cream, and ceramic tones rather than stark clinical whites.
- Non-judgmental, pressure-free visual cues (e.g., solo booth indicators, single-portion tags, quiet-friendly ambience indicators).

## Colors

The palette is rooted in kiln-fired pottery, toasted grains, and simmering broths. It avoids synthetic, overly vibrant hues in favor of natural, appetizing warmth.

- **Primary (`#D95338`)**: Persimmon Clay. Warm, grounded terracotta that provides decisive call-to-action prominence without the alarming urgency of generic red.
- **Secondary (`#E8985E`)**: Roasted Honey. A soothing amber-peach tone used for secondary actions, highlight ribbons, and warm rating indicators.
- **Tertiary (`#7E9A82`)**: Dried Sage. A muted herb-green accent reserved for dietary badges, quiet-dining indicators, and serene micro-states.
- **Neutral (`#2D2421`)**: Roast Espresso. A deep, rich brown-charcoal that provides high contrast against oatmeal backgrounds without the harshness of pure `#000000`.

### Surface & Canvas Tones
- **Base Canvas**: Oatmeal Cream (`#FAF7F2`) serves as the foundational view.
- **Surface Elevation**: Steamed Rice Warm White (`#FFFFFF`) for elevated cards and sheets, contrasted gently against Toasted Linen (`#F5EFE6`) for inset panels and recessed states.
- **Subtle Muted Text**: Roasted Husk (`#7A6B65`) ensures AAA readability for secondary details, timestamps, and metadata.

## Typography

The typographic hierarchy is set in **Plus Jakarta Sans**, offering geometric clarity softened by friendly terminals and open apertures. 

- Headings balance assertive weights (600 and 700) with slight negative tracking to give diner titles, dish names, and comforting slogans an intimate, crafted presence.
- Body sizes lean slightly larger than traditional utility applications (`15px` for default body, `17px` for generous reading) paired with airy line-heights (`1.5` to `1.55`) to facilitate calm scanning while holding a smartphone with one hand at a counter.
- Labels maintain crisp legibility with slightly expanded letter-spacing to clearly communicate portion sizes, bar seat counts, and dietary notes.

## Layout & Spacing

The layout model is designed around personal breathing room. Spacing rules prevent dense visual clutter, echoing a tidy, spacious single-seat counter with room for an individual tray, utensils, and personal space.

- **Mobile (< 768px)**: Fluid, single-column feed. Outer margin is `1.25rem` (`margin`) to maximize tap ergonomics and thumb travel. Inter-card gap is consistent at `1rem` (`space-md`). Bottom navigation bars and floating action trays include extra safe-area padding (`space-lg`) to prevent cramped interactions.
- **Tablet (768px – 1024px)**: 8-column fluid grid with `1.5rem` gutters (`gutter-md`) and `2rem` outer margins (`margin-md`). Content splits naturally into a browsing panel (e.g., filtered spots) and detail drawer.
- **Desktop (> 1024px)**: Centered layout constrained to a maximum width of `1180px` over a 12-column grid. Generous side gutters (`gutter-lg`) frame the content softly, maintaining the warm feel of a boutique guidebook rather than an endless enterprise directory.

## Elevation & Depth

Visual hierarchy avoids abrupt dark shadows, cold ambient drop-offs, and stark dividers. Depth is expressed through **tonal stacking** and **warm ambient halos**.

1. **Flat Base**: The lowest tier rests on Oatmeal Canvas (`#FAF7F2`). Inset segments, filter bars, and secondary backgrounds use Toasted Linen (`#F5EFE6`) with zero shadow.
2. **Elevated Surfaces (Cards, Modules)**: Pure white cards (`#FFFFFF`) rise against the oatmeal background using a soft, low-contrast diffuse shadow tinted with warm umber:
   - Offset: `0px 4px 16px`
   - Color: `rgba(45, 36, 33, 0.05)`
3. **Floating Overlays (Action Drawers, Popovers, Modals)**: Bottom sheets and floating filters employ a layered warm drop shadow:
   - Primary: `0px 12px 32px rgba(45, 36, 33, 0.08)`
   - Secondary contact edge: `0px 2px 6px rgba(45, 36, 33, 0.04)`
   - Backdrop: `rgba(45, 36, 33, 0.35)` with an 8px gaussian blur to softly obscure background distraction.
4. **Dividers**: When borders are needed, omit pure black or gray rules. Use low-contrast warm outlines (`rgba(45, 36, 33, 0.08)`) with zero outer stroke blur.

## Shapes

The shape system expresses organic, hand-turned ceramics. Sharp corners are entirely forbidden as they evoke corporate coldness and tension.

- **Core Components (Cards, Panels)**: Use `1rem` (16px) corner radiuses (`rounded-lg`) for standard cards, and `1.5rem` (24px, `rounded-xl`) for featured dining cards and modal sheets.
- **Interactive Pills (Buttons, Status Badges, Chips)**: Use full-radius pill styling (`9999px`) for interactive buttons, toggle chips, and search bars. This provides an inviting, finger-friendly shape that invites gentle taps.
- **Media & Images**: Food photography and restaurant interior crops always carry a minimum of `1rem` corner rounding, often nested inside `1.5rem` container shells to maintain concentric geometry.

## Components

### Buttons
- **Primary Button**: Solid Persimmon Clay (`#D95338`) background with pure white text. Fully rounded pill shape (`9999px`), `1rem` vertical and `1.5rem` horizontal padding. Shadow: `0px 4px 12px rgba(217, 83, 56, 0.25)`. Pressed state scales slightly down to `0.98` with darkened tone (`#C2452D`).
- **Secondary Button**: Pale Honey wash (`#FBEFE3`) background with Roasted Honey text (`#B8672D`). Soft pill silhouette, borderless.
- **Ghost / Tertiary Button**: Transparent background with Roast Espresso text (`#2D2421`). Active state renders a subtle Oatmeal wash (`#F5EFE6`).

### Chips & Filters
- **Standard Filter Chip**: Oatmeal pill container (`#F5EFE6`), `0.5rem` vertical and `1rem` horizontal padding, Roast Espresso typography (`label-md`).
- **Selected Filter Chip**: Clay Persimmon (`#D95338`) fill with crisp white text.
- **Solo Friendly Badges**: Soft Sage Green wash (`#EDF2EE`) with deep Sage text (`#3F5C44`) and a subtle 1px border (`#C5D6C8`), signaling features like "Counter Seats Only", "Single Servings", or "Silent Ordering".

### Cards
- **Diner Profile Card**: White surface (`#FFFFFF`) with `1.5rem` corner radius and warm ambient shadow. Features an edge-padded photo with `1rem` rounding, followed by clear single-seat availability tags, walking distance, and a "Solo Comfort Score" marked by a honey-warm heart icon.
- **Menu Item Card**: Minimalist row layout featuring soft item photo on the right (`0.75rem` rounding), dish name in `headline-sm`, portion notes in `body-sm` (`#7A6B65`), and single-portion pricing in `label-lg`.

### Input Fields & Controls
- **Search Bar**: Generously sized pill input with warm linen background (`#F5EFE6`), zero harsh border, leading warm espresso search icon, and cozy placeholder text: *"Find a quiet table for one..."* Focused state transitions background to pure white with a `2px` focus ring in Persimmon Clay (`#D95338`).
- **Checkboxes & Radios**: Custom organic shapes. Radios transition from a warm ceramic border (`#D6CAC4`) to a filled Persimmon disc containing a smooth white center dot.

### Lists & Dividers
- Lists employ generous item padding (`space-md` top and bottom) with hairline dividers in `#EFE8DE`. Never truncate dish descriptions aggressively; allow gentle 2-line wraps with generous line height.

### Specialized Solo Dining Components
- **Counter Seat Map**: A dedicated seating schematic rendering bar seats as warm pill stools, indicating currently occupied, available, and reserved single spots.
- **Noise & Vibe Indicator**: A soothing meter utilizing Sage Green (`#7E9A82`) and Honey (`#E8985E`) depicting sound levels: "Peaceful & Quiet", "Light Murmur", or "Lively Bistro".