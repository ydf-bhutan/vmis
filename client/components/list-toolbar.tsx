"use client"

import { useId, useState, type ComponentProps, type ReactNode } from "react"
import { cn } from "cn"
import { ChevronDown, RotateCcw, SlidersHorizontal } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip"
import styles from "./list-toolbar.module.css"

export function RefreshButton({
  onRefresh,
  refreshing,
  refreshLabel = "Refresh records",
}: {
  onRefresh: () => void
  refreshing?: boolean
  refreshLabel?: string
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Button
            type="button"
            variant="outline"
            size="icon"
            className="bg-card text-muted-foreground"
            aria-label={refreshLabel}
            aria-busy={refreshing}
            disabled={refreshing}
            onClick={onRefresh}
          />
        }
      >
        <RotateCcw
          aria-hidden="true"
          className={
            refreshing
              ? "motion-safe:animate-spin motion-safe:[animation-direction:reverse]"
              : undefined
          }
        />
      </TooltipTrigger>
      <TooltipContent>{refreshLabel}</TooltipContent>
    </Tooltip>
  )
}

export function ListToolbar({
  primaryControl,
  children,
  details,
  secondaryActions,
  actions,
  onRefresh,
  refreshing,
  refreshLabel = "Refresh records",
  compactLabel = secondaryActions ? "Options" : "Filters",
  activeCount = 0,
  className,
  ...props
}: ComponentProps<"div"> & {
  primaryControl?: ReactNode
  details?: ReactNode
  secondaryActions?: ReactNode
  actions?: ReactNode
  onRefresh?: () => void
  refreshing?: boolean
  refreshLabel?: string
  compactLabel?: string
  activeCount?: number
}) {
  const [expanded, setExpanded] = useState(false)
  const controlsId = useId()

  return (
    <div
      data-slot="list-toolbar"
      className={cn("@container/list-toolbar min-w-0", className)}
      {...props}
    >
      <div className={styles.layout}>
        {primaryControl && (
          <div className={styles.primaryControl}>{primaryControl}</div>
        )}
        <Button
          type="button"
          variant="outline"
          className={cn("bg-card", styles.disclosure)}
          aria-controls={controlsId}
          aria-expanded={expanded}
          onClick={() => setExpanded(!expanded)}
        >
          <SlidersHorizontal
            aria-hidden="true"
            className="text-muted-foreground"
          />
          {compactLabel}
          {activeCount > 0 && <span>({activeCount})</span>}
          <ChevronDown
            aria-hidden="true"
            className={cn(
              "size-3.5 text-muted-foreground",
              expanded && "rotate-180"
            )}
          />
        </Button>
        <div
          id={controlsId}
          data-expanded={expanded}
          className={styles.controls}
        >
          <div className={styles.filters}>{children}</div>
          {details && <div className={styles.details}>{details}</div>}
          <div className={styles.secondaryActions}>{secondaryActions}</div>
        </div>
        <div data-slot="list-toolbar-actions" className={styles.actions}>
          {onRefresh && (
            <RefreshButton
              onRefresh={onRefresh}
              refreshing={refreshing}
              refreshLabel={refreshLabel}
            />
          )}
          {actions}
        </div>
      </div>
    </div>
  )
}
