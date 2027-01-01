import type { LucideIcon } from "lucide-react"
import { BannerPattern } from "@/components/banner-pattern"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { cn } from "@/lib/utils"

export type StatCard = {
  label: string
  /** Leave it out while the number is unknown. */
  value?: number | string | null
  icon?: LucideIcon
  note?: string
  /** Makes the card a button that filters the list below it. */
  onPress?: () => void
  pressed?: boolean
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
 * Numbers without a value show a placeholder while `pending`, then "—". Cards
 * that filter a list are left out when there is nothing to count or filter.
 */
export function StatCards({
  label,
  cards,
  pending = false,
  className,
}: {
  label: string
  cards: StatCard[]
  pending?: boolean
  className?: string
}) {
  const filters = cards.some((card) => card.onPress)
  if (filters && cards.every((card) => card.value === 0 && !card.pressed))
    return null
  // Numbers line up across a row, also when only some cards have a note.
  const valueRow = cards.some((card) => card.note)
    ? "relative"
    : "relative mt-auto"
  const grid = cn("grid gap-3", columns[Math.min(cards.length, 4)], className)
  if (!filters)
    return (
      <section aria-label={label} aria-busy={pending || undefined}>
        <dl className={cn(grid, "h-full")}>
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
  return (
    <div
      role="group"
      aria-label={label}
      aria-busy={pending || undefined}
      className={grid}
    >
      {cards.map((card) => {
        const content = (
          <>
            <BannerPattern variant="part" />
            <span className="relative">
              <StatLabel {...card} />
            </span>
            <span className={valueRow}>
              <StatValue value={card.value} pending={pending} />
            </span>
            {card.note && (
              <span className="relative text-xs text-muted-foreground">
                {card.note}
              </span>
            )}
          </>
        )
        return card.onPress ? (
          <Button
            key={card.label}
            variant="outline"
            data-slot="stat-card"
            aria-pressed={Boolean(card.pressed)}
            onClick={card.onPress}
            className={cn(
              surface,
              "font-normal whitespace-normal hover:bg-muted aria-pressed:border-primary-text aria-pressed:ring-1 aria-pressed:ring-primary-text focus-visible:aria-pressed:ring-3 dark:border-border dark:bg-card dark:hover:bg-muted dark:aria-pressed:border-primary-text"
            )}
          >
            {content}
          </Button>
        ) : (
          <div key={card.label} data-slot="stat-card" className={surface}>
            {content}
          </div>
        )
      })}
    </div>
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
