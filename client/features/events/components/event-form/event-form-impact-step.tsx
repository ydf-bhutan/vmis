"use client"

import { Search, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { EmptyState } from "@/components/empty-state"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import type { EventFormStepContext } from "./event-form-step-context"

export function EventFormImpactStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const { values, options, update, search, setSearch } = context
  function updateImpactSelection(
    key: "focusAreaIds" | "sdgIds" | "gnhPillarIds",
    ids: string[]
  ) {
    if (key === "focusAreaIds") update("focusAreaIds", ids)
    else if (key === "sdgIds") update("sdgIds", ids)
    else update("gnhPillarIds", ids)
  }
  return (
    <div className="space-y-4">
      {(
        [
          {
            title: "Focus areas",
            description:
              "Choose the programme areas this event directly supports.",
            key: "focusAreaIds",
            catalogKey: "focusAreas",
            searchKey: "focus",
            rows: options.data?.focusAreas ?? [],
            placeholder: "Search focus areas",
          },
          {
            title: "Sustainable Development Goals",
            description:
              "Select only the SDGs meaningfully connected to this event.",
            key: "sdgIds",
            catalogKey: "sdgs",
            searchKey: "sdg",
            rows: options.data?.sdgs ?? [],
            placeholder: "Search SDGs",
          },
          {
            title: "GNH pillars",
            description:
              "Identify the Gross National Happiness pillars supported.",
            key: "gnhPillarIds",
            catalogKey: "gnhPillars",
            searchKey: "gnh",
            rows: options.data?.gnhPillars ?? [],
            placeholder: "Search GNH pillars",
          },
        ] as const
      ).map((group) => (
        <div key={group.title} className="rounded-xl border bg-muted/10 p-4">
          <div>
            <div>
              <p className="text-sm font-medium">{group.title}</p>
              <p className="text-xs text-muted-foreground">
                {group.description}
              </p>
            </div>
          </div>
          {options.isPending ? (
            <div
              aria-busy="true"
              aria-label={`Loading ${group.title}`}
              className="mt-3 space-y-2"
            >
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-8 w-3/4" />
            </div>
          ) : options.isError ||
            options.data?.failedCatalogs.includes(group.catalogKey) ? (
            <div role="alert" className="mt-3 text-sm text-destructive">
              Could not load {group.title.toLowerCase()}.{" "}
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => void options.refetch()}
                className="h-auto p-0"
              >
                Retry
              </Button>
            </div>
          ) : group.rows.length === 0 ? (
            <EmptyState
              title={`No active ${group.title.toLowerCase()} available`}
              description={`There are currently no ${group.title.toLowerCase()} to connect with this event.`}
              className="mt-3 flex-none gap-2 p-4 py-5 sm:py-5 [&_[data-slot=empty-header]]:gap-1 [&_[data-slot=empty-icon]]:mb-0"
            />
          ) : (
            <Combobox
              multiple
              items={group.rows}
              value={group.rows.filter((item) =>
                values[group.key].includes(item.id)
              )}
              inputValue={search[group.searchKey]}
              onInputValueChange={(inputValue) =>
                setSearch((current) => ({
                  ...current,
                  [group.searchKey]: inputValue,
                }))
              }
              onValueChange={(selected) =>
                updateImpactSelection(
                  group.key,
                  selected.map((item) => item.id)
                )
              }
              itemToStringLabel={(item) => item.name}
              itemToStringValue={(item) => item.id}
              isItemEqualToValue={(item, value) => item.id === value.id}
              autoHighlight
              filter={(item, query) =>
                item.name
                  .toLocaleLowerCase()
                  .includes(query.trim().toLocaleLowerCase())
              }
            >
              <div className="relative mt-3">
                <Search
                  aria-hidden="true"
                  className="pointer-events-none absolute top-1/2 left-2.5 z-10 size-4 -translate-y-1/2 text-muted-foreground"
                />
                <ComboboxInput
                  showTrigger={false}
                  placeholder={group.placeholder}
                  aria-label={group.placeholder}
                  className="w-full bg-card [&_[data-slot=input-group-control]]:pl-9"
                />
              </div>
              <ComboboxContent className="max-w-[calc(100vw-2rem)]">
                <ComboboxEmpty>No matching records.</ComboboxEmpty>
                <ComboboxList>
                  {(item) => (
                    <ComboboxItem key={item.id} value={item}>
                      {item.name}
                    </ComboboxItem>
                  )}
                </ComboboxList>
              </ComboboxContent>
              {values[group.key].length > 0 && (
                <div className="mt-3 space-y-2 rounded-lg border bg-muted/20 p-3">
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-xs font-medium text-muted-foreground">
                      {values[group.key].length} selected
                    </p>
                    <Button
                      type="button"
                      variant="link"
                      size="sm"
                      onClick={() => updateImpactSelection(group.key, [])}
                      className="h-auto p-0 text-xs"
                    >
                      Clear all
                    </Button>
                  </div>
                  <div className="flex max-h-28 [scrollbar-width:thin] flex-wrap gap-2 overflow-y-auto overscroll-contain">
                    {group.rows
                      .filter((item) => values[group.key].includes(item.id))
                      .map((item) => (
                        <Button
                          key={item.id}
                          type="button"
                          variant="secondary"
                          size="sm"
                          aria-label={`Remove ${item.name}`}
                          onClick={() =>
                            updateImpactSelection(
                              group.key,
                              values[group.key].filter((id) => id !== item.id)
                            )
                          }
                          className="h-7 max-w-full gap-1 px-2"
                        >
                          <span className="truncate">{item.name}</span>
                          <X aria-hidden="true" className="size-3.5 shrink-0" />
                        </Button>
                      ))}
                  </div>
                </div>
              )}
            </Combobox>
          )}
        </div>
      ))}
    </div>
  )
}
