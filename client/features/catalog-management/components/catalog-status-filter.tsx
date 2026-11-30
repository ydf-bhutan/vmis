"use client"

import { ChevronDown, ListFilter } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"

export type CatalogStatus = "all" | "active" | "inactive"

export function CatalogStatusFilter({
  value,
  onChange,
  allowInactive = true,
  disabled = false,
}: {
  value: CatalogStatus
  onChange: (value: CatalogStatus) => void
  allowInactive?: boolean
  disabled?: boolean
}) {
  const label =
    value === "all" ? "All" : value === "active" ? "Active" : "Inactive"
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            type="button"
            variant="outline"
            disabled={disabled}
            className="gap-2 bg-card"
          />
        }
      >
        <ListFilter aria-hidden="true" className="size-4" />
        {value === "all" ? "Status" : `Status: ${label}`}
        <ChevronDown aria-hidden="true" className="size-4" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-44">
        <DropdownMenuGroup>
          <DropdownMenuLabel>Status</DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={value}
            onValueChange={(next) => {
              if (
                next === "active" ||
                (allowInactive && (next === "all" || next === "inactive"))
              )
                onChange(next)
            }}
          >
            {allowInactive && (
              <DropdownMenuRadioItem value="all" closeOnClick>
                Status
              </DropdownMenuRadioItem>
            )}
            <DropdownMenuRadioItem value="active" closeOnClick>
              Active
            </DropdownMenuRadioItem>
            {allowInactive && (
              <DropdownMenuRadioItem value="inactive" closeOnClick>
                Inactive
              </DropdownMenuRadioItem>
            )}
          </DropdownMenuRadioGroup>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
