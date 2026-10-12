"use client"

import { Check, Copy, FilePenLine, Files } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import type { AssistantResult } from "../types/assistant"
import { VimoCompanion } from "./vimo-companion"

export function AssistantResponse({
  result,
  onDraft,
  onSources,
  onCopy,
  copied,
  motionEnabled,
}: {
  result: AssistantResult
  onDraft: () => void
  onSources: () => void
  onCopy: () => void
  copied: boolean
  motionEnabled: boolean
}) {
  return (
    <article className="flex min-w-0 gap-3" aria-label="Assistant response">
      <VimoCompanion state="complete" compact motionEnabled={motionEnabled} />
      <div className="min-w-0 flex-1 space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold">Vimo</span>
          <Badge
            variant="outline"
            className="text-[10px] text-muted-foreground"
          >
            Sample reply
          </Badge>
        </div>
        <div className="py-1">
          <p className="mb-2 text-[11px] text-muted-foreground">
            {result.task === "onboarding"
              ? "General sample guidance"
              : `${result.event.title} · Sample records`}
          </p>
          <h3 className="text-base leading-6 font-medium tracking-tight">
            {result.title}
          </h3>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            {result.description}
          </p>
          <ul className="mt-4 space-y-3">
            {result.points.map((point) => (
              <li key={point} className="flex gap-2.5 text-sm leading-6">
                <span className="mt-2 size-1.5 shrink-0 rounded-full bg-primary-text/70" />
                <span>{point}</span>
              </li>
            ))}
          </ul>
          <div className="mt-5 flex flex-wrap items-center gap-2">
            {result.report && (
              <Button size="sm" onClick={onDraft}>
                <FilePenLine className="size-3.5" />
                Review draft
              </Button>
            )}
            <Button variant="ghost" size="sm" onClick={onSources}>
              <Files className="size-3.5" />
              View sources ({result.sources.length})
            </Button>
            <Button
              variant="ghost"
              size="icon-sm"
              onClick={onCopy}
              aria-label="Copy assistant response"
            >
              {copied ? (
                <Check className="size-3.5" />
              ) : (
                <Copy className="size-3.5" />
              )}
            </Button>
          </div>
        </div>
      </div>
    </article>
  )
}
