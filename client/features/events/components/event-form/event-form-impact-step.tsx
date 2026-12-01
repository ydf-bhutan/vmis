"use client"

import { X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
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
  const { values, options, update, search, setSearch, fieldErrors } = context
  function updateImpactSelection(
    key: "focusAreaIds" | "sdgIds" | "gnhPillarIds",
    ids: string[]
  ) {
    if (key === "focusAreaIds") update("focusAreaIds", ids)
    else if (key === "sdgIds") update("sdgIds", ids)
    else update("gnhPillarIds", ids)
  }
  return (
    <div className="space-y-6">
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
        <div key={group.title} className="space-y-2">
          <div className="flex items-baseline justify-between gap-3">
            <div>
              <p className="text-sm font-medium">{group.title}</p>
              <p className="mt-1 text-xs text-muted-foreground">
                {group.description}
              </p>
            </div>
            {values[group.key].length > 0 && (
              <span className="shrink-0 text-xs text-muted-foreground">
                {values[group.key].length} selected
              </span>
            )}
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
              onValueChange={(selected) => {
                const availableIds = new Set(group.rows.map((item) => item.id))
                const retained = values[group.key].filter(
                  (id) => !availableIds.has(id)
                )
                updateImpactSelection(group.key, [
                  ...retained,
                  ...selected.map((item) => item.id),
                ])
              }}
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
              <ComboboxInput
                placeholder={group.placeholder.replace(
                  "Search",
                  "Select or search"
                )}
                aria-label={group.title}
                aria-invalid={Boolean(fieldErrors[group.key])}
                className="w-full bg-card"
              />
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
                <div
                  className="flex flex-wrap items-center gap-2 pt-1"
                  aria-label={`Selected ${group.title.toLowerCase()}`}
                >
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
                        className="h-7 max-w-full gap-1 px-2 hover:bg-accent hover:text-accent-foreground"
                      >
                        <span className="truncate">{item.name}</span>
                        <X aria-hidden="true" className="size-3.5 shrink-0" />
                      </Button>
                    ))}
                  {values[group.key]
                    .filter((id) => !group.rows.some((item) => item.id === id))
                    .map((id) => (
                      <Button
                        key={id}
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          updateImpactSelection(
                            group.key,
                            values[group.key].filter((value) => value !== id)
                          )
                        }
                        className="h-7 gap-1 px-2 hover:bg-accent hover:text-accent-foreground"
                        aria-label="Remove unavailable selection"
                      >
                        Unavailable selection{" "}
                        <X aria-hidden="true" className="size-3.5" />
                      </Button>
                    ))}
                  {values[group.key].length > 1 && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => updateImpactSelection(group.key, [])}
                      className="h-7 px-2 text-xs text-muted-foreground"
                    >
                      Clear all
                    </Button>
                  )}
                </div>
              )}
            </Combobox>
          )}
          {fieldErrors[group.key] && (
            <FieldError>{fieldErrors[group.key]}</FieldError>
          )}
        </div>
      ))}
    </div>
  )
}
