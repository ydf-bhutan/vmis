import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"

export function FeedbackNumericScale({
  label,
  min = 1,
  max,
  minLabel,
  maxLabel,
  value,
  disabled,
  onChange,
}: {
  label: string
  min?: number
  max: number
  minLabel?: string | null
  maxLabel?: string | null
  value?: number
  disabled?: boolean
  onChange: (value: number) => void
}) {
  return (
    <div className="w-full max-w-xl">
      <RadioGroup
        aria-label={label}
        value={value === undefined ? "" : String(value)}
        onValueChange={(next) => onChange(Number(next))}
        disabled={disabled}
        className="grid w-full grid-cols-[repeat(auto-fit,minmax(2.5rem,1fr))] gap-2"
      >
        {Array.from({ length: max - min + 1 }, (_, index) => index + min).map(
          (rating) => (
            <Label
              key={rating}
              className="flex min-h-12 min-w-0 cursor-pointer flex-col items-center justify-center gap-2 text-sm font-normal text-muted-foreground has-[[data-checked]]:font-medium has-[[data-checked]]:text-foreground has-[[data-disabled]]:cursor-not-allowed has-[[data-disabled]]:opacity-50"
            >
              <span aria-hidden="true">{rating}</span>
              <RadioGroupItem
                value={String(rating)}
                aria-label={`${rating} out of ${max}`}
              />
            </Label>
          )
        )}
      </RadioGroup>
      {(minLabel || maxLabel) && (
        <div className="mt-2 flex justify-between gap-4 text-xs text-muted-foreground">
          <span className="min-w-0 wrap-break-word">{minLabel}</span>
          <span className="min-w-0 text-right wrap-break-word">{maxLabel}</span>
        </div>
      )}
    </div>
  )
}
