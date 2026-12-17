import { Clock } from "lucide-react"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import type { ServiceHoursOverview } from "../api"

function formatHours(value: number) {
  return value.toLocaleString(undefined, { maximumFractionDigits: 1 })
}

/**
 * Total verified service with a volunteer / coordinator split. Volunteer-only
 * accounts see a single figure; coordinators see both kinds of service and
 * which one counts toward badges.
 */
export function ServiceHoursBreakdown({
  data,
  hasCoordinatorService,
}: {
  data: ServiceHoursOverview
  hasCoordinatorService: boolean
}) {
  const volunteer = Number(data.verified_hours)
  const coordinator = Number(data.coordinator_hours ?? 0)
  const pending = Number(data.pending_hours)
  const showSplit = hasCoordinatorService && data.coordinator_hours != null
  const total = showSplit
    ? Number(data.combined_hours ?? volunteer + coordinator)
    : volunteer
  const parts = [
    {
      key: "volunteer",
      label: "Volunteer",
      hint: "Counts toward badges",
      hours: volunteer,
      swatch: "bg-primary-button",
    },
    {
      key: "coordinator",
      label: "Coordination",
      hint: "Event coordination work",
      hours: coordinator,
      swatch: "bg-foreground/70",
    },
  ]
  const splitTotal = volunteer + coordinator

  return (
    <section aria-labelledby="service-hours-heading" className="min-w-0">
      <Card className="h-full">
        <CardHeader>
          <h2
            id="service-hours-heading"
            className="text-sm font-medium text-muted-foreground"
          >
            {showSplit ? "Verified service hours" : "Verified volunteer hours"}
          </h2>
          <p className="tabular-nums">
            <span className="text-4xl font-semibold tracking-tight">
              {formatHours(total)}
            </span>
            <span className="ml-1.5 text-muted-foreground">h</span>
          </p>
        </CardHeader>
        <CardContent className="flex flex-1 flex-col gap-5">
          {showSplit && (
            <div className="space-y-4">
              <div
                aria-hidden="true"
                className="flex h-2.5 gap-0.5 overflow-hidden rounded-full bg-muted"
              >
                {splitTotal > 0 &&
                  parts.map(
                    (part) =>
                      part.hours > 0 && (
                        <span
                          key={part.key}
                          className={cn("h-full", part.swatch)}
                          style={{
                            width: `${(part.hours / splitTotal) * 100}%`,
                          }}
                        />
                      )
                  )}
              </div>
              <dl className="grid grid-cols-2 gap-4">
                {parts.map((part) => (
                  <div key={part.key} className="min-w-0">
                    <dt className="flex items-center gap-2 text-sm text-muted-foreground">
                      <span
                        aria-hidden="true"
                        className={cn(
                          "size-2.5 shrink-0 rounded-full",
                          part.swatch
                        )}
                      />
                      {part.label}
                    </dt>
                    <dd className="mt-1">
                      <span className="text-lg font-semibold tabular-nums">
                        {formatHours(part.hours)} h
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        {part.hint}
                      </span>
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}

          <p className="mt-auto flex items-center gap-2 border-t pt-4 text-sm text-muted-foreground">
            <Clock aria-hidden="true" className="size-4 shrink-0" />
            {pending > 0 ? (
              <span>
                <span className="font-medium text-foreground tabular-nums">
                  {formatHours(pending)} h
                </span>{" "}
                of volunteer hours awaiting review
              </span>
            ) : (
              "No volunteer hours awaiting review"
            )}
          </p>
        </CardContent>
      </Card>
    </section>
  )
}
