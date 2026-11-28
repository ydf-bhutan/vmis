"use client"

import { useState } from "react"
import Link from "next/link"
import { ChevronRight, Search, Shapes } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { useNavigation } from "../hooks/use-navigation"
import { catalogPermissions } from "../lib/navigation"

function CatalogHub() {
  const [query, setQuery] = useState("")
  const { catalogs } = useNavigation()
  const search = query.trim().toLocaleLowerCase()
  const filtered = catalogs
    .map((group) => ({
      ...group,
      items: group.items.filter((item) =>
        [group.label, item.label, item.description, ...(item.aliases ?? [])]
          .join(" ")
          .toLocaleLowerCase()
          .includes(search)
      ),
    }))
    .filter((group) => group.items.length > 0)
  const count = filtered.reduce((total, group) => total + group.items.length, 0)

  return (
    <main className="mx-auto w-full max-w-[1300px] p-5 sm:p-7 lg:p-8">
      <div className="mb-5">
        <div className="mb-2 flex items-center gap-2 text-xs font-medium text-primary-text">
          Reference catalogs
        </div>
        <PageTitle icon={Shapes}>Categories &amp; Frameworks</PageTitle>
        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
          Manage the shared choices and frameworks used across volunteer
          profiles, organizations / institutions and activities.
        </p>
      </div>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-md">
          <Label htmlFor="catalog-search" className="sr-only">
            Search categories and frameworks
          </Label>
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            id="catalog-search"
            type="search"
            placeholder="Search skills, SDGs, locations…"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            className="bg-card pl-9"
          />
        </div>
        <p role="status" className="text-xs text-muted-foreground">
          {count} {count === 1 ? "catalog" : "catalogs"}
          {query ? " found" : " available"}
        </p>
      </div>
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        {filtered.map((group) => (
          <section
            key={group.id}
            aria-labelledby={`catalog-group-${group.id}`}
            className="min-w-0"
          >
            <h2
              id={`catalog-group-${group.id}`}
              className="mb-3 text-sm font-semibold"
            >
              {group.label}
            </h2>
            <Card className="gap-0 py-0">
              <ul className="divide-y divide-border">
                {group.items.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-labelledby={`catalog-${item.href.split("/").at(-1)}`}
                      aria-describedby={`catalog-description-${item.href.split("/").at(-1)}`}
                      className="group/catalog flex min-h-16 items-center gap-3 px-3 py-3 transition-colors outline-none hover:bg-accent/40 focus-visible:bg-accent/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset motion-reduce:transition-none sm:px-4"
                    >
                      <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-orange-50 text-primary-text">
                        <item.icon aria-hidden="true" className="size-[18px]" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <h3
                          id={`catalog-${item.href.split("/").at(-1)}`}
                          className="text-sm font-semibold"
                        >
                          {item.label}
                        </h3>
                        <span
                          id={`catalog-description-${item.href.split("/").at(-1)}`}
                          title={item.description}
                          className="mt-0.5 block truncate text-xs leading-5 text-muted-foreground"
                        >
                          {item.description}
                        </span>
                      </div>
                      <ChevronRight
                        aria-hidden="true"
                        className="size-4 shrink-0 text-muted-foreground group-hover/catalog:text-primary-text"
                      />
                    </Link>
                  </li>
                ))}
              </ul>
            </Card>
          </section>
        ))}
        {count === 0 && (
          <EmptyState
            className="xl:col-span-2"
            icon={Search}
            title="No matching catalogs"
            description="Try another name, framework or topic."
            action={
              <Button variant="outline" onClick={() => setQuery("")}>
                Clear search
              </Button>
            }
          />
        )}
      </div>
    </main>
  )
}

export function CatalogHubPage() {
  return (
    <PermissionGate permissions={catalogPermissions} mode="any">
      <CatalogHub />
    </PermissionGate>
  )
}
