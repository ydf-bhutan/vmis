import { useId } from "react"
import { cn } from "@/lib/utils"

/** One pelyab (endless knot): a flat, square-cornered ribbon woven through itself. */
const PELYAB =
  "M1 0V0.64M1 1.36V2.64M1 3.36V4M2 0V1.64M2 2.36V4M3 0V0.64M3 1.36V2.64M3 3.36V4M0 1H1.64M2.36 1H4M0 2H0.64M1.36 2H2.64M3.36 2H4M0 3H1.64M2.36 3H4M1 .5V0H2V.5M2 3.5V4H3V3.5M.5 1H0V2H.5M3.5 2H4V3H3.5M3 .5V0H4V1H3.5M1 3.5V4H0V3H.5"

/**
 * Fields of knots. `cut` is the ribbon removed to leave only its outline;
 * `knot` shrinks the knots to leave an even gap between them.
 */
const NETS = {
  banner: {
    look: "mask-[linear-gradient(to_left,black,transparent_60%)] opacity-35 max-sm:opacity-20",
    scale: 1,
    cut: 0.38,
    knot: 0.91,
  },
  // The same field with its knots touching, as one weave.
  joined: {
    look: "mask-[linear-gradient(to_left,black,transparent_60%)] opacity-35 max-sm:opacity-20",
    scale: 1,
    cut: 0.39,
  },
  // Separate knots across a whole card, faint enough to sit behind its text.
  spaced: {
    look: "mask-[linear-gradient(to_left,black,transparent_85%)] opacity-25 max-sm:opacity-15",
    scale: 1,
    cut: 0.38,
    knot: 0.91,
  },
  // One row of whole knots in the 3.5rem dashboard top bar.
  bar: {
    look: "mask-[linear-gradient(to_left,rgb(0_0_0/0.4),black_30%,transparent_70%)] opacity-25 max-sm:opacity-15",
    scale: 56 / 102,
    cut: 0.28,
    knot: 0.91,
  },
}

/** Repeat of the weave: at this distance the tips of the knots just meet. */
const TILE = 102
const KNOT = TILE / (4.5 * Math.SQRT2)
const HALF = TILE / 2
const WEAVE = [
  [HALF, HALF],
  [0, 0],
  [TILE, 0],
  [0, TILE],
  [TILE, TILE],
]

type Knot = {
  x: number
  y?: number
  scale: number
  /** Degrees; a knot stands on its tip unless this is 0. */
  turn?: number
  opacity?: number
  /** Fills the ribbon with one flat colour: this much pattern, the rest card. */
  tone?: number
  /** Pixels to slide down and left while a `group/pattern` parent is hovered. */
  spread?: number
}

/**
 * Three flat layers of one knot, palest at the back. Each is half a ribbon
 * behind the last, so together they fill the weave without slivers.
 */
function stack(x: number, y: number, scale: number): Knot[] {
  const step = (0.25 * scale) / Math.SQRT2
  return [
    { x: x - 2 * step, y: y + 2 * step, scale, tone: 9, spread: 6 },
    { x: x - step, y: y + step, scale, tone: 20, spread: 3 },
    { x, y, scale, tone: 38, spread: 0 },
  ]
}

/**
 * Arrangements of single knots. `x` and `y` are pixels from the middle of the
 * right edge, or from the bottom right corner with `bottom`. On its tip, a knot
 * is about 6.4 times its `scale` wide and high.
 */
