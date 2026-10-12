"use client"

import { useId } from "react"
import { CalendarDays, CircleCheck, Clock3, MapPin } from "lucide-react"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import { Textarea } from "@/components/ui/textarea"
import { demoEvents } from "../data/demo-data"
import type { DemoEvent } from "../types/assistant"

export function AssistantContext({
  event,
  notes,
  onEventChange,
  onNotesChange,
  disabled,
}: {
  event: DemoEvent
  notes: string
  onEventChange: (id: string) => void
  onNotesChange: (value: string) => void
  disabled: boolean
}) {
  const id = useId()
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <Label htmlFor={`${id}-event`}>Selected event</Label>
        <Select
          value={event.id}
          onValueChange={(value) => value && onEventChange(value)}
          items={demoEvents.map((item) => ({
            value: item.id,
            label: item.title,
          }))}
          disabled={disabled}
        >
          <SelectTrigger
            id={`${id}-event`}
            aria-label="Selected event"
            className="h-10! w-full min-w-0"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {demoEvents.map((item) => (
              <SelectItem key={item.id} value={item.id}>
                {item.title}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="space-y-2 pt-2 text-xs text-muted-foreground">
          <p className="flex items-center gap-2">
            <CalendarDays className="size-3.5" />
            {event.date}
          </p>
          <p className="flex items-center gap-2">
            <MapPin className="size-3.5" />
            {event.location}
          </p>
        </div>
      </div>
      <Separator />
      <div>
        <p className="mb-4 text-xs font-medium">Sample event records</p>
        <dl className="space-y-3 text-xs">
          {[
            ["Registrations", event.registered],
            ["Verified participants", event.verified],
            ["Verified hours", event.hours],
            ["Pending reviews", event.pending],
          ].map(([label, value]) => (
            <div
              key={label}
              className="flex items-center justify-between gap-4"
            >
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="font-medium tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-4 flex items-start gap-2 text-xs leading-5 text-muted-foreground">
          {event.pending ? (
            <Clock3 className="mt-0.5 size-3.5 shrink-0" />
          ) : (
            <CircleCheck className="mt-0.5 size-3.5 shrink-0" />
          )}
          <span>
            {event.pending
              ? "Pending attendance is excluded from verified totals."
              : "All sample attendance is verified."}
          </span>
        </p>
      </div>
      <Separator />
      <div className="space-y-2">
        <Label htmlFor={`${id}-notes`}>
          Additional notes{" "}
          <span className="font-normal text-muted-foreground">(optional)</span>
        </Label>
        <Textarea
          id={`${id}-notes`}
          value={notes}
          onChange={(change) => onNotesChange(change.target.value)}
          disabled={disabled}
          maxLength={500}
          placeholder="Add an outcome, challenge, or detail…"
          className="min-h-28 resize-y text-sm leading-6"
        />
        <p className="text-[11px] leading-5 text-muted-foreground">
          User-provided notes are unverified. Context changes apply to your next
          message.
        </p>
      </div>
      <p className="text-[11px] leading-5 text-muted-foreground">
        These are sample records for the frontend preview.
      </p>
    </div>
  )
}
