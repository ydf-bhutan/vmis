import { noise } from "./noise"
import type { Ledge } from "./use-ledges"

const COLUMN_WIDTH = 5
const END_TAPER = 16

/** Noise that rolls gently between neighbouring values. */
function rolling(position: number, seed: number) {
  const step = Math.floor(position)
  const blend = (1 - Math.cos((position - step) * Math.PI)) / 2
  return noise(seed + step) * (1 - blend) + noise(seed + step + 1) * blend
}

export const driftDepth = ({ button }: Ledge) => (button ? 5 : 9)

export function driftColumns(width: number) {
  return Math.max(8, Math.round(width / COLUMN_WIDTH)) + 1
}

/**
 * An uneven heap of snow resting on a line at y = `depth`. It tapers towards the
 * rounded corners and hangs slightly over the edge. `levels` holds how much snow
 * is left in each column, from 0 (brushed off) to 1; without it, all of it.
 */
export function snowDriftPath(
  width: number,
  depth: number,
  seed: number,
  levels?: ArrayLike<number>
) {
  const columns = driftColumns(width)
  const inset = Math.min(depth * 0.6, width / 10)
  const top: string[] = []
  const hang: string[] = []
  for (let column = 0; column < columns; column++) {
    const along = ((width - inset * 2) * column) / (columns - 1)
    const fromEnd = Math.min(along, width - inset * 2 - along)
    const taper = Math.sin((Math.min(1, fromEnd / END_TAPER) * Math.PI) / 2)
    const amount = taper * (levels?.[column] ?? 1)
    const lump = along / (depth * 2.4)
    const height = depth * (1 - 0.6 * rolling(lump, seed * 31)) * amount
    const drip = depth * (0.05 + 0.35 * rolling(lump, seed * 17)) * amount
    const x = (inset + along).toFixed(1)
    top.push(`${x} ${(depth - height).toFixed(1)}`)
    hang.unshift(`${x} ${(depth + drip).toFixed(1)}`)
  }
  return `M${top.join("L")}L${hang.join("L")}Z`
}
