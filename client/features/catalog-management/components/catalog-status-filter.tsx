"use client"

import { ToolbarFilter } from "@/components/toolbar-filter"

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
  return (
    <ToolbarFilter
      label="Status"
      className="w-40"
      value={value}
      disabled={disabled}
      options={[
        ...(allowInactive ? [{ value: "all", label: "All statuses" }] : []),
        { value: "active", label: "Active" },
        ...(allowInactive ? [{ value: "inactive", label: "Inactive" }] : []),
      ]}
      onChange={(next) => {
        if (
          next === "active" ||
          (allowInactive && (next === "all" || next === "inactive"))
        )
          onChange(next)
      }}
    />
  )
}
