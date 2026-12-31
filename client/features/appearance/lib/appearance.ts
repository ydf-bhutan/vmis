export type Appearance = {
  theme: "system" | "light" | "dark"
  text_size: "small" | "default" | "large" | "extra_large"
  reduce_motion: boolean
  seasonal_effects: boolean
  /** `auto` follows the calendar. */
  season: "auto" | "winter" | "spring" | "summer" | "autumn"
}

export const defaultAppearance: Appearance = {
  theme: "light",
  text_size: "default",
  reduce_motion: false,
  seasonal_effects: false,
  season: "auto",
}

const STORAGE_KEY = "vmis.appearance"

/** Public and sign-in pages keep their fixed light design. */
export function isDashboardPath(pathname: string) {
  return pathname === "/dashboard" || pathname.startsWith("/dashboard/")
}

/**
 * Applies the saved choices to <html>; `null` restores the standard look.
 * Must stay self-contained: its source also runs inline before first paint.
 */
export function paintAppearance(saved: Partial<Appearance> | null) {
  const root = document.documentElement
  const dark =
    saved?.theme === "dark" ||
    (saved?.theme === "system" &&
      window.matchMedia("(prefers-color-scheme: dark)").matches)
  if (root.classList.contains("dark") !== dark) {
    // Swap colors at once instead of animating every element on the page.
    root.setAttribute("data-theme-switching", "")
    root.classList.toggle("dark", dark)
    void window.getComputedStyle(root).color
    root.removeAttribute("data-theme-switching")
  }
  root.setAttribute("data-text-size", saved?.text_size ?? "default")
  root.toggleAttribute("data-reduce-motion", saved?.reduce_motion === true)
}

/** Runs in <head>, so a saved theme never flashes light on load. */
export const appearanceScript = `try{if(/^\\/dashboard(\\/|$)/.test(location.pathname))(${paintAppearance.toString()})(JSON.parse(localStorage.getItem(${JSON.stringify(STORAGE_KEY)})))}catch(e){}`

// This browser's copy only serves the first paint; the account is authoritative.
let memory: Appearance | null = null

export function rememberAppearance(value: Appearance | null) {
  memory = value
  try {
    if (value) localStorage.setItem(STORAGE_KEY, JSON.stringify(value))
    else localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Storage can be blocked; the in-memory copy still applies.
  }
}

export function recallAppearance(): Partial<Appearance> | null {
  try {
    const value: unknown = JSON.parse(
      localStorage.getItem(STORAGE_KEY) ?? "null"
    )
    return value && typeof value === "object" ? value : null
  } catch {
    return memory
  }
}
