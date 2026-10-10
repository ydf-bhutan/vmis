"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { geoMercator, geoPath } from "d3-geo"
import { ChevronDown } from "lucide-react"
import type { FeatureCollection, Polygon } from "geojson"

import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

type Dzongkhag = { code: string; name: string }
type Boundaries = FeatureCollection<Polygon, Dzongkhag>

type NetworkStats = {
  maleVolunteers: number
  femaleVolunteers: number
  organizations: number
}

const nationalStats: NetworkStats = {
  maleVolunteers: 534,
  femaleVolunteers: 773,
  organizations: 300,
}

// Demonstration figures only. Replace with verified API data when available.
const districtStats: Record<string, NetworkStats> = {
  "01": { maleVolunteers: 17, femaleVolunteers: 26, organizations: 10 },
  "02": { maleVolunteers: 44, femaleVolunteers: 65, organizations: 22 },
  "03": { maleVolunteers: 13, femaleVolunteers: 21, organizations: 9 },
  "04": { maleVolunteers: 4, femaleVolunteers: 6, organizations: 4 },
  "05": { maleVolunteers: 11, femaleVolunteers: 18, organizations: 8 },
  "06": { maleVolunteers: 14, femaleVolunteers: 19, organizations: 9 },
  "07": { maleVolunteers: 24, femaleVolunteers: 38, organizations: 16 },
  "08": { maleVolunteers: 25, femaleVolunteers: 41, organizations: 18 },
  "09": { maleVolunteers: 12, femaleVolunteers: 17, organizations: 8 },
  "10": { maleVolunteers: 17, femaleVolunteers: 25, organizations: 10 },
  "11": { maleVolunteers: 28, femaleVolunteers: 43, organizations: 17 },
  "12": { maleVolunteers: 30, femaleVolunteers: 48, organizations: 19 },
  "13": { maleVolunteers: 31, femaleVolunteers: 47, organizations: 18 },
  "14": { maleVolunteers: 129, femaleVolunteers: 164, organizations: 43 },
  "15": { maleVolunteers: 42, femaleVolunteers: 60, organizations: 24 },
  "16": { maleVolunteers: 13, femaleVolunteers: 19, organizations: 9 },
  "17": { maleVolunteers: 10, femaleVolunteers: 16, organizations: 7 },
  "18": { maleVolunteers: 16, femaleVolunteers: 25, organizations: 10 },
  "19": { maleVolunteers: 30, femaleVolunteers: 48, organizations: 22 },
  "20": { maleVolunteers: 24, femaleVolunteers: 27, organizations: 17 },
}

const numberFormat = new Intl.NumberFormat("en")

function isBoundaries(value: unknown): value is Boundaries {
  if (!value || typeof value !== "object" || !("features" in value))
    return false
  const features = (value as { features: unknown }).features
  return (
    Array.isArray(features) &&
    features.length === 20 &&
    features.every((feature) => {
      if (!feature || typeof feature !== "object") return false
      const item = feature as Record<string, unknown>
      const properties = item.properties as Record<string, unknown> | undefined
      const geometry = item.geometry as Record<string, unknown> | undefined
      return (
        typeof properties?.code === "string" &&
        typeof properties.name === "string" &&
        geometry?.type === "Polygon" &&
        Array.isArray(geometry.coordinates)
      )
    })
  )
}

function formatTotal(value: number) {
  return numberFormat.format(value)
}

