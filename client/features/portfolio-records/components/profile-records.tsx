import { BadgeCheck, Trophy } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { StatusBadge } from "@/components/ui/status-badge"
import type { ApprovedRecord } from "../api"

const achievementDate = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "medium",
  timeZone: "UTC",
})

export function ProfileRecords({
  records = [],
}: {
  records?: ApprovedRecord[]
}) {
  const skills = records.filter((r) => r.kind === "SKILL"),
    achievements = records.filter((r) => r.kind === "ACHIEVEMENT")
  return (
    <div className="space-y-6">
      <section className="space-y-3">
        <h3 className="text-sm font-semibold">Skills</h3>
        {skills.length ? (
          <div className="flex flex-wrap gap-2">
            {skills.map((r) => (
              <Badge variant="secondary" key={r.id}>
                {r.is_verified !== false && (
                  <BadgeCheck aria-label="Verified" className="size-3" />
                )}
                {r.title}
                {r.is_verified === false && (
                  <span className="font-normal"> · Not reviewed</span>
                )}
              </Badge>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">No skills added yet.</p>
        )}
      </section>
      <section className="space-y-3">
        <h3 className="text-sm font-semibold">Achievements</h3>
        {achievements.length ? (
          <ul className="divide-y">
            {achievements.map((record) => (
              <li
                key={record.id}
                className="flex items-start gap-3 py-4 first:pt-0 last:pb-0"
              >
                <span
                  className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted text-muted-foreground"
                  aria-hidden="true"
                >
                  <Trophy className="size-4" />
                </span>
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
                    <h4 className="min-w-0 text-sm font-semibold [overflow-wrap:anywhere]">
                      {record.title}
                    </h4>
                    <StatusBadge>
                      {record.is_verified === false
                        ? "Not reviewed"
                        : "Verified"}
                    </StatusBadge>
                  </div>
                  {record.category_name && (
                    <p className="text-xs [overflow-wrap:anywhere] text-muted-foreground">
                      {record.category_name}
                    </p>
                  )}
                  {(record.issuer || record.achieved_on) && (
                    <dl className="flex flex-wrap gap-x-6 gap-y-2 text-sm">
                      {record.issuer && (
                        <div className="min-w-0">
                          <dt className="text-xs text-muted-foreground">
                            Issued by
                          </dt>
                          <dd className="[overflow-wrap:anywhere]">
                            {record.issuer}
                          </dd>
                        </div>
                      )}
                      {record.achieved_on && (
                        <div>
                          <dt className="text-xs text-muted-foreground">
                            Date obtained
                          </dt>
                          <dd>
                            <time dateTime={record.achieved_on}>
                              {achievementDate.format(
                                new Date(`${record.achieved_on}T00:00:00Z`)
                              )}
                            </time>
                          </dd>
                        </div>
                      )}
                    </dl>
                  )}
                  {record.description && (
                    <p className="text-sm leading-6 [overflow-wrap:anywhere] whitespace-pre-wrap">
                      {record.description}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">
            No achievements added yet.
          </p>
        )}
      </section>
    </div>
  )
}
