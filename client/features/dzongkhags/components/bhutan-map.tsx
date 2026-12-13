"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { geoMercator, geoPath } from "d3-geo"
import type { FeatureCollection, Polygon } from "geojson"
import { Building2, UsersRound } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { getNetworkOverview } from "@/features/dzongkhags/api/network-api"

type Dzongkhag = { code: string; name: string }
type Boundaries = FeatureCollection<Polygon, Dzongkhag>

const numberFormat = new Intl.NumberFormat("en")
const donutRadius = 42
const donutCircumference = 2 * Math.PI * donutRadius

function districtNameKey(name: string) {
  const key = name.toLowerCase().replace(/[^a-z]/g, "")
  // The map asset and the location catalog use different spellings for two Dzongkhags.
  return key === "tashigang"
    ? "trashigang"
    : key === "tashiyangtse"
      ? "trashiyangtse"
      : key
}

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

function formatTotal(value: number | undefined) {
  return value === undefined ? "—" : numberFormat.format(value)
}

function formatPercent(value: number, total: number) {
  return total > 0 ? `${Math.round((value / total) * 100)}%` : "—"
}

export function BhutanMap() {
  const sectionRef = useRef<HTMLElement>(null)
  const [inView, setInView] = useState(false)
  const [boundaries, setBoundaries] = useState<Boundaries | null>(null)
  const [mapError, setMapError] = useState(false)
  const [retry, setRetry] = useState(0)
  const [hoveredCode, setHoveredCode] = useState<string | null>(null)
  const [focusedCode, setFocusedCode] = useState<string | null>(null)
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const overviewQuery = useQuery({
    queryKey: ["public-network", "overview"],
    queryFn: ({ signal }) => getNetworkOverview(signal),
    enabled: inView,
    staleTime: 60_000,
  })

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
      .then((data) => {
        if (!controller.signal.aborted) setBoundaries(data)
      })
      .catch((cause: unknown) => {
        if (
          controller.signal.aborted ||
          (cause instanceof Error && cause.name === "AbortError")
        )
          return
        setMapError(true)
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
  const districtOptions = [
    { value: "bhutan", label: "All Bhutan" },
    ...(map ?? [])
      .map(({ code, name }) => ({ value: code, label: name }))
      .sort((a, b) => a.label.localeCompare(b.label)),
  ]
  const activeDistrict = map?.find((district) => district.code === activeCode)
  const activeSummary = overviewQuery.data?.dzongkhags.find(
    (district) =>
      districtNameKey(district.name) ===
      districtNameKey(activeDistrict?.name ?? "")
  )
  const stats = activeCode
    ? activeSummary?.counts
    : overviewQuery.data?.national
  const genderTotal =
    (stats?.male_volunteers ?? 0) + (stats?.female_volunteers ?? 0)
  const maleShare = genderTotal
    ? (stats?.male_volunteers ?? 0) / genderTotal
    : 0
  const femaleShare = genderTotal
    ? (stats?.female_volunteers ?? 0) / genderTotal
    : 0
  return (
    <section
      ref={sectionRef}
      id="dzongkhag-map"
      aria-labelledby="dzongkhag-map-title"
      className="bg-[#fffdfa] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="mb-4 text-sm font-medium text-[#765331]">
            Across Bhutan
          </p>
          <h2
            id="dzongkhag-map-title"
            className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Explore the network.
          </h2>
          <p className="mx-auto mt-4 max-w-[65ch] text-sm leading-7 text-[#50473d] sm:text-base">
            Discover Y-VIA&apos;s volunteer community across Bhutan. Select or
            hover over a Dzongkhag to see its current VMIS snapshot.
          </p>
        </div>

        <div className="mt-10 overflow-hidden rounded-3xl border border-[#eadbc9] bg-white lg:grid lg:grid-cols-[minmax(0,1.2fr)_minmax(22rem,0.8fr)]">
          <div className="flex min-w-0 flex-col p-4 sm:p-6 lg:p-7">
            <div>
              <p className="text-sm font-semibold text-primary-text">
                Bhutan map
              </p>
              <p className="mt-1 text-sm text-[#625950]">
                {activeDistrict
                  ? `${activeDistrict.name} Dzongkhag`
                  : "Select or hover over a Dzongkhag to explore its statistics"}
              </p>
            </div>

            {mapError ? (
              <div className="flex min-h-48 flex-1 flex-col items-center justify-center gap-4 text-center">
                <p>Map boundaries could not be loaded.</p>
                <Button
                  onClick={() => {
                    setMapError(false)
                    setRetry((count) => count + 1)
                  }}
                >
                  Try again
                </Button>
              </div>
            ) : !map ? (
              <div
                className="flex flex-1 flex-col justify-center gap-3 pt-4 sm:pt-6"
                aria-busy="true"
                aria-label="Loading Dzongkhag map"
              >
                <Skeleton className="h-8 w-full lg:hidden" />
                <Skeleton className="aspect-[1200/585] w-full" />
              </div>
            ) : (
              <div className="flex flex-1 flex-col justify-center gap-3 pt-4 sm:pt-6">
                <div className="lg:hidden">
                  <Select
                    items={districtOptions}
                    value={selectedCode ?? "bhutan"}
                    onValueChange={(value) => {
                      setHoveredCode(null)
                      setSelectedCode(value === "bhutan" ? null : value)
                    }}
                  >
                    <SelectTrigger
                      aria-label="Select a Dzongkhag"
                      className="w-full"
                    >
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {districtOptions.map(({ value, label }) => (
                        <SelectItem key={value} value={value}>
                          {label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <svg
                  viewBox="0 0 1200 585"
                  className="h-auto w-full"
                  role="group"
                  aria-label="Interactive map of Bhutan's 20 Dzongkhags"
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
                          className="cursor-pointer outline-none focus-visible:brightness-125"
                          opacity={activeCode && !isActive ? 0.72 : 1}
                          role="button"
                          tabIndex={0}
                          aria-label={`${district.name} Dzongkhag`}
                          aria-pressed={selectedCode === district.code}
                          onClick={() =>
                            setSelectedCode((current) =>
                              current === district.code ? null : district.code
                            )
                          }
                          onKeyDown={(event) => {
                            if (event.key === "Enter" || event.key === " ") {
                              event.preventDefault()
                              setSelectedCode((current) =>
                                current === district.code ? null : district.code
                              )
                            }
                          }}
                          onPointerEnter={(event) => {
                            if (event.pointerType !== "touch")
                              setHoveredCode(district.code)
                          }}
                          onPointerLeave={() => setHoveredCode(null)}
                          onFocus={() => setFocusedCode(district.code)}
                          onBlur={() => setFocusedCode(null)}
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
                          className="pointer-events-none hidden select-none lg:block"
                        >
                          {district.name}
                        </text>
                      </g>
                    )
                  })}
                </svg>
              </div>
            )}
          </div>

          <aside
            className="min-w-0 border-t border-[#eadbc9] bg-[#fffaf4] p-5 sm:p-6 lg:border-t-0 lg:border-l lg:p-7"
            aria-label={`${activeDistrict?.name ?? "Bhutan"} VMIS network statistics`}
            aria-busy={overviewQuery.isPending}
            aria-live="polite"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#eadbc9] pb-5">
              <div>
                <p className="text-sm font-semibold text-primary-text">
                  Network overview
                </p>
                <h3 className="mt-1 text-2xl font-semibold tracking-tight">
                  {activeDistrict?.name ?? "Bhutan"}
                </h3>
              </div>
              {activeDistrict && (
                <span className="rounded-full border border-[#eadbc9] px-2.5 py-1 text-xs text-[#625950]">
                  Dzongkhag
                </span>
              )}
            </div>

            {overviewQuery.isError ? (
              <div className="py-8 text-sm" role="alert">
                <p>Network statistics could not be loaded.</p>
                <Button
                  variant="outline"
                  size="sm"
                  className="mt-3"
                  onClick={() => void overviewQuery.refetch()}
                >
                  Try again
                </Button>
              </div>
            ) : (
              <>
                <dl className="grid grid-cols-2 divide-x divide-[#eadbc9] py-6">
                  <div className="min-w-0 pr-4">
                    <dt className="flex items-center gap-2 text-sm font-medium text-[#625950]">
                      <UsersRound
                        className="hidden size-4 shrink-0 text-primary-text min-[380px]:block"
                        aria-hidden="true"
                      />
                      Volunteers
                    </dt>
                    <dd className="mt-3 text-4xl font-semibold tracking-[-0.04em] tabular-nums sm:text-5xl lg:text-4xl xl:text-5xl">
                      {formatTotal(stats?.volunteers)}
                    </dd>
                  </div>
                  <div className="min-w-0 pl-4">
                    <dt className="flex items-start gap-2 text-sm font-medium text-[#625950]">
                      <Building2
                        className="hidden size-4 shrink-0 text-primary-text min-[380px]:block"
                        aria-hidden="true"
                      />
                      Organizations / Institutions
                    </dt>
                    <dd className="mt-3 text-4xl font-semibold tracking-[-0.04em] tabular-nums sm:text-5xl lg:text-4xl xl:text-5xl">
                      {formatTotal(stats?.organizations)}
                    </dd>
                  </div>
                </dl>

                <div className="border-t border-[#eadbc9] pt-6">
                  <div className="flex items-end justify-between gap-4">
                    <div>
                      <p className="text-sm font-semibold text-[#625950]">
                        Gender composition
                      </p>
                      <p className="mt-1 text-xs leading-5 text-[#766b61]">
                        Share of male and female volunteers
                      </p>
                    </div>
                  </div>

                  <div className="mt-5 grid items-center gap-5 sm:grid-cols-[7.5rem_minmax(0,1fr)] lg:grid-cols-1 xl:grid-cols-[7.5rem_minmax(0,1fr)]">
                    <div className="relative size-28 justify-self-center">
                      <svg
                        viewBox="0 0 100 100"
                        className="size-full -rotate-90"
                        role="img"
                        aria-label={`Male ${formatPercent(stats?.male_volunteers ?? 0, genderTotal)}, female ${formatPercent(stats?.female_volunteers ?? 0, genderTotal)}`}
                      >
                        <circle
                          cx="50"
                          cy="50"
                          r={donutRadius}
                          fill="none"
                          stroke="#e8dfd6"
                          strokeWidth="12"
                        />
                        {genderTotal > 0 && (
                          <>
                            <circle
                              cx="50"
                              cy="50"
                              r={donutRadius}
                              fill="none"
                              stroke="var(--chart-2)"
                              strokeWidth="12"
                              strokeDasharray={`${maleShare * donutCircumference} ${donutCircumference}`}
                            />
                            <circle
                              cx="50"
                              cy="50"
                              r={donutRadius}
                              fill="none"
                              stroke="var(--primary-button)"
                              strokeWidth="12"
                              strokeDasharray={`${femaleShare * donutCircumference} ${donutCircumference}`}
                              strokeDashoffset={-maleShare * donutCircumference}
                            />
                          </>
                        )}
                      </svg>
                      <span className="absolute inset-0 grid place-items-center text-xs font-medium text-[#625950]">
                        Gender
                      </span>
                    </div>

                    <dl className="grid grid-cols-2 divide-x divide-[#eadbc9] sm:grid-cols-1 sm:divide-x-0 sm:divide-y lg:grid-cols-2 lg:divide-x lg:divide-y-0 xl:grid-cols-1 xl:divide-x-0 xl:divide-y">
                      <div className="pr-4 pb-0 sm:pr-0 sm:pb-4 lg:pr-4 lg:pb-0 xl:pr-0 xl:pb-4">
                        <dt className="flex items-center gap-2 text-sm text-[#625950]">
                          <span
                            className="size-2.5 rounded-full bg-chart-2"
                            aria-hidden="true"
                          />
                          Male
                        </dt>
                        <dd className="mt-1 flex items-baseline justify-between gap-3 font-semibold tabular-nums">
                          <span className="text-xl">
                            {formatTotal(stats?.male_volunteers)}
                          </span>
                          <span className="text-sm font-medium text-[#766b61]">
                            {formatPercent(
                              stats?.male_volunteers ?? 0,
                              genderTotal
                            )}
                          </span>
                        </dd>
                      </div>
                      <div className="pl-4 sm:pt-4 sm:pl-0 lg:pt-0 lg:pl-4 xl:pt-4 xl:pl-0">
                        <dt className="flex items-center gap-2 text-sm text-[#625950]">
                          <span
                            className="size-2.5 rounded-full bg-primary-button"
                            aria-hidden="true"
                          />
                          Female
                        </dt>
                        <dd className="mt-1 flex items-baseline justify-between gap-3 font-semibold tabular-nums">
                          <span className="text-xl">
                            {formatTotal(stats?.female_volunteers)}
                          </span>
                          <span className="text-sm font-medium text-[#766b61]">
                            {formatPercent(
                              stats?.female_volunteers ?? 0,
                              genderTotal
                            )}
                          </span>
                        </dd>
                      </div>
                    </dl>
                  </div>
                </div>
              </>
            )}
          </aside>
        </div>
      </div>
    </section>
  )
}
