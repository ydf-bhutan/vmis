"use client"

import { useState } from "react"
import Link from "next/link"
import { ArrowRight, Search } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useQuery } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import {
  listPublicCoordinators,
  directoryOptions,
} from "@/features/public-coordinators/api/directory-api"
import { CoordinatorCard } from "@/features/public-coordinators/components/coordinator-card"

export function CoordinatorsDirectory({
  featured = false,
}: {
  featured?: boolean
}) {
  const [search, setSearch] = useState("")
  const [dzongkhag, setDzongkhag] = useState("all")
  const [organization, setOrganization] = useState("all")

  const [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const params = new URLSearchParams({
    page: String(page),
    page_size: featured ? "3" : "12",
  })
  if (term) params.set("search", term)
  if (dzongkhag !== "all") params.set("dzongkhag", dzongkhag)
  if (organization !== "all") params.set("organization", organization)
  const query = useQuery({
    queryKey: ["public-coordinator-directory", params.toString()],
    queryFn: ({ signal }) => listPublicCoordinators(params, signal),
    staleTime: 0,
    refetchInterval: 30000,
  })
  const options = useQuery({
    queryKey: ["public-coordinator-directory", "options"],
    queryFn: ({ signal }) => directoryOptions(signal),
    enabled: !featured,
    staleTime: 0,
  })
  const dzongkhagItems = [
    { value: "all", label: "All dzongkhags" },
    ...(options.data?.dzongkhags ?? []).map((name) => ({
      value: name,
      label: name,
    })),
  ]
  const organizationItems = [
    { value: "all", label: "All organizations / institutions" },
    ...(options.data?.organizations ?? []).map((name) => ({
      value: name,
      label: name,
    })),
  ]
  const visible = query.data?.data ?? []

  function clearFilters() {
    setPage(1)
    setSearch("")
    setDzongkhag("all")
    setOrganization("all")
  }

  return (
    <section
      id="directory"
      aria-labelledby="directory-title"
      className="bg-[#fffdfa] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl">
          <h2
            id="directory-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl"
          >
            Meet the people behind the action
          </h2>
          {!featured && (
            <p className="mt-4 text-base leading-8 text-[#50473d]">
              Our coordinators connect volunteers with local activities,
              encourage their participation, and help ensure their contributions
              are recorded and recognised.
            </p>
          )}
        </div>

        {!featured && (
          <div className="mt-8 max-w-5xl">
            <div
              role="search"
              aria-label="Filter coordinators"
              className="grid gap-4 md:grid-cols-2 lg:grid-cols-[minmax(16rem,24rem)_11rem_13rem]"
            >
              <Field className="md:col-span-2 lg:col-span-1">
                <div className="relative">
                  <Search
                    aria-hidden="true"
                    className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2"
                  />
                  <Input
                    id="coordinator-search"
                    type="search"
                    value={search}
                    onChange={(event) => {
                      setSearch(event.target.value)
                      setPage(1)
                    }}
                    placeholder="Search by name or organization / institution"
                    aria-label="Search by name or organization / institution"
                    className="border bg-white pl-10"
                  />
                </div>
              </Field>
              <Field>
                <Select
                  items={dzongkhagItems}
                  value={dzongkhag}
                  onValueChange={(value) => {
                    setDzongkhag(value ?? "all")
                    setPage(1)
                  }}
                >
                  <SelectTrigger
                    id="coordinator-dzongkhag"
                    aria-label="Filter by dzongkhag"
                    className="border bg-white px-3.5"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent align="start">
                    {dzongkhagItems.map((item) => (
                      <SelectItem key={item.value} value={item.value}>
                        {item.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
              <Field>
                <Select
                  items={organizationItems}
                  value={organization}
                  onValueChange={(value) => {
                    setOrganization(value ?? "all")
                    setPage(1)
                  }}
                >
                  <SelectTrigger
                    id="coordinator-organization"
                    aria-label="Filter by organization / institution"
                    className="border bg-white px-3.5"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent align="start">
                    {organizationItems.map((item) => (
                      <SelectItem key={item.value} value={item.value}>
                        {item.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </Field>
            </div>
          </div>
        )}

        <p className="sr-only" role="status" aria-live="polite">
          {visible.length}{" "}
          {visible.length === 1 ? "coordinator" : "coordinators"} found
        </p>
        {options.isError && (
          <div role="alert" className="mt-4 text-sm">
            <p>Filter options could not be loaded.</p>
            <Button variant="outline" onClick={() => void options.refetch()}>
              Retry filters
            </Button>
          </div>
        )}
        {query.isPending ? (
          <p role="status" className="mt-6">
            Loading coordinators…
          </p>
        ) : query.isError ? (
          <div role="alert" className="mt-6 space-y-3">
            <p>Coordinator profiles could not be loaded.</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : visible.length > 0 ? (
          <ul className="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3 lg:gap-6">
            {visible.map((person) => (
              <li key={person.id}>
                <CoordinatorCard person={person} />
              </li>
            ))}
          </ul>
        ) : (
          <ListEmptyState
            className="mt-6"
            title="No coordinators yet"
            description="Coordinators will appear here when they are available."
            filtered={Boolean(
              search.trim() || dzongkhag !== "all" || organization !== "all"
            )}
            onReset={clearFilters}
          />
        )}
        {featured && query.isSuccess && visible.length > 0 && (
          <div className="mt-6">
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href="/coordinators#directory" />}
            >
              View coordinator directory <ArrowRight />
            </Button>
          </div>
        )}
        {!featured &&
          query.isSuccess &&
          (query.data.meta.total_pages > 1 || page > 1) && (
            <div className="mt-6 flex items-center justify-center gap-4">
              <Button
                variant="outline"
                disabled={page <= 1 || query.isFetching}
                onClick={() => setPage((p) => p - 1)}
              >
                Previous
              </Button>
              <p className="text-sm">
                Page {page} of {Math.max(page, query.data.meta.total_pages)}
              </p>
              <Button
                variant="outline"
                disabled={!query.data.meta.has_next || query.isFetching}
                onClick={() => setPage((p) => p + 1)}
              >
                Next
              </Button>
            </div>
          )}
      </div>
    </section>
  )
}
