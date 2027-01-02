import { Skeleton } from "@/components/ui/skeleton"
import { SuggestionCardsPending } from "./suggestion-cards"
import { VimoIcon } from "./vimo-icon"

export const VIMO_INTRODUCTION =
  "Ask about your events, service hours, notifications or how to use VMIS. I'll ask before changing anything."

/** The new-chat screen of AssistantWorkspace while the session is checked. */
export function AssistantPending() {
  return (
    <div
      data-slot="dashboard-session-pending"
      aria-busy="true"
      className="flex min-h-0 min-w-0 flex-1 flex-col"
    >
      <span role="status" className="sr-only">
        Checking your session…
      </span>
      <div className="flex h-11 shrink-0 items-center gap-2 border-b bg-card/70 px-4 sm:px-7">
        <Skeleton className="h-7 w-24" />
        <Skeleton className="h-7 w-20" />
      </div>
      <div className="flex min-h-0 flex-1 flex-col overflow-hidden before:flex-[2] after:flex-[3]">
        <div className="shrink-0 px-4 sm:px-7">
          <div className="mx-auto flex max-w-[720px] flex-col items-center pt-6 pb-4 text-center">
            <VimoIcon className="size-14" />
            <p className="mt-2 text-[1.625rem] font-medium tracking-tight sm:text-[2.125rem]">
              How can I help today?
            </p>
            <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
              {VIMO_INTRODUCTION}
            </p>
          </div>
        </div>
        <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pt-3 pb-4 sm:px-7">
          <div className="flex h-[8.125rem] flex-col justify-between rounded-2xl border border-input bg-card px-4 pt-5 pb-3">
            <Skeleton className="h-4 w-56 max-w-full" />
            <div className="flex justify-between">
              <Skeleton className="size-8" />
              <Skeleton className="size-8" />
            </div>
          </div>
        </div>
        <div className="mx-auto w-full max-w-[816px] shrink-0 px-4 pb-6 sm:px-7">
          <SuggestionCardsPending />
        </div>
      </div>
    </div>
  )
}
