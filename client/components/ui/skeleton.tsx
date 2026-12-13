import { cn } from "cn"

function Skeleton({ className, role, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      data-slot="skeleton"
      role={role}
      aria-hidden={role ? undefined : true}
      className={cn("rounded-md bg-muted motion-safe:animate-pulse", className)}
      {...props}
    />
  )
}

export { Skeleton }
