"use client"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import type { EventFormStepContext } from "./event-form-step-context"

export function EventFormImpactStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const { values, options, toggleId, search, setSearch, selectedOption } =
    context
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
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <p className="text-sm font-medium">{group.title}</p>
              <p className="text-xs text-muted-foreground">
                {group.description}
              </p>
            </div>
            <Input
              aria-label={group.placeholder}
              placeholder={group.placeholder}
              value={search[group.searchKey]}
              onChange={(event) =>
                setSearch((current) => ({
                  ...current,
                  [group.searchKey]: event.target.value,
                }))
              }
              className="h-9 bg-card sm:max-w-xs"
            />
          </div>
          {options.isPending ? (
            <p className="mt-3 text-sm text-muted-foreground">
              Loading options…
            </p>
          ) : options.isError ||
            options.data?.failedCatalogs.includes(group.catalogKey) ? (
            <div role="alert" className="mt-3 text-sm text-destructive">
              Could not load {group.title.toLowerCase()}.{" "}
              <Button
                type="button"
                size="sm"
                variant="link"
                onClick={() => void options.refetch()}
                className="h-auto p-0"
              >
                Retry
              </Button>
            </div>
          ) : (
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {group.rows
                .filter((item) => selectedOption(group.searchKey, item.name))
                .map((item) => {
                  const key = group.key
                  const checked = values[key].includes(item.id)
                  return (
                    <label
                      key={item.id}
                      className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                    >
                      <Checkbox
                        checked={checked}
                        onCheckedChange={(value) =>
                          toggleId(key, item.id, value === true)
                        }
                      />
                      {item.name}
                    </label>
                  )
                })}
              {group.rows.filter((item) =>
                selectedOption(group.searchKey, item.name)
              ).length === 0 && (
                <p className="py-2 text-sm text-muted-foreground">
                  No matching records.
                </p>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  )
}
