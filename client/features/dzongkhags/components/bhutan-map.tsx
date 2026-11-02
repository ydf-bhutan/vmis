"use client"

import { useEffect, useMemo, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { geoMercator, geoPath } from "d3-geo"
import type { FeatureCollection, Polygon } from "geojson"

import { Button } from "@/components/ui/button"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import {
  getDzongkhagNetwork,
  getNetworkOverview,
} from "@/features/dzongkhags/api/network-api"

type Dzongkhag = { code: string; name: string }
type Boundaries = FeatureCollection<Polygon, Dzongkhag>

const numberFormat = new Intl.NumberFormat("en")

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

export function BhutanMap() {
  const sectionRef = useRef<HTMLElement>(null)
  const mapPanelRef = useRef<HTMLDivElement>(null)
  const breakdownRef = useRef<HTMLDivElement>(null)
  const gewogListRef = useRef<HTMLDivElement>(null)
  const [inView, setInView] = useState(false)
  const [boundaries, setBoundaries] = useState<Boundaries | null>(null)
  const [error, setError] = useState(false)
  const [retry, setRetry] = useState(0)
  const [selectedCode, setSelectedCode] = useState<string | null>(null)
  const [hoveredCode, setHoveredCode] = useState<string | null>(null)
  const [focusedCode, setFocusedCode] = useState<string | null>(null)
  const [detailCode, setDetailCode] = useState<string | null>(null)
  const [openGewogs, setOpenGewogs] = useState<string[]>([])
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
      const detailProjection = geoMercator().fitExtent(
        [
          [160, 54],
          [1040, 495],
        ],
        feature
      )
      const detailPath = geoPath(detailProjection)
      return {
        ...feature.properties,
        d: path(feature) ?? "",
        detailD: detailPath(feature) ?? "",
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

  const activeCode = selectedCode ?? hoveredCode ?? focusedCode
  const activeDistrict = map?.find((district) => district.code === activeCode)
  const selectedDistrict = map?.find(
    (district) => district.code === selectedCode
  )
  const activeSummary = overviewQuery.data?.dzongkhags.find(
    (district) =>
      districtNameKey(district.name) ===
      districtNameKey(activeDistrict?.name ?? "")
  )
  const stats = activeCode
    ? activeSummary?.counts
    : overviewQuery.data?.national
  const detailQuery = useQuery({
    queryKey: ["public-network", "dzongkhag", activeSummary?.id],
    queryFn: ({ signal }) => getDzongkhagNetwork(activeSummary?.id ?? "", signal),
    enabled: Boolean(
      inView &&
      detailCode &&
      activeSummary?.id && detailCode === selectedCode
    ),
    staleTime: 60_000,
  })

  useEffect(() => {
    const timer = window.setTimeout(() => setDetailCode(selectedCode), 180)
    return () => window.clearTimeout(timer)
  }, [selectedCode])

  useEffect(() => {
    function onOutsidePointerDown(event: PointerEvent) {
      const target = event.target
      if (!(target instanceof Node)) return
      const inCombobox =
        target instanceof Element &&
        Boolean(target.closest('[data-slot="combobox-content"]'))
      if (inCombobox) return
      if (!gewogListRef.current?.contains(target)) setOpenGewogs([])
      if (
        !mapPanelRef.current?.contains(target) &&
        !breakdownRef.current?.contains(target)
      ) {
        setSelectedCode(null)
        setHoveredCode(null)
        setFocusedCode(null)
      }
    }
    document.addEventListener("pointerdown", onOutsidePointerDown)
    return () =>
      document.removeEventListener("pointerdown", onOutsidePointerDown)
  }, [])

  const metrics = [
    { label: "Registered volunteers", value: stats?.volunteers },
    { label: "Male volunteers", value: stats?.male_volunteers },
    { label: "Female volunteers", value: stats?.female_volunteers },
    { label: "Registered schools", value: stats?.schools },
    { label: "Active clusters", value: stats?.clusters },
    { label: "Registered organizations / institutions", value: stats?.organizations },
    { label: "Coordinators", value: stats?.coordinators },
    {
      label: activeCode ? "Dzongkhag events" : "National events",
      value: stats?.events,
    },
    ...(activeCode
      ? [
          { label: "Gewogs", value: activeSummary?.gewog_count },
          { label: "Chiwogs", value: activeSummary?.chiwog_count },
        ]
      : []),
  ]

  return (
    <section
      ref={sectionRef}
      id="dzongkhag-map"
      aria-labelledby="dzongkhag-map-title"
      className="px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto grid w-full max-w-7xl items-start gap-10 md:grid-cols-[minmax(0,1.3fr)_minmax(0,0.7fr)] md:gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,0.8fr)] lg:gap-12">
        <div ref={mapPanelRef} className="order-2 min-w-0 md:order-1">
          <div className="mb-3 flex flex-wrap justify-stretch gap-3 sm:justify-end">
            {selectedCode && (
              <Button
                variant="outline"
                size="sm"
                className="border-[#e7ddd2] bg-white"
                onClick={() => {
                  setSelectedCode(null)
                  setHoveredCode(null)
                  setFocusedCode(null)
                  setOpenGewogs([])
                }}
              >
                Clear selection
              </Button>
            )}
            {map && (
              <Combobox
                items={[...map].sort((a, b) => a.name.localeCompare(b.name))}
                value={selectedDistrict ?? null}
                itemToStringLabel={(district) => district.name}
                itemToStringValue={(district) => district.code}
                onValueChange={(district) => {
                  if (!district) return
                  setSelectedCode(district.code)
                  setHoveredCode(null)
                  setFocusedCode(null)
                  setOpenGewogs([])
                }}
              >
                <ComboboxTrigger
                  aria-label="Choose dzongkhag"
                  render={
                    <Button
                      variant="outline"
                      size="sm"
                      className="w-full justify-between border-[#e7ddd2] bg-white text-[#29231d] sm:w-auto"
                    />
                  }
                >
                  {selectedDistrict?.name ?? "Choose dzongkhag"}
                </ComboboxTrigger>
                <ComboboxContent
                  align="end"
                  className="w-64 max-w-[calc(100vw-2rem)]"
                >
                  <ComboboxInput
                    showTrigger={false}
                    placeholder="Search dzongkhags…"
                    aria-label="Search dzongkhags"
                    autoComplete="off"
                  />
                  <ComboboxEmpty>
                    No dzongkhag matches your search.
                  </ComboboxEmpty>
                  <ComboboxList>
                    {(district) => (
                      <ComboboxItem key={district.code} value={district}>
                        {district.name}
                      </ComboboxItem>
                    )}
                  </ComboboxList>
                </ComboboxContent>
              </Combobox>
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
                        aria-pressed={district.code === selectedCode}
                        onPointerEnter={(event) => {
                          if (event.pointerType !== "touch")
                            setHoveredCode(district.code)
                        }}
                        onPointerLeave={() => setHoveredCode(null)}
                        onFocus={() => setFocusedCode(district.code)}
                        onBlur={() => setFocusedCode(null)}
                        onClick={() => {
                          setSelectedCode(district.code)
                          setOpenGewogs([])
                        }}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault()
                            setSelectedCode(district.code)
                            setOpenGewogs([])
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
            Hover over a dzongkhag for its totals, then click or choose one to
            see its outline below and explore its Gewogs.
          </p>
          {selectedDistrict && (
            <div className="mt-7 grid gap-3 border-t border-[#eadbc9] pt-5 sm:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] sm:items-center">
              <div>
                <p className="text-xs font-medium text-[#625950]">
                  Selected Dzongkhag
                </p>
                <h3 className="mt-1 text-xl font-semibold">
                  {selectedDistrict.name}
                </h3>
                <p className="mt-2 text-sm leading-6 text-[#625950]">
                  Highlighted on the Bhutan map above. Its enlarged outline is
                  shown here.
                </p>
              </div>
              <svg
                viewBox="0 0 1200 585"
                className="h-36 w-full sm:h-44 lg:h-48"
                role="img"
                aria-label={`Enlarged outline of ${selectedDistrict.name} Dzongkhag`}
              >
                <path
                  d={selectedDistrict.detailD}
                  fill="color-mix(in srgb, var(--primary-button) 18%, white)"
                  stroke="var(--primary-text)"
                  strokeWidth="4"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
          )}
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
          <p className="mt-6 text-xs font-medium text-[#625950]">
            Live VMIS counts from active records
          </p>
          {overviewQuery.isError && (
            <div
              className="mt-4 rounded-xl border border-destructive/30 bg-destructive/5 p-4 text-sm"
              role="alert"
            >
              <p>Network counts could not be loaded.</p>
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => void overviewQuery.refetch()}
              >
                Try again
              </Button>
            </div>
          )}
          <dl
            className="mt-6 grid grid-cols-2 gap-x-4 gap-y-6 sm:gap-x-6 sm:gap-y-7"
            aria-label={`${activeDistrict?.name ?? "Bhutan"} network statistics`}
          >
            {metrics.map((metric) => (
              <div key={metric.label} className="flex flex-col">
                <dt className="mt-1 text-sm text-[#625950]">{metric.label}</dt>
                <dd className="order-first text-2xl font-semibold tabular-nums sm:text-3xl">
                  {formatTotal(metric.value)}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
      {selectedDistrict && (
        <div
          ref={breakdownRef}
          className="mx-auto mt-12 w-full max-w-7xl border-t border-[#eadbc9] pt-8"
        >
          <h3 className="text-xl font-semibold" id="gewog-breakdown-title">
            Gewogs and Chiwogs in {selectedDistrict.name}
          </h3>
          <p className="mt-2 text-sm text-[#625950]">
            Volunteer totals follow the registered location on each active VMIS
            profile. Open a Gewog to see its Chiwogs.
          </p>
          {overviewQuery.isPending ? (
            <p className="mt-5 text-sm text-[#625950]" role="status">
              Loading network geography…
            </p>
          ) : overviewQuery.isError ? null : !activeSummary ? (
            <p className="mt-5 text-sm text-[#625950]">
              No VMIS geography record is available for this Dzongkhag.
            </p>
          ) : detailCode !== selectedCode || detailQuery.isPending ? (
            <p className="mt-5 text-sm text-[#625950]" role="status">
              Loading Gewog and Chiwog totals…
            </p>
          ) : detailQuery.isError ? (
            <div className="mt-5 text-sm" role="alert">
              <p>Gewog and Chiwog totals could not be loaded.</p>
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => void detailQuery.refetch()}
              >
                Try again
              </Button>
            </div>
          ) : detailQuery.data?.id === activeSummary.id ? (
            detailQuery.data.gewogs.length > 0 ? (
              <div ref={gewogListRef} className="mt-5">
                <Combobox
                  items={detailQuery.data.gewogs}
                  value={
                    detailQuery.data.gewogs.find(
                      (gewog) => gewog.id === openGewogs[0]
                    ) ?? null
                  }
                  itemToStringLabel={(gewog) => gewog.name}
                  itemToStringValue={(gewog) => gewog.id}
                  onValueChange={(gewog) => {
                    if (gewog) setOpenGewogs([gewog.id])
                  }}
                >
                  <ComboboxTrigger
                    aria-label="Search Gewogs"
                    render={
                      <Button
                        variant="outline"
                        className="mb-4 w-full justify-between border-[#e7ddd2] bg-white sm:w-64"
                      />
                    }
                  >
                    Search Gewogs
                  </ComboboxTrigger>
                  <ComboboxContent className="w-72 max-w-[calc(100vw-2rem)]">
                    <ComboboxInput
                      showTrigger={false}
                      placeholder="Search Gewogs…"
                      aria-label="Search Gewogs"
                      autoComplete="off"
                    />
                    <ComboboxEmpty>No Gewog matches your search.</ComboboxEmpty>
                    <ComboboxList>
                      {(gewog) => (
                        <ComboboxItem key={gewog.id} value={gewog}>
                          {gewog.name}
                        </ComboboxItem>
                      )}
                    </ComboboxList>
                  </ComboboxContent>
                </Combobox>
                <Accordion
                  multiple
                  value={openGewogs}
                  onValueChange={setOpenGewogs}
                  className="overflow-hidden rounded-xl border border-[#eadbc9] bg-white"
                >
                  {detailQuery.data.gewogs.map((gewog) => (
                    <AccordionItem
                      key={gewog.id}
                      value={gewog.id}
                      className="border-[#eadbc9]"
                    >
                      <AccordionTrigger className="min-h-14 cursor-pointer items-center gap-3 px-4 hover:no-underline sm:px-5">
                        <span className="flex flex-1 flex-wrap items-center justify-between gap-2 pr-4">
                          <span>{gewog.name} Gewog</span>
                          <span className="text-xs font-normal text-[#625950]">
                            {formatTotal(gewog.volunteers)}{" "}
                            {gewog.volunteers === 1
                              ? "volunteer"
                              : "volunteers"}{" "}
                            · {gewog.chiwog_count} Chiwogs
                          </span>
                        </span>
                      </AccordionTrigger>
                      <AccordionContent className="px-4 sm:px-5">
                        {gewog.chiwogs.length > 0 ? (
                          <ul className="divide-y divide-[#eadbc9]">
                            {gewog.chiwogs.map((chiwog) => (
                              <li
                                key={chiwog.id}
                                className="flex items-center justify-between gap-4 py-2.5"
                              >
                                <span>{chiwog.name}</span>
                                <span className="shrink-0 font-medium tabular-nums">
                                  {formatTotal(chiwog.volunteers)}{" "}
                                  {chiwog.volunteers === 1
                                    ? "volunteer"
                                    : "volunteers"}
                                </span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-[#625950]">
                            No Chiwogs are recorded for this Gewog.
                          </p>
                        )}
                      </AccordionContent>
                    </AccordionItem>
                  ))}
                </Accordion>
              </div>
            ) : (
              <p className="mt-5 text-sm text-[#625950]">
                No Gewogs are recorded for this Dzongkhag.
              </p>
            )
          ) : null}
        </div>
      )}
    </section>
  )
}
