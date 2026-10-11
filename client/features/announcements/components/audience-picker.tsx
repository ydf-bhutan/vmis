"use client"

import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import type { AudienceReference } from "../types/announcement"

export function AudiencePicker({
  label,
  options,
  value,
  onChange,
}: {
  label: string
  options: AudienceReference[]
  value: string[]
  onChange: (value: string[]) => void
}) {
  return (
    <fieldset className="min-w-0 rounded-lg border bg-card p-3">
      <legend className="px-1 text-sm font-medium">{label}</legend>
      <div className="mt-1 max-h-44 space-y-1 overflow-y-auto pr-1">
        {options.length ? (
          options.map((option) => {
            const checked = value.includes(option.id)
            return (
              <Label
                key={option.id}
                className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1.5 font-normal hover:bg-muted"
              >
                <Checkbox
                  checked={checked}
                  onCheckedChange={(next) =>
                    onChange(
                      next
                        ? [...value, option.id]
                        : value.filter((id) => id !== option.id)
                    )
                  }
                />
                <span className="min-w-0 truncate text-sm">{option.name}</span>
              </Label>
            )
          })
        ) : (
          <p className="px-2 py-3 text-sm text-muted-foreground">
            No active options available.
          </p>
        )}
      </div>
      <Input
        type="hidden"
        value={value.join(",")}
        readOnly
        aria-label={label}
      />
    </fieldset>
  )
}
