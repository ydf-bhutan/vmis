import type { ComponentProps } from "react"
import type { LucideIcon } from "lucide-react"
import { cn } from "cn"

export function PageTitle({
  className,
  icon: Icon,
  children,
  ...props
}: ComponentProps<"h1"> & { icon?: LucideIcon }) {
  return (
    <h1
      data-slot="page-title"
      className={cn(
        "text-xl font-semibold tracking-tight",
        Icon && "flex items-start gap-2",
        className
      )}
      {...props}
    >
      {Icon ? (
        <>
          <span className="flex h-7 shrink-0 items-center">
            <Icon aria-hidden="true" className="size-5" />
          </span>
          <span className="min-w-0 [overflow-wrap:anywhere]">{children}</span>
        </>
      ) : (
        children
      )}
    </h1>
  )
}
