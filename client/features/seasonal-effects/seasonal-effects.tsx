"use client"

import { useState } from "react"
import { useAppearance } from "@/features/appearance/hooks/use-appearance"
import { Butterflies } from "./butterflies"
import { FallingPieces } from "./falling-pieces"
import { RestingPieces } from "./resting-pieces"
import { decoratedSeason } from "./season"
import { SnowDrifts } from "./snow-drifts"
import { Snowfall } from "./snowfall"

/**
 * Decoration for the time of year, or the season the account picked, once the
 * account turns it on. Place it
 * inside the `relative` element that holds the page content.
 */
export function SeasonalEffects() {
  const { appearance, ready } = useAppearance()
  const [current] = useState(() => decoratedSeason(new Date()))

  const season = appearance.season === "auto" ? current : appearance.season

  if (!ready) return null
  if (!appearance.seasonal_effects || appearance.reduce_motion) return null
  if (season === "summer") return <Butterflies />
  if (season !== "winter")
    return (
      <>
        <RestingPieces key={`resting-${season}`} season={season} />
        <FallingPieces key={`falling-${season}`} season={season} />
      </>
    )
  return (
    <>
      <SnowDrifts />
      <Snowfall />
    </>
  )
}
