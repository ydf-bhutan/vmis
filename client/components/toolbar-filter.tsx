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
  const text =
    props.value && props.value.toLowerCase() !== "all" && selected
      ? `${props.label}: ${selected.label}`
      : props.label
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="outline"
            disabled={props.disabled}
            aria-label={props.displayLabel ? text : undefined}
            className={cn(
              "h-auto min-h-8 max-w-full min-w-0 justify-start bg-card py-1 text-left whitespace-normal",
              props.className
            )}
          />
        }
      >
        <SlidersHorizontal
          aria-hidden="true"
          className="size-4 shrink-0 text-muted-foreground"
        />
        <span className="min-w-0 [overflow-wrap:anywhere]">
          {props.displayLabel ?? text}
        </span>
        <ChevronDown
          aria-hidden="true"
          className="ml-auto size-3.5 shrink-0 text-muted-foreground"
        />
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align="start"
        className="w-max max-w-[calc(100vw-2rem)]"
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
