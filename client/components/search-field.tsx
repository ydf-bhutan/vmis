import type { ComponentProps } from "react"
import { Search } from "lucide-react"
import { Input } from "@/components/ui/input"

export function SearchField({
  label,
  placeholder = label,
  onChange,
  ...props
}: Omit<ComponentProps<"input">, "aria-label" | "className" | "onChange"> & {
  label: string
  onChange: (value: string) => void
}) {
  return (
    <div className="relative w-full max-w-[280px] min-w-0 @max-3xl/list-toolbar:max-w-none">
      <Search
        aria-hidden="true"
        className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        inputMode="search"
        enterKeyHint="search"
        {...props}
        aria-label={label}
        placeholder={placeholder}
        onChange={(event) => onChange(event.target.value)}
        className="bg-card pl-9"
      />
    </div>
  )
}
