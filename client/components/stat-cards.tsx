import type { LucideIcon } from "lucide-react"
import { BannerPattern } from "@/components/banner-pattern"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"

export type StatCard = {
  label: string
  /** Leave it out while the number is unknown. */
  value?: number | string | null
  icon?: LucideIcon
  note?: string
}

const columns = [
  "",
  "grid-cols-1",
  "grid-cols-2",
  "grid-cols-2 sm:grid-cols-3",
  "grid-cols-2 lg:grid-cols-4",
]

const surface =
  "relative flex h-full min-w-0 flex-col items-stretch justify-start gap-1 rounded-xl border border-border bg-card p-4 text-left text-card-foreground"

/**
 * The number cards at the top of a page: at most four, what needs action first.
 * They only show numbers; the list's own menus filter it. Numbers without a
 * value show a placeholder while `pending`, then "—".
 */
export function StatCards({
  label,
  cards,
  pending = false,
  hideWhenZero = false,
  className,
}: {
  label: string
  cards: StatCard[]
  pending?: boolean
  /** For a list page: an empty list shows its own message and no cards. */
  hideWhenZero?: boolean
  className?: string
}) {
  if (hideWhenZero && cards.every((card) => card.value === 0)) return null
  // Numbers line up across a row, also when only some cards have a note.
  const valueRow = cards.some((card) => card.note)
    ? "relative"
    : "relative mt-auto"
  return (
    <section
      aria-label={label}
      aria-busy={pending || undefined}
      className={className}
    >
      <dl
        className={cn("grid h-full gap-3", columns[Math.min(cards.length, 4)])}
      >
        {cards.map((card) => (
          <div key={card.label} data-slot="stat-card" className={surface}>
            <BannerPattern variant="part" />
            <dt className="relative">
              <StatLabel {...card} />
            </dt>
            <dd className={valueRow}>
              <StatValue value={card.value} pending={pending} />
            </dd>
            {card.note && (
              <dd className="relative text-xs text-muted-foreground">
                {card.note}
              </dd>
            )}
          </div>
        ))}
      </dl>
    </section>
  )
}

/** Cards of the same size for a page that does not know its labels yet. */
export function StatCardsPending({ count }: { count: number }) {
  return (
    <div
      aria-hidden="true"
      className={cn("grid gap-3", columns[Math.min(count, 4)])}
    >
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className={surface}>
          <Skeleton className="h-5 w-32 max-w-full" />
          <div className="flex h-8 items-center">
            <Skeleton className="h-6 w-12" />
          </div>
        </div>
      ))}
    </div>
  )
}

function StatLabel({ label, icon: Icon }: StatCard) {
  return (
    <span className="flex items-start gap-2 text-sm text-muted-foreground">
      {Icon && <Icon aria-hidden="true" className="mt-0.5 size-4 shrink-0" />}
      <span className="min-w-0 break-words">{label}</span>
    </span>
  )
}

function StatValue({
  value,
  pending,
}: {
  value: StatCard["value"]
  pending: boolean
}) {
  return (
    <span className="flex min-h-8 items-center text-2xl font-semibold break-words tabular-nums">
      {value != null ? (
        typeof value === "number" ? (
          value.toLocaleString()
        ) : (
          value
        )
      ) : pending ? (
        <span
          data-slot="skeleton"
          aria-hidden="true"
          className="h-6 w-12 rounded-md bg-muted motion-safe:animate-pulse"
        />
      ) : (
        "—"
      )}
    </span>
  )
}
