"use client"

import { useEffect, useRef, useState } from "react"
import { ArrowUp, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group"
import { VimoCompanion } from "@/features/assistant/components/vimo-companion"
import { listCatalog } from "@/features/catalog-management/api/catalog-api"
import { ApiError } from "@/lib/api/http"
import { interpretShortlistRequest } from "../api/shortlists-api"
import type { ShortlistKind } from "../lib/routes"

export type VimoProposal = {
  assignmentType?: "ORGANIZATION" | "ADMINISTRATIVE_AREA"
  minHours?: string
  maxHours?: string
  skill?: { id: string; name: string }
}

export type ShortlistSearch = {
  pathname: string
  id: string
  kind: ShortlistKind
  onApply: (filters: VimoProposal) => void
}

export function VimoShortlistSearch({
  id,
  kind,
  onApply,
  onChat,
  onClose,
  motionEnabled,
}: ShortlistSearch & {
  onChat: () => void
  onClose: () => void
  motionEnabled: boolean
}) {
  const [input, setInput] = useState("")
  const [notice, setNotice] = useState("")
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const example =
    kind === "coordinator"
      ? "Who among our cluster coordinators knows first aid and has put in 20 or more hours?"
      : "Who among our volunteers knows first aid and has put in 20 or more hours?"

  useEffect(() => () => pending.current?.abort(), [])

  async function find() {
    if (pending.current || !input.trim()) return
    setNotice("")
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    try {
      const intent = await interpretShortlistRequest(
        id,
        kind,
        input,
        controller.signal
      )
      if (controller.signal.aborted) return
      if (intent.outcome !== "match") {
        setNotice(
          intent.outcome === "clarify"
            ? "Which skill, hours threshold, or appointment type should I look for?"
            : "I can search by one verified skill, verified hours, and coordinator appointment type."
        )
        return
      }
      let skill: VimoProposal["skill"]
      if (intent.skill_name) {
        const results = await listCatalog(
          "skills",
          { search: intent.skill_name, page: 1, status: "active" },
          controller.signal
        )
        if (controller.signal.aborted) return
        const exact = results.data.find(
          (item) => item.name.toLowerCase() === intent.skill_name?.toLowerCase()
        )
        if (!exact) {
          setNotice(
            "I couldn’t identify that skill. Use the skill’s name from the Verified skill filter."
          )
          return
        }
        skill = { id: exact.id, name: exact.name }
      }
      onApply({
        assignmentType: intent.assignment_type ?? undefined,
        minHours: intent.min_hours ?? undefined,
        maxHours: intent.max_hours ?? undefined,
        skill,
      })
      onClose()
    } catch (error) {
      if (!controller.signal.aborted) {
        setNotice(
          error instanceof ApiError
            ? error.message
            : "Couldn?t complete the search. Try again or use the shortlist filters."
        )
      }
    } finally {
      if (pending.current === controller) {
        pending.current = null
        if (!controller.signal.aborted) setBusy(false)
      }
    }
  }

  return (
    <section
      aria-label="Vimo shortlist search"
      className="flex min-h-0 flex-1 flex-col"
    >
      <div className="flex h-11 shrink-0 items-center justify-between gap-2 border-b bg-card/70 px-3">
        <h2 className="truncate text-sm font-semibold">
          Vimo · Shortlist search
        </h2>
        <div className="flex items-center gap-1">
          <Button type="button" variant="ghost" size="sm" onClick={onChat}>
            General chat
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            aria-label="Close Vimo"
          >
            <X />
          </Button>
        </div>
      </div>
      <div className="flex min-h-0 flex-1 flex-col items-center justify-center overflow-y-auto px-4 py-6 text-center sm:px-7">
        <VimoCompanion
          compact
          motionEnabled={motionEnabled}
          state={busy ? "working" : undefined}
        />
        <h3 className="mt-2 text-2xl font-medium tracking-tight">
          Who are you looking for?
        </h3>
        <p className="mt-3 max-w-sm text-sm leading-6 text-muted-foreground">
          Describe the criteria. Vimo will show matching {kind}s in this
          shortlist.
        </p>
        <Button
          variant="outline"
          className="mt-5 h-auto py-2 text-left font-normal whitespace-normal"
          onClick={() => {
            setInput(example)
            setNotice("")
            composer.current?.focus()
          }}
          disabled={busy}
        >
          {example}
        </Button>
      </div>
      <form
        className="shrink-0 px-4 pt-3 pb-4 sm:px-7"
        onSubmit={(event) => {
          event.preventDefault()
          void find()
        }}
      >
        {notice && (
          <p role="status" className="mb-3 text-sm">
            {notice}
          </p>
        )}
        <InputGroup className="rounded-2xl bg-card! opacity-100!">
          <InputGroupTextarea
            ref={composer}
            value={input}
            maxLength={300}
            disabled={busy}
            aria-label="Shortlist criteria"
            placeholder="Describe who to find…"
            className="px-4 pt-4 text-base leading-6 md:text-sm"
            onChange={(event) => {
              setInput(event.target.value)
              setNotice("")
            }}
            onKeyDown={(event) => {
              if (
                event.key === "Enter" &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing
              ) {
                event.preventDefault()
                void find()
              }
            }}
          />
          <InputGroupAddon align="block-end" className="justify-end px-3 pb-3">
            <Button type="submit" size="sm" disabled={busy || !input.trim()}>
              <ArrowUp /> {busy ? "Finding matches…" : "Find matches"}
            </Button>
          </InputGroupAddon>
        </InputGroup>
        <p className="mt-2 px-1 text-xs text-muted-foreground">
          Use skills, verified hours, or appointment type. Leave out personal
          details.
        </p>
      </form>
    </section>
  )
}
