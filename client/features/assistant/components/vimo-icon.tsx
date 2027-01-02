import { VimoMark } from "@/features/assistant/components/vimo-mark"
import { cn } from "cn"

export function VimoIcon({ className }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-grid size-8 shrink-0 place-items-center rounded-full bg-muted text-foreground",
        className
      )}
    >
      <VimoMark className="size-[57%]" />
    </span>
  )
}
