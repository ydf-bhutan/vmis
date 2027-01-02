"use client"

import { cn } from "cn"
import { ChevronDown, SlidersHorizontal } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export function ToolbarFilter(props: {
  label: string
  options: { value: string; label: string }[]
  value: string
  onChange: (value: string) => void
  disabled?: boolean
  className?: string
  displayLabel?: string
}) {
  const selected = props.options.find((option) => option.value === props.value)
  // The first "", "all" or "any" choice means unfiltered. A later one is a real
  // choice, such as an "All users" audience next to "All audiences".
  const unfiltered = props.options.find((option) =>
    ["", "all", "any"].includes(option.value.toLowerCase())
  )
  const applied = selected && selected !== unfiltered ? selected : null
  const text = applied ? applied.label : props.label
  // Screen readers still hear which filter the chosen value belongs to.
  const name = applied ? `${props.label}: ${applied.label}` : props.label
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            disabled={props.disabled}
            aria-label={props.displayLabel ?? name}
            className={cn(
              "max-w-full min-w-0 justify-start bg-card text-left",
              props.className
            )}
          />
        }
      >
        <SlidersHorizontal
          aria-hidden="true"
          className="size-4 shrink-0 text-muted-foreground"
        />
        <span className="min-w-0 truncate leading-5">
          {props.displayLabel ?? text}
        </span>
        <ChevronDown
          aria-hidden="true"
          className="ml-auto size-3.5 shrink-0 text-muted-foreground"
        />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className="w-max max-w-(--available-width) min-w-(--anchor-width)"
      >
        <DropdownMenuRadioGroup
          value={props.value}
          onValueChange={props.onChange}
        >
          {props.options.map((option) => (
            <DropdownMenuRadioItem
              key={option.value}
              value={option.value}
              closeOnClick
              className="py-2 [overflow-wrap:anywhere] whitespace-normal"
            >
              {option.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
