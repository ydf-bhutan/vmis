import * as React from "react"
import { cn } from "cn"
import { useTightTable } from "@/hooks/use-tight-table"
import styles from "./table.module.css"

type MobileCell = "title" | "status" | "selection" | "action" | "wide"

function TableFrame({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="table-frame"
      className={cn(
        "min-w-0 overflow-clip rounded-lg border border-border bg-card",
        className
      )}
      {...props}
    />
  )
}

function Table({
  className,
  responsive,
  ...props
}: React.ComponentProps<"table"> & { responsive?: boolean }) {
  const container = useTightTable(responsive)
  return (
    <div
      ref={container}
      data-slot="table-container"
      className={cn(
        "relative w-full max-w-full min-w-0 overflow-x-auto overscroll-x-contain focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring",
        responsive && styles.responsive
      )}
    >
      <table
        data-slot="table"
        role="table"
        className={cn(
          "w-full caption-bottom text-sm [&_td]:py-2 [&_th]:py-2 [&_th]:text-sm",
          className
        )}
        {...props}
      />
    </div>
  )
}
function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return (
    <thead
      data-slot="table-header"
      role="rowgroup"
      className={cn("[&_tr]:border-b", className)}
      {...props}
    />
  )
}
function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody
      data-slot="table-body"
      role="rowgroup"
      className={cn("[&_tr:last-child]:border-0", className)}
      {...props}
    />
  )
}
function TableRow({ className, ...props }: React.ComponentProps<"tr">) {
  return (
    <tr
      data-slot="table-row"
      role="row"
      className={cn(
        "border-b border-border transition-colors hover:bg-muted/50",
        className
      )}
      {...props}
    />
  )
}
function TableHead({
  className,
  children,
  mobileControl,
  mobile,
  ...props
}: React.ComponentProps<"th"> & {
  mobileControl?: boolean | "selection"
  mobile?: "title"
}) {
  return (
    <th
      data-slot="table-head"
      data-mobile-control={mobileControl || undefined}
      data-mobile-cell={mobile}
      scope={props.scope ?? "col"}
      role={props.scope === "row" ? "rowheader" : "columnheader"}
      className={cn(
        "h-10 px-2 text-left align-middle font-medium text-muted-foreground",
        className
      )}
      {...props}
    >
      {children}
      {mobileControl === "selection" && (
        <span className={styles.selectionLabel} aria-hidden="true">
          Select this page
        </span>
      )}
    </th>
  )
}
function TableCell({
  className,
  children,
  mobile,
  mobileLabel,
  ...props
}: React.ComponentProps<"td"> & {
  mobile?: MobileCell
  mobileLabel?: string
}) {
  return (
    <td
      data-slot="table-cell"
      data-mobile-cell={mobile}
      role="cell"
      className={cn("p-2 align-middle", className)}
      {...props}
    >
      {mobileLabel && (
        <span className={styles.label} aria-hidden="true">
          {mobileLabel}
        </span>
      )}
      {children}
    </td>
  )
}
export {
  Table,
  TableFrame,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
}
