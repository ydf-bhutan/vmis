"use client"

import { Info, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Switch } from "@/components/ui/switch"
import type { EventFormStepContext } from "./event-form-step-context"

export function EventFormAudienceStep({
  context,
}: {
  context: EventFormStepContext
}) {
  const {
    values,
    fieldErrors,
    update,
    audienceSearch,
    setAudienceSearch,
    setOrganizationPage,
    selectedOrganizations,
    selectedDzongkhags,
    toggleAudienceTarget,
    organizationsQuery,
    dzongkhagsQuery,
    countriesQuery,
    bhutanId,
  } = context
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between rounded-lg border px-4 py-4">
        <div>
          <Label htmlFor="visible-volunteers">All volunteers</Label>
          <p className="text-sm text-muted-foreground">
            Make this event visible to all registered volunteers when it is
            published.
          </p>
        </div>
        <Switch
          id="visible-volunteers"
          checked={values.visibleToAll}
          onCheckedChange={(checked) => update("visibleToAll", checked)}
        />
      </div>
      {!values.visibleToAll && (
        <>
          <div className="rounded-xl border bg-muted/10 p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
      <p className="text-sm font-medium">Select Organization / Institution</p>
                <p className="text-xs text-muted-foreground">
                  Choose organizations / institutions whose volunteers can view this event.
                </p>
              </div>
              <Input
                aria-label="Search organizations / institutions"
                placeholder="Search organization / institution"
                value={audienceSearch.organization}
                onChange={(event) => {
                  setAudienceSearch((current) => ({
                    ...current,
                    organization: event.target.value,
                  }))
                  setOrganizationPage(1)
                }}
                className="bg-card sm:max-w-xs"
              />
            </div>
            {organizationsQuery.isPending ? (
              <p className="mt-3 text-sm text-muted-foreground">
                Loading active Organizations / Institutions…
              </p>
            ) : organizationsQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load Organizations / Institutions.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => void organizationsQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : (
              <>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {organizationsQuery.data.data.map((organization) => (
                    <label
                      key={organization.id}
                      className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                    >
                      <Checkbox
                        checked={values.organizationIds.includes(
                          organization.id
                        )}
                        onCheckedChange={(checked) =>
                          toggleAudienceTarget(
                            "organizationIds",
                            organization,
                            checked === true
                          )
                        }
                      />
                      {organization.name}
                    </label>
                  ))}
                  {organizationsQuery.data.data.length === 0 && (
                    <p className="py-2 text-sm text-muted-foreground">
                      No active organizations / institutions match your search.
                    </p>
                  )}
                </div>
                {organizationsQuery.data.meta.total_pages > 1 && (
                  <div className="mt-3 flex items-center justify-between border-t pt-3 text-xs text-muted-foreground">
                    <span>
                      Page {organizationsQuery.data.meta.page} of{" "}
                      {organizationsQuery.data.meta.total_pages}
                    </span>
                    <div className="flex gap-2">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!organizationsQuery.data.meta.has_previous}
                        onClick={() =>
                          setOrganizationPage((page) => Math.max(1, page - 1))
                        }
                      >
                        Previous
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={!organizationsQuery.data.meta.has_next}
                        onClick={() => setOrganizationPage((page) => page + 1)}
                      >
                        Next
                      </Button>
                    </div>
                  </div>
                )}
              </>
            )}
            {selectedOrganizations.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
                {selectedOrganizations.map((organization) => (
                  <Button
                    key={organization.id}
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toggleAudienceTarget(
                        "organizationIds",
                        organization,
                        false
                      )
                    }
                    className="gap-1"
                  >
                    {organization.name}
                    <X className="size-3.5" />
                  </Button>
                ))}
              </div>
            )}
          </div>
          <div className="rounded-xl border bg-muted/10 p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <p className="text-sm font-medium">Select Dzongkhag</p>
                <p className="text-xs text-muted-foreground">
                  Choose Dzongkhags where volunteers can view this event.
                </p>
              </div>
              <Input
                aria-label="Search Dzongkhags"
                placeholder="Search Dzongkhag"
                value={audienceSearch.dzongkhag}
                onChange={(event) =>
                  setAudienceSearch((current) => ({
                    ...current,
                    dzongkhag: event.target.value,
                  }))
                }
                className="bg-card sm:max-w-xs"
              />
            </div>
            {countriesQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load countries.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => void countriesQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : !bhutanId ? (
              <p className="mt-3 text-sm text-muted-foreground">
                Bhutan’s active Dzongkhags are unavailable.
              </p>
            ) : dzongkhagsQuery.isPending ? (
              <p className="mt-3 text-sm text-muted-foreground">
                Loading Dzongkhags…
              </p>
            ) : dzongkhagsQuery.isError ? (
              <div role="alert" className="mt-3 text-sm text-destructive">
                Could not load Dzongkhags.{" "}
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => void dzongkhagsQuery.refetch()}
                  className="h-auto p-0"
                >
                  Retry
                </Button>
              </div>
            ) : (
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {dzongkhagsQuery.data.data.map((dzongkhag) => {
                  const row = { id: dzongkhag.id, name: dzongkhag.name }
                  return (
                    <label
                      key={row.id}
                      className="flex items-center gap-2 rounded-md px-1 py-1 text-sm"
                    >
                      <Checkbox
                        checked={values.dzongkhagIds.includes(row.id)}
                        onCheckedChange={(checked) =>
                          toggleAudienceTarget(
                            "dzongkhagIds",
                            row,
                            checked === true
                          )
                        }
                      />
                      {row.name}
                    </label>
                  )
                })}
                {dzongkhagsQuery.data.data.length === 0 && (
                  <p className="py-2 text-sm text-muted-foreground">
                    No Dzongkhags match your search.
                  </p>
                )}
              </div>
            )}
            {selectedDzongkhags.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
                {selectedDzongkhags.map((dzongkhag) => (
                  <Button
                    key={dzongkhag.id}
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      toggleAudienceTarget("dzongkhagIds", dzongkhag, false)
                    }
                    className="gap-1"
                  >
                    {dzongkhag.name}
                    <X className="size-3.5" />
                  </Button>
                ))}
              </div>
            )}
          </div>
          {fieldErrors.audience && (
            <FieldError>{fieldErrors.audience}</FieldError>
          )}
          <div className="flex gap-2 rounded-lg border px-3 py-3 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <p>
                  Volunteers belonging to any selected Organization / Institution or located in
              any selected Dzongkhag can view this event. Age and gender
              requirements still determine who can register.
            </p>
          </div>
        </>
      )}
    </div>
  )
}
