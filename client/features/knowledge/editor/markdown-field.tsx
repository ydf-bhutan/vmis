import { Textarea } from "@/components/ui/textarea"

export function MarkdownField({
  id,
  label,
  text,
  invalid,
  disabled,
  describedBy,
  onChange,
}: {
  id: string
  label: string
  text: string
  invalid?: boolean
  disabled?: boolean
  describedBy?: string
  onChange: (text: string) => void
}) {
  return (
    <Textarea
      id={id}
      value={text}
      rows={16}
      disabled={disabled}
      aria-label={label}
      aria-required="true"
      aria-invalid={invalid}
      aria-describedby={describedBy}
      placeholder={
        "## Borrowing equipment\n\nProjectors can be borrowed for two days."
      }
      onChange={(event) => onChange(event.target.value)}
      className="max-h-[70vh] min-h-72 resize-y bg-card font-mono text-sm"
    />
  )
}
