"use client"

import { Annoyed, Check, Frown, Laugh, Meh, Smile } from "lucide-react"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"

const faces = [Frown, Annoyed, Meh, Smile, Laugh]
const faceLabels = ["Very poor", "Poor", "Neutral", "Good", "Excellent"]

export function FeedbackFaceRatingPreview() {
  return (
    <div
      role="img"
      aria-label="Five faces from Very poor to Excellent"
      className="flex gap-1.5 text-muted-foreground"
    >
      {faces.map((Face, index) => (
        <Face key={faceLabels[index]} className="size-5" aria-hidden="true" />
      ))}
    </div>
  )
}

export function FeedbackFaceRating({
  label,
  rating,
  disabled,
  onChange,
}: {
  label: string
  rating?: number
  disabled: boolean
  onChange: (value: number) => void
}) {
  return (
    <RadioGroup
      value={rating === undefined ? "" : String(rating)}
      onValueChange={(value) => onChange(Number(value))}
      aria-label={label}
      disabled={disabled}
      className="grid-cols-5 gap-1"
    >
      {faces.map((Face, index) => {
        const value = index + 1
        const selected = value === rating
        return (
          <Label
            key={value}
            className="block min-w-0 cursor-pointer font-normal"
          >
            <RadioGroupItem
              value={String(value)}
              aria-label={`${value} out of 5, ${faceLabels[index]}`}
              className="peer sr-only"
            />
            <span
              aria-hidden="true"
              className="relative flex min-h-16 flex-col items-center justify-center gap-1 rounded-md border border-transparent px-0.5 py-1 text-center text-[0.6875rem] leading-tight peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-1 peer-data-checked:border-current peer-data-checked:bg-muted peer-data-checked:font-semibold"
            >
              <Face className="size-5" aria-hidden="true" />
              {selected && (
                <Check
                  className="absolute top-0.5 right-0.5 size-3"
                  aria-hidden="true"
                />
              )}
              {faceLabels[index]}
            </span>
          </Label>
        )
      })}
    </RadioGroup>
  )
}
