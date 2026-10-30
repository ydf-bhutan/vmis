"use client"

import { useRef, useState, type ReactNode } from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { Button } from "@/components/ui/button"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import { useNavigation } from "../hooks/use-navigation"
import { routeMatches } from "../lib/navigation"

export function CatalogNavigation({ children }: { children?: ReactNode }) {
  const pathname = usePathname().replace(/\/+$/, "") || "/"
  const router = useRouter()
  const { catalogs } = useNavigation()
  const [search, setSearch] = useState("")
  const triggerRef = useRef<HTMLButtonElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const items = catalogs.flatMap((group) =>
    group.items.map((item) => ({ ...item, group: group.label }))
  )
  const current = items.find((item) => routeMatches(pathname, item.href))
  if (!current) return children
  const pageContext = pathname.endsWith("/new")
    ? "Add"
    : pathname.endsWith("/edit")
      ? "Edit"
      : undefined

  return (
    <Breadcrumb aria-label="Catalog navigation" className="min-w-0 flex-1">
      <BreadcrumbList className="flex-nowrap gap-2 sm:gap-3">
        <BreadcrumbItem className="hidden min-w-0 shrink-0 lg:inline-flex">
          <BreadcrumbLink
            render={<Link href="/dashboard/catalogs" />}
            className="rounded-sm whitespace-nowrap outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            Categories &amp; Frameworks
          </BreadcrumbLink>
        </BreadcrumbItem>
        <BreadcrumbSeparator className="hidden shrink-0 lg:block" />
        <BreadcrumbItem className="min-w-0 flex-1 gap-2 sm:flex-initial">
          <Combobox
            key={pathname}
            items={items}
            value={current}
            inputValue={search}
            onInputValueChange={setSearch}
            onOpenChange={(open) => {
              if (open) setSearch("")
            }}
            autoHighlight
            itemToStringLabel={(item) => item.label}
            itemToStringValue={(item) => item.href}
            filter={(item, query) =>
              [item.label, item.group, ...(item.aliases ?? [])]
                .join(" ")
                .toLocaleLowerCase()
                .includes(query.trim().toLocaleLowerCase())
            }
            onValueChange={(item) => {
              if (item && item.href !== current.href) router.push(item.href)
            }}
          >
            <ComboboxTrigger
              ref={triggerRef}
              aria-label={`Switch catalog, current: ${current.label}`}
              aria-current={pageContext ? undefined : "page"}
              render={
                <Button
                  variant="outline"
                  className="w-full min-w-0 justify-between gap-2 bg-card px-2 sm:w-52 sm:px-3"
                />
              }
            >
              <span className="flex min-w-0 items-center gap-2">
                <current.icon
                  aria-hidden="true"
                  className="size-4 shrink-0 text-primary-text"
                />
                <span className="truncate">{current.label}</span>
              </span>
            </ComboboxTrigger>
            <ComboboxContent
              initialFocus={searchRef}
              finalFocus={triggerRef}
              className="flex max-h-[min(26rem,var(--available-height))] w-80 max-w-[calc(100vw-2rem)] flex-col"
            >
              <ComboboxInput
                ref={searchRef}
                showTrigger={false}
                aria-label="Search catalogs"
                placeholder="Search catalogs…"
                autoComplete="off"
              />
              <ComboboxEmpty>No matching catalogs.</ComboboxEmpty>
              <ComboboxList
                className="max-h-none min-h-0 flex-1"
                data-lenis-prevent
              >
                {(item) => (
                  <ComboboxItem
                    key={item.href}
                    value={item}
                    className="gap-3 px-2 py-2"
                  >
                    <item.icon
                      aria-hidden="true"
                      className="size-4 shrink-0 text-muted-foreground"
                    />
                    <span className="min-w-0">
                      <span className="block text-sm">{item.label}</span>
                      <span className="block text-xs text-muted-foreground">
                        {item.group}
                      </span>
                    </span>
                  </ComboboxItem>
                )}
              </ComboboxList>
            </ComboboxContent>
          </Combobox>
          {pageContext && (
            <span
              aria-current="page"
              className="sr-only shrink-0 text-xs text-muted-foreground sm:not-sr-only"
            >
              {pageContext}
            </span>
          )}
        </BreadcrumbItem>
      </BreadcrumbList>
    </Breadcrumb>
  )
}
