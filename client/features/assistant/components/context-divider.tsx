import { cn } from "cn"
import type { ContextMark } from "../hooks/use-assistant"

const labels = {
  compact: {
    running: "Summarizing older messages…",
    done: "Older messages summarized",
    partial:
      "Some older messages summarized. Type /compact to continue with the rest",
    stopped: "Summarizing stopped",
    unneeded: "This chat is still short, nothing to summarize yet",
  },
  clear: {
    running: "Clearing Vimo's memory of this chat…",
    done: "Vimo starts fresh from here",
    partial: "Vimo starts fresh from here",
    stopped: "Clearing stopped",
    unneeded: "Vimo starts fresh from here",
  },
}

/** A wavy line across the chat where Vimo's memory of it changed. */
export function ContextDivider({ mark }: { mark: ContextMark }) {
  const running = mark.status === "running"
  const wave = (
    <span
      aria-hidden="true"
      className={cn("vimo-wave min-w-6 flex-1", running && "vimo-wave-moving")}
    />
  )
  return (
    <div className="flex items-center gap-3 py-1 text-xs text-muted-foreground">
      {wave}
      <p role="status" className="max-w-[75%] text-center text-balance">
        <span className={running ? "vimo-shimmer" : undefined}>
          {mark.status === "failed"
            ? mark.message
            : labels[mark.kind][mark.status]}
        </span>
      </p>
      {wave}
    </div>
  )
}
