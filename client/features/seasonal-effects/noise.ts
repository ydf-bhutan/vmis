/** Repeatable 0–1 noise, so decorations keep their shape when redrawn. */
export function noise(seed: number) {
  const value = Math.sin(seed * 127.1) * 43758.5453
  return value - Math.floor(value)
}

/** Spreads values evenly without a visible order, the same on every render. */
export const spread = (index: number, step: number) => (index * step) % 1