export function BhutanMap() {
  const sectionRef = useRef<HTMLElement>(null)
  const [inView, setInView] = useState(false)
  const [boundaries, setBoundaries] = useState<Boundaries | null>(null)
  const [error, setError] = useState(false)
  const [retry, setRetry] = useState(0)
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const [hoveredCode, setHoveredCode] = useState<string | null>(null)
  const [focusedCode, setFocusedCode] = useState<string | null>(null)

  useEffect(() => {
    const element = sectionRef.current
    if (!element) return
    if (!("IntersectionObserver" in window)) {
      queueMicrotask(() => setInView(true))
      return
    }
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          observer.disconnect()
        }
      },
      { rootMargin: "300px" }
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    if (!inView) return
    const controller = new AbortController()
    fetch("/maps/bhutan-dzongkhags.geojson", { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error("Map boundaries unavailable")
        const data: unknown = await response.json()
        if (!isBoundaries(data)) throw new Error("Invalid map boundaries")
        // The source GeoJSON uses RFC 7946 winding; d3-geo expects the reverse.
        // Keep the downloadable GeoJSON standard-compliant and reverse only for rendering.
        return {
          ...data,
          features: data.features.map((feature) => ({
            ...feature,
            geometry: {
              ...feature.geometry,
              coordinates: feature.geometry.coordinates.map((ring) =>
                [...ring].reverse()
              ),
            },
          })),
        } satisfies Boundaries
      })
      .then(setBoundaries)
      .catch((cause: unknown) => {
        if (cause instanceof Error && cause.name === "AbortError") return
        setError(true)
      })
    return () => controller.abort()
  }, [inView, retry])

  const map = useMemo(() => {
    if (!boundaries) return null
    const projection = geoMercator().fitExtent(
      [
        [30, 28],
        [1170, 558],
      ],
      boundaries
    )
    const path = geoPath(projection)
    return boundaries.features.map((feature) => {
      const [x, y] = path.centroid(feature)
      const [[x0, y0], [x1, y1]] = path.bounds(feature)
      return {
        ...feature.properties,
        d: path(feature) ?? "",
        x,
        y,
        labelSize: Math.max(
          8,
          Math.min(
            13,
            (x1 - x0) / (feature.properties.name.length * 0.52),
            (y1 - y0) / 2
          )
        ),
      }
    })
  }, [boundaries])

  const activeCode = hoveredCode ?? focusedCode ?? selectedCode
  const activeDistrict = map?.find((district) => district.code === activeCode)
  const stats = activeDistrict
    ? districtStats[activeDistrict.code]
    : nationalStats
  const totalVolunteers = stats.maleVolunteers + stats.femaleVolunteers

  return (
    <section
      ref={sectionRef}
      id="dzongkhag-map"
      aria-labelledby="dzongkhag-map-title"
      className="px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto grid w-full max-w-7xl items-center gap-10 md:grid-cols-[minmax(0,1.3fr)_minmax(0,0.7fr)] md:gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,0.8fr)] lg:gap-12">
        <div className="order-2 min-w-0 md:order-1">
          <div className="mb-3 flex flex-wrap justify-stretch gap-3 sm:justify-end">
            {map && (
              <DropdownMenu>
                <DropdownMenuTrigger
                  render={
                    <Button
                      variant="outline"
                      size="sm"
                      className="w-full justify-between border-[#e7ddd2] bg-white text-[#29231d] sm:w-auto"
                    />
                  }
                >
                  {activeDistrict?.name ?? "Choose dzongkhag"}
                  <ChevronDown aria-hidden="true" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="max-h-72 min-w-52">
                  {[...map]
                    .sort((a, b) => a.name.localeCompare(b.name))
                    .map((district) => (
                      <DropdownMenuItem
                        key={district.code}
                        onClick={() => {
                          setSelectedCode(district.code)
                          setHoveredCode(null)
                          setFocusedCode(null)
                        }}
                      >
                        {district.name}
                      </DropdownMenuItem>
                    ))}
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </div>

          {error ? (
            <div className="flex min-h-72 flex-col items-center justify-center gap-4 text-center">
              <p>Map boundaries could not be loaded.</p>
              <Button
                onClick={() => {
                  setError(false)
                  setRetry((count) => count + 1)
                }}
              >
                Try again
              </Button>
            </div>
          ) : !map ? (
            <div
              className="flex min-h-72 items-center justify-center text-sm text-[#625950]"
              role="status"
            >
              Loading dzongkhag map…
            </div>
          ) : (
            <div>
              <svg
                viewBox="0 0 1200 585"
                className="h-auto w-full"
                role="group"
                aria-label="Interactive map of Bhutan's 20 dzongkhags"
                onPointerLeave={() => setHoveredCode(null)}
              >
                {map.map((district) => {
                  const isActive = district.code === activeCode
                  return (
                    <g key={district.code}>
                      <path
                        d={district.d}
                        fill={
                          isActive
                            ? "var(--primary-button)"
                            : "color-mix(in srgb, var(--primary-button) 18%, white)"
                        }
                        stroke={isActive ? "#fffdfa" : "var(--primary-text)"}
                        strokeWidth={isActive ? 3.2 : 2}
                        strokeLinejoin="round"
                        className="cursor-pointer transition-[fill,stroke,stroke-width,opacity,filter] duration-300 ease-out outline-none focus-visible:brightness-125 motion-reduce:transition-none"
                        opacity={activeCode && !isActive ? 0.82 : 1}
                        role="button"
                        tabIndex={0}
                        aria-label={`${district.name} dzongkhag`}
                        aria-pressed={district.code === activeCode}
                        onPointerEnter={(event) => {
                          if (event.pointerType !== "touch")
                            setHoveredCode(district.code)
                        }}
                        onPointerLeave={() => setHoveredCode(null)}
                        onFocus={() => setFocusedCode(district.code)}
                        onBlur={() => setFocusedCode(null)}
                        onClick={() => setSelectedCode(district.code)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault()
                            setSelectedCode(district.code)
                          }
                        }}
                      />
                      <text
                        x={district.x}
                        y={district.y}
                        textAnchor="middle"
                        dominantBaseline="middle"
                        fontSize={district.labelSize}
                        fontWeight="600"
                        fill={
                          isActive
                            ? "var(--primary-button-foreground)"
                            : "var(--foreground)"
                        }
                        className="pointer-events-none hidden transition-[fill] duration-300 ease-out select-none motion-reduce:transition-none lg:block"
                      >
                        {district.name}
                      </text>
                    </g>
                  )
                })}
              </svg>
            </div>
          )}
          <p className="mt-4 text-center text-xs leading-5 text-[#625950]">
            Hover over or select a dzongkhag for its totals.
          </p>
        </div>

        <div className="order-1 md:order-2">
          <p className="mb-5 inline-flex rounded-full border border-[#eadbc9] bg-white px-3 py-1 text-xs font-medium">
            Our network across {activeDistrict?.name ?? "Bhutan"}
          </p>
          <h2
            id="dzongkhag-map-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            <span className="text-primary-text">Local action.</span>
            <br />
            Nationwide connection.
          </h2>
          <p className="mt-5 text-sm leading-7 text-[#50473d] sm:mt-6 sm:text-base sm:leading-8">
            From a founding group of 30 members in 2003, Y-VIA has grown into a
            youth network spanning Bhutan&apos;s 20 Dzongkhags. Volunteers
            connect through service, leadership and community participation.
          </p>
          {/* Network totals are mock data until verified figures are available. */}
          <dl
            className="mt-8 grid grid-cols-2 gap-x-4 gap-y-6 sm:mt-9 sm:gap-x-6 sm:gap-y-7"
            aria-label={`${activeDistrict?.name ?? "Bhutan"} network statistics`}
          >
            <div className="flex flex-col">
              <dt className="mt-1 text-sm text-[#625950]">
                Total male volunteers
              </dt>
              <dd className="order-first text-2xl font-semibold tabular-nums sm:text-3xl">
                {formatTotal(stats.maleVolunteers)}
              </dd>
            </div>
            <div className="flex flex-col">
              <dt className="mt-1 text-sm text-[#625950]">
                Total female volunteers
              </dt>
              <dd className="order-first text-2xl font-semibold tabular-nums sm:text-3xl">
                {formatTotal(stats.femaleVolunteers)}
              </dd>
            </div>
            <div className="flex flex-col">
              <dt className="mt-1 text-sm text-[#625950]">
                Registered organizations / institutions
              </dt>
              <dd className="order-first text-2xl font-semibold tabular-nums sm:text-3xl">
                {formatTotal(stats.organizations)}
              </dd>
            </div>
            <div className="flex flex-col">
              <dt className="mt-1 text-sm text-[#625950]">
                Total registered volunteers
              </dt>
              <dd className="order-first text-2xl font-semibold tabular-nums sm:text-3xl">
                {formatTotal(totalVolunteers)}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </section>
  )
}
