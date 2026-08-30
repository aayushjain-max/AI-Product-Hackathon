---
name: Nexus CRM Core
colors:
  surface: '#f8f9fa'
  surface-dim: '#d9dadb'
  surface-bright: '#f8f9fa'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f3f4f5'
  surface-container: '#edeeef'
  surface-container-high: '#e7e8e9'
  surface-container-highest: '#e1e3e4'
  on-surface: '#191c1d'
  on-surface-variant: '#464554'
  inverse-surface: '#2e3132'
  inverse-on-surface: '#f0f1f2'
  outline: '#767586'
  outline-variant: '#c7c4d7'
  surface-tint: '#494bd6'
  primary: '#4648d4'
  on-primary: '#ffffff'
  primary-container: '#6063ee'
  on-primary-container: '#fffbff'
  inverse-primary: '#c0c1ff'
  secondary: '#5a5e69'
  on-secondary: '#ffffff'
  secondary-container: '#dee2ef'
  on-secondary-container: '#60646f'
  tertiary: '#5148d7'
  on-tertiary: '#ffffff'
  tertiary-container: '#6a63f2'
  on-tertiary-container: '#020026'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#e1e0ff'
  primary-fixed-dim: '#c0c1ff'
  on-primary-fixed: '#07006c'
  on-primary-fixed-variant: '#2f2ebe'
  secondary-fixed: '#dee2ef'
  secondary-fixed-dim: '#c2c6d3'
  on-secondary-fixed: '#171c25'
  on-secondary-fixed-variant: '#424751'
  tertiary-fixed: '#e3dfff'
  tertiary-fixed-dim: '#c3c0ff'
  on-tertiary-fixed: '#100069'
  on-tertiary-fixed-variant: '#372abf'
  background: '#f8f9fa'
  on-background: '#191c1d'
  surface-variant: '#e1e3e4'
typography:
  display-lg:
    fontFamily: Inter
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 60px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 28px
    fontWeight: '600'
    lineHeight: 36px
  headline-md:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
  title-lg:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '500'
    lineHeight: 28px
  body-lg:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.05em
  caption:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  base: 8px
  xs: 4px
  sm: 12px
  md: 16px
  lg: 24px
  xl: 32px
  gutter: 24px
  margin-mobile: 16px
  margin-desktop: 40px
---

## Brand & Style
The design system for this product is built on a **Corporate / Modern** aesthetic, prioritizing clarity, efficiency, and professional trust. The brand personality is authoritative yet accessible, designed to feel like a high-performance engine for business operations.

The style utilizes a "Clean-Professional" approach: heavy emphasis on whitespace to reduce cognitive load, a disciplined color palette to signify hierarchy, and subtle depth markers to guide the user's eye through complex data environments. The visual language avoids decorative flourishes in favor of functional elegance, ensuring that the CRM remains unobtrusive during long hours of daily use.

## Colors
This design system uses a logic-driven color palette to differentiate between action, structure, and content.

- **Primary (#6366F1):** Used for primary actions, active states, and brand identifiers. It carries enough weight for accessibility while maintaining a modern "Indigo" tech feel.
- **Secondary (#EEF2FF):** A soft lavender wash used for high-surface area elements like selected row backgrounds, ghost buttons, or category chips.
- **Tertiary (#4338CA):** A deeper shade for hover states on primary elements and high-contrast text links.
- **Backgrounds:** The system uses `#F9FAFB` for the global canvas to reduce eye strain compared to pure white. Surfaces (cards/modals) use `#FFFFFF`.
- **Typography:** Headings use "Deep Charcoal" (#111827) for maximum contrast, while body copy uses "Medium Grey" (#4B5563) to establish a clear information hierarchy.

## Typography
The system relies exclusively on **Inter** to maintain a systematic, utilitarian, and highly legible interface. 

- **Scale:** A modular scale is used to ensure hierarchy in data-dense views. 
- **Headings:** Use a semi-bold weight (600) and slight negative letter-spacing to feel "tight" and professional.
- **Body:** Standardized at 14px for density in CRM tables, and 16px for prose or settings pages.
- **Labels:** Always use 600 weight and uppercase for small metadata to differentiate from standard body text.

## Layout & Spacing
The layout follows a **Fluid Grid** model with a strict 8px rhythmic baseline. 

- **Grid:** On desktop, use a 12-column grid with 24px gutters. Content should be contained within a maximum width of 1440px for dashboard views.
- **Density:** To balance "Generous White Space" with "CRM Utility," vertical spacing between unrelated sections should be `xl` (32px), while internal component spacing should stay within `md` (16px).
- **Mobile:** Transition to a 4-column grid with 16px margins. Complex data tables should utilize horizontal scrolling or card-view transformations.

## Elevation & Depth
This design system utilizes **Tonal Layers** combined with **Ambient Shadows** to create a sense of organized hierarchy.

- **Level 0 (Flat):** Main background surface.
- **Level 1 (Surface):** White cards used for content blocks. These feature a subtle `1px` border in `#E5E7EB` and a very soft shadow (Y: 1px, Blur: 3px, Opacity: 0.05).
- **Level 2 (Interactive):** Elements that are clickable or require focus (e.g., active inputs). Shadows increase in diffusion (Y: 4px, Blur: 6px, Opacity: 0.1).
- **Level 3 (Overlay):** Modals and dropdowns. These use a high-diffusion shadow with a slight indigo tint to anchor the element against the light background.

## Shapes
The shape language is consistently **Rounded**, reinforcing the modern SaaS feel.

- **Standard Components:** Buttons, input fields, and small cards use the `rounded` (0.5rem / 8px) token.
- **Large Components:** Main content containers and modals use the `rounded-lg` (1rem / 16px) token to appear more approachable.
- **Full Round:** Icons in circular containers or status badges use a "pill" shape (9999px).

## Components
- **Buttons:** 
  - *Primary:* Solid #6366F1 with white text. 8px radius.
  - *Secondary:* #EEF2FF background with #6366F1 text. No border.
  - *Tertiary/Ghost:* Transparent background, #4B5563 text, appearing on hover with a light grey fill.
- **Input Fields:** 
  - 8px corner radius. 1px border (#D1D5DB). On focus, the border changes to #6366F1 with a 2px soft outer glow (halo) in the secondary color.
- **Cards:** 
  - White background, 1px neutral border, 12px-16px padding. Used to group lead information or analytics widgets.
- **Chips/Badges:** 
  - Used for status (e.g., "Lead", "Closed"). Use a "Pill" shape with a background opacity of 15% of the status color and 100% opacity for the text.
- **Lists/Tables:** 
  - Clean rows with 1px bottom borders. No vertical grid lines. Hover state uses the Secondary color (#EEF2FF) at 50% opacity.
- **Additional CRM Components:** 
  - *Activity Feed:* A vertical timeline with 2px dashed lines connecting icon nodes.
  - *Stat Cards:* Large display-md numbers with a label-md descriptor below.