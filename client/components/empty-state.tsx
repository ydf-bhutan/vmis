import type { ReactNode } from "react"
import { FolderSearch, type LucideIcon } from "lucide-react"
import { cn } from "cn"
import { Button } from "@/components/ui/button"
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty"

export function EmptyState({
  title,
  description,
  icon: Icon = FolderSearch,
  action,
  className,
}: {
  title: string
  description?: ReactNode
  icon?: LucideIcon
  action?: ReactNode
  className?: string
}) {
  return (
    <Empty
      role="status"
      className={cn(
        "rounded-lg border border-dashed border-border bg-card py-12 sm:py-14",
        className
      )}
    >
      <EmptyHeader>
        <EmptyMedia variant="icon">
          <Icon aria-hidden="true" />
        </EmptyMedia>
        <EmptyTitle role="heading" aria-level={2} className="font-semibold">
          {title}
        </EmptyTitle>
        {description && <EmptyDescription>{description}</EmptyDescription>}
      </EmptyHeader>
      {action && (
        <EmptyContent>
          <div className="flex max-w-full flex-wrap items-center justify-center gap-2">
            {action}
          </div>
        </EmptyContent>
      )}
    </Empty>
  )
}

export function ListEmptyState({
  filtered,
  onReset,
  createAction,
  ...props
}: Omit<Parameters<typeof EmptyState>[0], "action"> & {
  filtered: boolean
  onReset: () => void
  createAction?: ReactNode
}) {
  return (
    <EmptyState
      {...props}
      title={filtered ? "No matching results" : props.title}
      description={
        filtered
          ? "Try a different search or clear your filters to see more results."
          : props.description
      }
      action={
        filtered ? (
          <Button variant="outline" onClick={onReset}>
            Clear filters
          </Button>
        ) : (
          createAction
        )
      }
    />
  )
}
