import type { ComponentProps, ReactNode } from "react"
import { cn } from "cn"

export function ListToolbar({
  children,
  actions,
  className,
  ...props
}: ComponentProps<"div"> & { actions?: ReactNode }) {
  return (
    <div
      data-slot="list-toolbar"
      className={cn("flex min-w-0 flex-wrap items-center gap-3", className)}
      {...props}
    >
      {children}
      {actions && (
        <div
          data-slot="list-toolbar-actions"
          className="ml-auto flex max-w-full flex-wrap items-center justify-end gap-2"
        >
          {actions}
        </div>
      )}
    </div>
  )
}
