import { BadgeCheck } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import type { ApprovedRecord } from "../api"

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
            {achievements.map((r) => (
              <li
                key={r.id}
                className="min-w-0 space-y-1 py-3 first:pt-0 last:pb-0"
              >
                <p className="text-xs text-muted-foreground">
                  {r.category_name}
                </p>
                <p className="text-sm font-medium [overflow-wrap:anywhere]">
                  {r.title}
                </p>
                <p className="text-xs text-muted-foreground">
                  {r.is_verified === false
                    ? "Not reviewed · Verification not required"
                    : "Verified by programme staff"}
                </p>
                <p className="text-xs [overflow-wrap:anywhere] text-muted-foreground">
                  {r.issuer}
                  {r.achieved_on
                    ? ` · ${new Intl.DateTimeFormat("en-GB", { dateStyle: "medium", timeZone: "UTC" }).format(new Date(`${r.achieved_on}T00:00:00Z`))}`
                    : ""}
                </p>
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
