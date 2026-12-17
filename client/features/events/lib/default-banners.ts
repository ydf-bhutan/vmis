/**
 * Built-in event banner designs, served from
 * public/images/backgrounds/event-banners/<name>.svg.
 * Keep names aligned with `EventBannerTheme` in the server's event schema.
 */
export const DEFAULT_BANNER_THEMES = [
  { name: "ridgeline", label: "Ridgeline", group: "warm", scene: true },
  { name: "corners", label: "Corners", group: "warm", scene: false },
  { name: "ribbons", label: "Ribbons", group: "warm", scene: false },
  { name: "arcs", label: "Sunrise arcs", group: "warm", scene: true },
  { name: "quadrants", label: "Quadrants", group: "warm", scene: false },
  { name: "edges", label: "Edges", group: "warm", scene: false },
  { name: "rings", label: "Rings", group: "warm", scene: false },
  {
    name: "ridgeline-dusk",
    label: "Dusk ridgeline",
    group: "colourful",
    scene: true,
  },
  {
    name: "corners-indigo",
    label: "Indigo corners",
    group: "colourful",
    scene: false,
  },
  {
    name: "ribbons-berry",
    label: "Berry ribbons",
    group: "colourful",
    scene: false,
  },
  { name: "arcs-berry", label: "Berry arcs", group: "colourful", scene: true },
  {
    name: "quadrants-night",
    label: "Night quadrants",
    group: "colourful",
    scene: false,
  },
  { name: "edges-sky", label: "Sky edges", group: "colourful", scene: false },
  {
    name: "rings-indigo",
    label: "Indigo rings",
    group: "colourful",
    scene: false,
  },
] as const

export type DefaultBannerTheme = (typeof DEFAULT_BANNER_THEMES)[number]
export type EventBannerTheme = DefaultBannerTheme["name"]

export const BANNER_THEME_GROUPS = [
  { id: "warm", label: "Warm" },
  { id: "colourful", label: "Colourful" },
] as const

export function isEventBannerTheme(
  value: string | null | undefined
): value is EventBannerTheme {
  return DEFAULT_BANNER_THEMES.some((theme) => theme.name === value)
}

/** The same seed (e.g. an event title) always suggests the same design. */
export function suggestedBannerTheme(seed?: string | null): DefaultBannerTheme {
  let hash = 0
  for (const char of seed?.trim().toLowerCase() ?? "") {
    hash = (hash * 31 + char.charCodeAt(0)) | 0
  }
  return DEFAULT_BANNER_THEMES[Math.abs(hash) % DEFAULT_BANNER_THEMES.length]
}

/** A saved choice wins; events saved before themes existed fall back to the seed. */
export function resolveBannerTheme(
  theme?: string | null,
  seed?: string | null
): DefaultBannerTheme {
  return (
    DEFAULT_BANNER_THEMES.find((item) => item.name === theme) ??
    suggestedBannerTheme(seed)
  )
}

export function bannerThemeSrc(name: EventBannerTheme) {
  return `/images/backgrounds/event-banners/${name}.svg`
}
