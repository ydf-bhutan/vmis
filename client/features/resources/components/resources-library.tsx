"use client"

import { useMemo, useState } from "react"
import { Download, Eye, FileText, Search, Video } from "lucide-react"

import { ListEmptyState } from "@/components/empty-state"
import { Badge } from "@/components/ui/badge"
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  resources,
  type ResourceItem,
  type ResourceKind,
} from "@/features/resources/data/resources"

const yearItems = [
  { value: "all", label: "All years" },
  ...[...new Set(resources.map((resource) => resource.year))]
    .sort((a, b) => b - a)
    .map((year) => ({ value: String(year), label: String(year) })),
]

const sortItems = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title A–Z" },
]

function ResourceCard({ resource }: { resource: ResourceItem }) {
  return (
    <li>
      <Card className="h-full gap-0 rounded-2xl border border-[#e3ddd5] bg-white py-0 shadow-none ring-0">
        <CardContent className="flex h-full flex-col p-5 sm:p-7">
          <div className="flex items-start gap-4">
            <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-[#fff1df] text-primary-text">
              <FileText aria-hidden="true" className="size-5" />
            </span>
            <div className="min-w-0">
              <h3 className="text-lg leading-6 font-semibold break-words text-[#29231d]">
                {resource.title}
              </h3>
              <p className="mt-3 text-sm leading-6 text-[#625950]">
                {resource.description}
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap gap-2">
            <Badge className="bg-[#fff1df] text-primary-text">
              {resource.year}
            </Badge>
            <Badge variant="outline">{resource.format}</Badge>
            <Badge variant="outline">{resource.size}</Badge>
            <Badge variant="outline">{resource.date}</Badge>
          </div>

          <div className="mt-auto flex flex-col gap-2 pt-7 sm:flex-row">
            {resource.kind === "document" ? (
              <Button
                nativeButton={false}
                render={<a href={resource.href} download />}
              >
                <Download aria-hidden="true" /> Download
              </Button>
            ) : (
              <Button
                variant="outline"
                nativeButton={false}
                render={
                  <a
                    href={resource.href}
                    target="_blank"
                    rel="noopener noreferrer"
                  />
                }
                className="w-full border-[#ddd5ca] sm:w-auto"
              >
                <Eye aria-hidden="true" /> View
              </Button>
            )}
          </div>
        </CardContent>
      </Card>
    </li>
  )
}

export function ResourcesLibrary() {
  const [kind, setKind] = useState<ResourceKind>("document")
  const [search, setSearch] = useState("")
  const [year, setYear] = useState("all")
  const [sort, setSort] = useState("newest")

  const visibleResources = useMemo(() => {
    const query = search.trim().toLocaleLowerCase()
    return resources
      .filter(
        (resource) =>
          resource.kind === kind &&
          (year === "all" || resource.year === Number(year)) &&
          (!query ||
            `${resource.title} ${resource.description} ${resource.format}`
              .toLocaleLowerCase()
              .includes(query))
      )
      .sort((a, b) => {
        if (sort === "oldest") return a.timestamp - b.timestamp
        if (sort === "title") return a.title.localeCompare(b.title)
        return b.timestamp - a.timestamp
      })
  }, [kind, search, sort, year])

  return (
    <section
      aria-labelledby="resource-library-title"
      className="bg-[#fafaf9] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
            Resource library
          </p>
          <h2
            id="resource-library-title"
            className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl"
          >
            Find what you need to take part.
          </h2>
          <p className="mt-4 text-sm leading-7 text-[#625950] sm:text-base">
            Search Y-VIA guidance, programme information and safeguarding
            documents. New learning materials will be added as they become
            available.
          </p>
        </div>

        <div className="mt-8 max-w-5xl">
          <div>
            <Tabs
              value={kind}
              onValueChange={(value) => {
                if (value === "document" || value === "video") setKind(value)
              }}
              className="w-full sm:w-auto"
            >
              <TabsList className="w-full border border-[#ddd5ca] bg-white sm:w-fit">
                <TabsTrigger value="document" className="px-4">
                  <FileText aria-hidden="true" /> Documents
                </TabsTrigger>
                <TabsTrigger value="video" className="px-4">
                  <Video aria-hidden="true" /> Videos
                </TabsTrigger>
              </TabsList>
            </Tabs>
          </div>

          <div
            role="search"
            aria-label="Filter resources"
            className="mt-5 grid gap-4 md:grid-cols-2 lg:grid-cols-[minmax(16rem,24rem)_10rem_11rem]"
          >
            <Field className="md:col-span-2 lg:col-span-1">
              <div className="relative">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2"
                />
                <Input
                  id="resource-search"
                  type="search"
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search resources..."
                  className="border bg-white pl-10"
                />
              </div>
            </Field>
            <Field>
              <Select
                items={yearItems}
                value={year}
                onValueChange={(value) => setYear(value ?? "all")}
              >
                <SelectTrigger
                  id="resource-year"
                  className="border bg-white px-3.5"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent align="start">
                  {yearItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <Select
                items={sortItems}
                value={sort}
                onValueChange={(value) => setSort(value ?? "newest")}
              >
                <SelectTrigger
                  id="resource-sort"
                  className="border bg-white px-3.5"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent align="start">
                  {sortItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
          </div>
        </div>

        {visibleResources.length > 0 ? (
          <ul
            aria-label="Available resources"
            className="mt-8 grid gap-5 lg:grid-cols-2"
          >
            {visibleResources.map((resource) => (
              <ResourceCard key={resource.id} resource={resource} />
            ))}
          </ul>
        ) : (
          <ListEmptyState
            className="mt-8"
            icon={kind === "video" ? Video : FileText}
            title={
              kind === "video" ? "No video resources yet" : "No resources yet"
            }
            description="Resources will appear here when they are available."
            filtered={Boolean(search.trim() || year !== "all")}
            onReset={() => {
              setSearch("")
              setYear("all")
            }}
          />
        )}
      </div>
    </section>
  )
}
