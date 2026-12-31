"use client"

import { useId, useRef } from "react"
import { createSnowBrush } from "./snow-brush"
import { driftDepth, snowDriftPath } from "./snow-drift-path"
import { useLedges } from "./use-ledges"

/** Snow that slowly gathers on cards and main buttons until it is brushed off. */
export function SnowDrifts() {
  const shade = useId()
  const layer = useRef<HTMLDivElement>(null)
  const ledges = useLedges(layer, createSnowBrush)

  return (
    <div
      ref={layer}
      aria-hidden="true"
      data-slot="snow-drifts"
      className="pointer-events-none absolute inset-0 z-10 overflow-clip motion-reduce:hidden print:hidden"
    >
      <svg width="0" height="0" className="snow-drift-shade absolute">
        <linearGradient id={shade} x2="0" y2="1">
          <stop offset="0.1" stopColor="var(--snow-crest)" />
          <stop offset="1" stopColor="var(--snow-base)" />
        </linearGradient>
      </svg>
      {ledges.map((ledge) => {
        const depth = driftDepth(ledge)
        return (
          <svg
            key={ledge.id}
            data-drift={ledge.id}
            className="snow-drift absolute overflow-visible"
            width={ledge.width}
            height={depth}
            style={{ left: ledge.left, top: ledge.top - depth }}
          >
            <path
              d={snowDriftPath(ledge.width, depth, ledge.id)}
              fill={`url(#${shade})`}
            />
          </svg>
        )
      })}
    </div>
  )
}