const ARRANGEMENTS = {
  corner: {
    fade: "mask-[linear-gradient(to_left,black_3rem,transparent_9rem)] max-sm:opacity-20",
    knots: [{ x: -30, scale: 25 }],
  },
  // The knot upright, with only its top left part rising out of the bottom
  // corner: it stays below the label of a narrow count card.
  part: {
    fade: "mask-[linear-gradient(to_left,black_2.5rem,transparent_5.5rem)] max-sm:opacity-20",
    bottom: true,
    knots: [{ x: -8, y: -4, scale: 23, turn: 0 }],
  },
  // A flat, fine-lined knot running out of the top corner, without a fade.
  line: {
    fade: "",
    knots: [{ x: -36, y: -24, scale: 38 }],
  },
  // The same knot cut from three flat sheets, palest at the back.
  stacked: {
    fade: "opacity-100",
    knots: [
      { x: -30, y: -12, scale: 36, tone: 9 },
      { x: -19, y: -23, scale: 36, tone: 20 },
      { x: -8, y: -34, scale: 36, tone: 38 },
    ],
  },
  // `stacked` for a tall card and for a short one, spreading on hover.
  stackedLarge: { fade: "opacity-100", knots: stack(-30, -28, 46) },
  stackedSmall: { fade: "opacity-100", knots: stack(-30, -4, 22) },
  giant: {
    fade: "mask-[linear-gradient(to_left,black_8rem,transparent_30rem)]",
    knots: [{ x: -150, y: 10, scale: 78 }],
  },
  descending: {
    // Softer at the edge, where a card keeps its buttons.
    fade: "mask-[linear-gradient(to_left,rgb(0_0_0/0.45),black_16rem)] max-sm:opacity-20",
    knots: [
      { x: -60, scale: 30 },
      { x: -190, scale: 17, opacity: 0.9 },
      { x: -268, scale: 10.5, opacity: 0.75 },
      { x: -318, scale: 6.5, opacity: 0.6 },
      { x: -350, scale: 4, opacity: 0.45 },
    ],
  },
  scattered: {
    fade: "",
    knots: [
      { x: -90, y: 20, scale: 60 },
      { x: -330, y: -25, scale: 24, opacity: 0.8 },
      { x: -430, y: 22, scale: 12, opacity: 0.7 },
      { x: -250, y: 38, scale: 9, opacity: 0.6 },
    ],
  },
  chain: {
    fade: "mask-[linear-gradient(to_left,black_10%,transparent_60%)]",
    knots: Array.from({ length: 11 }, (_, index) => ({
      x: -30 - index * 70,
      scale: 11,
    })),
  },
  row: {
    fade: "mask-[linear-gradient(to_left,black_10%,transparent_65%)]",
    knots: [-70, -230, -390, -550, -710].map((x) => ({ x, scale: 25 })),
  },
} satisfies Record<string, { fade: string; bottom?: boolean; knots: Knot[] }>

/**
 * Pelyab knots for decorated surfaces. In use: `banner`, evenly spaced knots
 * that fit any length and height and fade out towards the text; `spaced`, a
 * fainter field that covers a whole card; `bar`, a finer one for the dashboard
 * top bar; `corner`, one large knot cropped by the right edge of a card;
 * `part`, a piece of an upright knot in the bottom corner of a narrow card; and
 * `stackedLarge` and `stackedSmall`, three flat layers of one knot that spread
 * a little while a `group/pattern` parent is hovered or focused. Ready for other
 * places: `stacked` (the same, still), `line` (one fine-lined corner knot), `joined` (one weave), `giant`, `descending`
 * (big to small), `scattered` (mixed sizes), `chain` and `row`.
 * `solid` fills the ribbons of any arrangement except the nets.
 *
 * The kind of card decides: `part` for a number (`StatCards` adds it), `corner`
 * for one that asks for an action, such as Event check-in, and `spaced` for one
 * that names a person or record. List, form and chart cards have none. The
 * parent must be `relative`, and its content `relative` to sit above this.
 */
export function BannerPattern({
  variant = "banner",
  solid = false,
}: {
  variant?: keyof typeof NETS | keyof typeof ARRANGEMENTS
  solid?: boolean
}) {
  const id = useId()
  return (
    <div
      aria-hidden="true"
      data-slot="banner-pattern"
      className="pointer-events-none absolute inset-0 overflow-hidden rounded-[inherit] text-pattern"
    >
      {variant === "banner" ||
      variant === "joined" ||
      variant === "spaced" ||
      variant === "bar" ? (
        <Net id={id} {...NETS[variant]} />
      ) : (
        <Knots id={id} solid={solid} {...ARRANGEMENTS[variant]} />
      )}
    </div>
  )
}

