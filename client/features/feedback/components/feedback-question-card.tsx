import type { ReactNode } from "react"
import { Card, CardContent } from "@/components/ui/card"

export function FeedbackQuestionCard({
  number,
  prompt,
  format,
  required,
  hidden,
  children,
  actions,
}: {
  number: number
  prompt: string
  format: string
  required: boolean
  hidden?: boolean
  children: ReactNode
  actions?: ReactNode
}) {
  return (
    <Card>
      <CardContent className="space-y-5 px-5 sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
          <span>Question {number}</span>
          <span>
            {format}
            {" · "}
            {required ? "Required" : "Optional"}
            {hidden && " · Hidden"}
          </span>
        </div>
        <h3 className="text-base leading-6 font-medium [overflow-wrap:anywhere]">
          {prompt}
        </h3>
        {children}
        {actions && (
          <div className="flex flex-wrap items-center justify-end gap-1 border-t pt-3">
            {actions}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

export function FeedbackQuestionEditorCard({
  title,
  children,
  actions,
}: {
  title: string
  children: ReactNode
  actions: ReactNode
}) {
  return (
    <Card>
      <CardContent className="px-5 sm:px-6">
        <section aria-label={title} className="space-y-6">
          <h3 className="text-base font-semibold">{title}</h3>
          {children}
          <div className="flex flex-wrap justify-end gap-2">{actions}</div>
        </section>
      </CardContent>
    </Card>
  )
}

export function FeedbackChoicePreview({
  options,
  multiple,
}: {
  options: string[]
  multiple: boolean
}) {
  return (
    <ul className="space-y-2 text-sm text-muted-foreground">
      {options.map((option) => (
        <li key={option} className="flex min-w-0 items-start gap-3">
          <span
            aria-hidden="true"
            className={`mt-0.5 size-4 shrink-0 border border-input ${multiple ? "rounded-sm" : "rounded-full"}`}
          />
          <span className="min-w-0 [overflow-wrap:anywhere]">{option}</span>
        </li>
      ))}
    </ul>
  )
}
