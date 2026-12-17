import type { ReactNode } from "react"
import { Card, CardContent } from "@/components/ui/card"

export function FeedbackResponseQuestion({
  index,
  prompt,
  promptId,
  required,
  disabled,
  error,
  children,
}: {
  index: number
  prompt: string
  promptId?: string
  required?: boolean
  disabled?: boolean
  error?: string
  children: ReactNode
}) {
  return (
    <Card>
      <CardContent className="px-5 py-1 sm:px-6 sm:py-2">
        <fieldset className="w-full min-w-0" disabled={disabled}>
          <legend className="w-full max-w-full wrap-anywhere">
            <span className="block text-xs text-muted-foreground">
              Question {index + 1}
              {required && <span> · Required</span>}
            </span>
            <span
              id={promptId}
              className="mt-2 block text-sm leading-6 font-semibold"
            >
              {prompt}
            </span>
          </legend>
          <div className="mt-4">{children}</div>
          {error && (
            <p role="alert" className="mt-3 text-sm text-destructive">
              {error}
            </p>
          )}
        </fieldset>
      </CardContent>
    </Card>
  )
}