function Net({
  id,
  look,
  scale,
  cut,
  knot = 1,
}: {
  id: string
  look: string
  scale: number
  cut: number
  knot?: number
}) {
  const ribbon = [
    { stroke: "white", width: 0.5 },
    { stroke: "black", width: cut },
  ]
  // A pelyab has no left and right corner. Once the knots are apart, a small
  // diamond fills each one, so the space around every shape is the same.
  const gap = (4.5 * (1 - knot)) / knot
  const diamond = 1 - gap
  return (
    <svg className={cn("absolute inset-0 size-full", look)}>
      {ribbon.map(({ stroke, width }) => (
        // Measured from the middle of the right edge, so a row is centred.
        <pattern
          key={stroke}
          id={`${id}-${stroke}`}
          x={-HALF}
          y={-HALF}
          width={TILE}
          height={TILE}
          patternUnits="userSpaceOnUse"
          patternTransform={`scale(${scale})`}
        >
          {WEAVE.map(([x, y]) => (
            <g
              key={`${x} ${y}`}
              transform={`translate(${x} ${y}) rotate(-45) scale(${KNOT * knot}) translate(-2 -2)`}
            >
              <path
                d={PELYAB}
                fill="none"
                stroke={stroke}
                strokeWidth={width}
              />
              {gap > 0 &&
                [-0.25, 4.25 - diamond].map((corner) => {
                  const inset = (0.5 - width) / 2
                  return (
                    <rect
                      key={corner}
                      x={corner + inset}
                      y={corner + inset}
                      width={diamond - 2 * inset}
                      height={diamond - 2 * inset}
                      fill={stroke}
                    />
                  )
                })}
            </g>
          ))}
        </pattern>
      ))}
      <mask
        id={id}
        maskUnits="userSpaceOnUse"
        x="-2000"
        y="-1000"
        width="2000"
        height="2000"
      >
        {ribbon.map(({ stroke }) => (
          <rect
            key={stroke}
            x="-2000"
            y="-1000"
            width="2000"
            height="2000"
            fill={`url(#${id}-${stroke})`}
          />
        ))}
      </mask>
      <svg x="100%" y="50%" overflow="visible">
        <rect
          x="-2000"
          y="-1000"
          width="2000"
          height="2000"
          fill="currentColor"
          mask={`url(#${id})`}
        />
      </svg>
    </svg>
  )
}

const AREA = { x: -1, y: -1, width: 6, height: 6 }

function mix(tone?: number) {
  return tone === undefined
    ? "currentColor"
    : `color-mix(in srgb, var(--pattern) ${tone}%, var(--card))`
}

function Knots({
  id,
  solid,
  fade,
  bottom = false,
  knots,
}: {
  id: string
  solid: boolean
  fade: string
  bottom?: boolean
  knots: Knot[]
}) {
  return (
    <svg className={cn("absolute inset-0 size-full opacity-35", fade)}>
      <svg x="100%" y={bottom ? "100%" : "50%"} overflow="visible">
        {knots.map(
          ({ x, y = 0, scale, turn = -45, opacity, tone, spread }, index) => {
            // Keeps lines the same width at every size.
            const inside = 0.5 - 2 * Math.min(0.12, 1.4 / scale)
            const outlined = !solid && tone === undefined
            return (
              <g
                key={index}
                opacity={opacity}
                className={
                  spread
                    ? "transition-[translate] duration-300 ease-out motion-safe:group-hover/pattern:[translate:var(--spread)] motion-safe:group-focus-visible/pattern:[translate:var(--spread)]"
                    : undefined
                }
                style={
                  spread
                    ? ({
                        "--spread": `${-spread}px ${spread}px`,
                      } as React.CSSProperties)
                    : undefined
                }
                transform={`translate(${x} ${y}) rotate(${turn}) scale(${scale}) translate(-2 -2)`}
              >
                <mask
                  id={`${id}-${index}`}
                  {...AREA}
                  maskUnits="userSpaceOnUse"
                >
                  <path
                    d={PELYAB}
                    fill="none"
                    stroke="white"
                    strokeWidth=".5"
                  />
                  {outlined && (
                    <path
                      d={PELYAB}
                      fill="none"
                      stroke="black"
                      strokeWidth={inside}
                    />
                  )}
                </mask>
                <rect
                  {...AREA}
                  fill={mix(tone)}
                  mask={`url(#${id}-${index})`}
                />
              </g>
            )
          }
        )}
      </svg>
    </svg>
  )
}
