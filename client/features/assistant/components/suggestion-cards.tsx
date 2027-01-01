import { cn } from "cn"
import { BannerPattern } from "@/components/banner-pattern"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import type { Suggestion } from "../lib/suggestions"

const grid = "grid grid-cols-2 gap-2.5 @lg:grid-cols-4"

/** One large card, a wide one beside it, then small ones filling the corner. */
function place(index: number, count: number) {
  if (count === 1) return "col-span-full min-h-24"
  if (count === 2) return "col-span-full min-h-24 @lg:col-span-2"
  if (index === 0) return "col-span-full min-h-32 @lg:col-span-2 @lg:row-span-2"
  const small = count > 3 && index > 1
  return small ? "min-h-24" : "col-span-full min-h-20 @lg:col-span-2"
}

export function SuggestionCards({
  suggestions,
  disabled,
  onSelect,
}: {
  suggestions: Suggestion[]
  disabled: boolean
  onSelect: (text: string) => void
}) {
  return (
    <div className="@container">
      <ul aria-label="Suggested questions" className={grid}>
        {suggestions.map(({ text, icon: Icon }, index) => {
          const featured = index === 0
          const small = suggestions.length > 3 && index > 1
          return (
            <li
              key={text}
              className={cn("flex", place(index, suggestions.length))}
            >
              <Button
                variant="outline"
                className={cn(
                  "group/pattern relative h-auto w-full flex-col items-start justify-between gap-3 overflow-hidden rounded-xl bg-card p-3.5 text-left leading-5 font-normal whitespace-normal",
                  // The palest layer would vanish on the usual hover background.
                  !small &&
                    "hover:border-pattern/60 hover:bg-card dark:hover:bg-card"
                )}
                disabled={disabled}
                onClick={() => onSelect(text)}
              >
                {!small && (
                  <BannerPattern
                    variant={featured ? "stackedLarge" : "stackedSmall"}
                  />
                )}
                <Icon
                  aria-hidden="true"
                  className={cn(
                    "relative text-muted-foreground",
                    featured ? "size-5" : "size-4"
                  )}
                />
                <span
                  className={cn(
                    "relative",
                    featured && "max-w-56 text-base font-medium text-balance"
                  )}
                >
                  {text}
                </span>
              </Button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export function SuggestionCardsPending() {
  return (
    <div className="@container">
      <div className={grid}>
        {[0, 1, 2, 3].map((index) => (
          <div
            key={index}
            className={cn(
              "flex flex-col justify-between gap-3 rounded-xl border bg-card p-3.5",
              place(index, 4)
            )}
          >
            <Skeleton className={index ? "size-4" : "size-5"} />
            <div className="w-full">
              <Skeleton
                className={cn("my-0.5 h-4", index ? "w-4/5" : "w-40")}
              />
              {index !== 1 && (
                <Skeleton
                  className={cn("mt-1 mb-0.5 h-4", index ? "w-3/5" : "w-28")}
                />
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
