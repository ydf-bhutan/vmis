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
      className={cn(
        "@container/list-toolbar flex min-w-0 flex-wrap items-center gap-2",
        className
      )}
      {...props}
    >
      {children}
      {actions && (
        <div
          data-slot="list-toolbar-actions"
          className="ml-auto flex max-w-full min-w-0 flex-wrap items-center justify-end gap-2 empty:hidden @max-lg/list-toolbar:[&>[data-slot=button]]:max-w-full @max-lg/list-toolbar:[&>[data-slot=button]:not([data-size^=icon])]:h-auto @max-lg/list-toolbar:[&>[data-slot=button]:not([data-size^=icon])]:min-h-8 @max-lg/list-toolbar:[&>[data-slot=button]:not([data-size^=icon])]:py-1 @max-lg/list-toolbar:[&>[data-slot=button]:not([data-size^=icon])]:whitespace-normal"
        >
          {actions}
        </div>
      )}
    </div>
  )
}
