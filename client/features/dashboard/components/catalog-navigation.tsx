"use client"

import { Fragment, useRef, useState, type ReactNode } from "react"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { ChevronsUpDown } from "lucide-react"
import { Button } from "@/components/ui/button"
import { confirmLeave } from "@/lib/leave-guard"
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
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

export function CatalogNavigation({
  children,
  nestedContext,
  parentCrumbs = [],
}: {
  children?: ReactNode
  nestedContext?: string
  parentCrumbs?: { href: string; label: string }[]
}) {
  const pathname = usePathname().replace(/\/+$/, "") || "/"
  const router = useRouter()
  const { catalogs, groups } = useNavigation()
  const [search, setSearch] = useState("")
  const triggerRef = useRef<HTMLButtonElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const catalogItems = catalogs.flatMap((group) =>
    group.items.map((item) => ({ ...item, group: group.label }))
  )
  const catalogCurrent = catalogItems.find((item) =>
    routeMatches(pathname, item.href)
  )
  const matchingGroup = groups
    .filter((group) => group.id !== "catalogs")
    .flatMap((group) =>
      group.items
        .filter((item) => routeMatches(pathname, item.href))
        .map((item) => ({ group, item }))
    )
    .sort((a, b) => b.item.href.length - a.item.href.length)[0]
  const items = catalogCurrent
    ? catalogItems
    : (matchingGroup?.group.items.map((item) => ({
        ...item,
        group: matchingGroup.group.label,
      })) ?? [])
  const current =
    catalogCurrent ??
    items.find((item) => item.href === matchingGroup?.item.href)
  if (!current) return children
  const groupLabel = catalogCurrent
    ? "Categories & Frameworks"
    : matchingGroup!.group.label
  const pageContext = pathname !== current.href ? nestedContext : undefined

  return (
    <Breadcrumb
      aria-label={`${groupLabel} navigation`}
      className="min-w-0 flex-1"
    >
      <BreadcrumbList className="flex-nowrap gap-2 sm:gap-3">
        <BreadcrumbItem className="hidden min-w-0 shrink-0 lg:inline-flex">
          {catalogCurrent ? (
            <BreadcrumbLink
              render={<Link href="/dashboard/catalogs" />}
              className="rounded-sm whitespace-nowrap outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
            >
              Categories &amp; Frameworks
            </BreadcrumbLink>
          ) : (
            <span className="whitespace-nowrap">{groupLabel}</span>
          )}
        </BreadcrumbItem>
        <BreadcrumbSeparator className="hidden shrink-0 lg:block" />
        {pageContext ? (
          <>
            {[
              { href: current.href, label: current.label },
              ...parentCrumbs,
            ].map(({ href, label }) => (
              <Fragment key={href}>
                <BreadcrumbItem className="min-w-0">
                  <BreadcrumbLink
                    render={<Link href={href} />}
                    className="truncate rounded-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                    title={label}
                  >
                    {label}
                  </BreadcrumbLink>
                </BreadcrumbItem>
                <BreadcrumbSeparator className="shrink-0" />
              </Fragment>
            ))}
            <BreadcrumbItem className="min-w-0">
              <BreadcrumbPage
                className="truncate font-medium"
                title={pageContext}
              >
                {pageContext}
              </BreadcrumbPage>
            </BreadcrumbItem>
          </>
        ) : (
          <BreadcrumbItem className="min-w-0 flex-1 sm:flex-initial">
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
                if (item && item.href !== current.href)
                  confirmLeave(() => router.push(item.href))
              }}
            >
              <ComboboxTrigger
                ref={triggerRef}
                className="[&>svg:last-child]:hidden"
                aria-label={`Switch ${catalogCurrent ? "catalog" : groupLabel}, current: ${current.label}`}
                aria-current="page"
                render={
                  <Button
                    variant="ghost"
                    className="w-full max-w-full min-w-0 justify-between gap-2 px-2 sm:w-auto sm:px-3"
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
                <ChevronsUpDown
                  aria-hidden="true"
                  className="size-4 shrink-0 text-muted-foreground"
                />
              </ComboboxTrigger>
              <ComboboxContent
                initialFocus={searchRef}
                finalFocus={triggerRef}
                className="flex max-h-[min(26rem,var(--available-height))] w-80 max-w-[calc(100vw-2rem)] min-w-(--anchor-width) flex-col"
              >
                <ComboboxInput
                  ref={searchRef}
                  showTrigger={false}
                  aria-label={
                    catalogCurrent ? "Search catalogs" : `Search ${groupLabel}`
                  }
                  placeholder={
                    catalogCurrent
                      ? "Search catalogs…"
                      : `Search ${groupLabel}…`
                  }
                  autoComplete="off"
                />
                <ComboboxEmpty>No matching pages.</ComboboxEmpty>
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
          </BreadcrumbItem>
        )}
      </BreadcrumbList>
    </Breadcrumb>
  )
}
