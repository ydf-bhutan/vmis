"use client"

import { useMemo, useState } from "react"
import Image from "next/image"
import { Search } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Field } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  coordinators,
  type Coordinator,
} from "@/features/coordinators/data/coordinators"

const dzongkhags = [
  ...new Set(coordinators.map((person) => person.dzongkhag)),
].sort()
const organizations = [
  ...new Set(
    coordinators.flatMap((person) =>
      person.organization ? [person.organization] : []
    )
  ),
].sort()

const dzongkhagItems = [
  { value: "all", label: "All dzongkhags" },
  ...dzongkhags.map((name) => ({ value: name, label: name })),
]
const organizationItems = [
  { value: "all", label: "All organizations" },
  ...organizations.map((name) => ({ value: name, label: name })),
]

function CoordinatorCard({ person }: { person: Coordinator }) {
  return (
    <li>
      <article aria-labelledby={`coordinator-${person.id}`} className="h-full">
        <Card className="h-full gap-0 overflow-hidden rounded-2xl border border-[#e8e0d6] bg-white py-0 text-[#29231d] shadow-none ring-0">
          <div className="relative aspect-[4/3] w-full overflow-hidden">
            <Image
              src={person.image}
              alt={`Portrait of ${person.name}`}
              fill
              sizes="(max-width: 768px) 100vw, (max-width: 1024px) 50vw, 33vw"
              className="object-cover object-center"
            />
          </div>
          <CardContent className="flex flex-1 flex-col px-5 pt-5 pb-6">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <h3
                id={`coordinator-${person.id}`}
                className="text-lg font-semibold"
              >
                {person.name}
              </h3>
              <span className="rounded-full border border-[#e8e0d6] px-2.5 py-0.5 text-xs">
                {person.role}
              </span>
            </div>
            <p className="mt-2 text-sm text-[#625950]">{person.location}</p>
            <blockquote className="mt-6 border-t border-[#e8e0d6] pt-5 text-sm leading-6">
              <span
                aria-hidden="true"
                className="block font-serif text-4xl leading-none text-primary-text"
              >
                “
              </span>
              <p className="mt-1">{person.quote}</p>
            </blockquote>
          </CardContent>
        </Card>
      </article>
    </li>
  )
}

export function CoordinatorsDirectory() {
  const [search, setSearch] = useState("")
  const [dzongkhag, setDzongkhag] = useState("all")
  const [organization, setOrganization] = useState("all")

  const visible = useMemo(() => {
    const query = search.trim().toLocaleLowerCase()
    return coordinators.filter((person) => {
      const matchesSearch =
        !query ||
        [person.name, person.organization ?? "", person.location].some(
          (value) => value.toLocaleLowerCase().includes(query)
        )
      return (
        matchesSearch &&
        (dzongkhag === "all" || person.dzongkhag === dzongkhag) &&
        (organization === "all" || person.organization === organization)
      )
    })
  }, [search, dzongkhag, organization])

  function clearFilters() {
    setSearch("")
    setDzongkhag("all")
    setOrganization("all")
  }

  return (
    <section
      id="directory"
      aria-labelledby="directory-title"
      className="bg-[#fafaf9] px-5 py-20 text-[#29231d] sm:px-8 lg:py-24"
    >
      <div className="mx-auto max-w-7xl">
        <div className="max-w-2xl">
          <h2
            id="directory-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl"
          >
            Meet the people behind the action
          </h2>
          <p className="mt-4 text-base leading-8 text-[#50473d]">
            Our coordinators connect volunteers with local activities, encourage
            their participation, and help ensure their contributions are
            recorded and recognised.
          </p>
        </div>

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
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search by name or organization"
                  aria-label="Search by name or organization"
                  className="border bg-white pl-10"
                />
              </div>
            </Field>
            <Field>
              <Select
                items={dzongkhagItems}
                value={dzongkhag}
                onValueChange={(value) => setDzongkhag(value ?? "all")}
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
                onValueChange={(value) => setOrganization(value ?? "all")}
              >
                <SelectTrigger
                  id="coordinator-organization"
                  aria-label="Filter by organization"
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

        <p className="sr-only" role="status" aria-live="polite">
          {visible.length}{" "}
          {visible.length === 1 ? "coordinator" : "coordinators"} found
        </p>
        {visible.length > 0 ? (
          <ul className="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3 lg:gap-6">
            {visible.map((person) => (
              <CoordinatorCard key={person.id} person={person} />
            ))}
          </ul>
        ) : (
          <div className="mt-6 rounded-2xl border border-[#e8e0d6] bg-white px-6 py-12 text-center">
            <h3 className="text-lg font-semibold">No coordinators found</h3>
            <p className="mt-2 text-sm text-[#625950]">
              Try a different name or change the filters.
            </p>
            <Button
              onClick={clearFilters}
              variant="outline"
              className="mt-5 border-[#e1d9ce] bg-white text-[#29231d]"
            >
              Clear filters
            </Button>
          </div>
        )}
      </div>
    </section>
  )
}
