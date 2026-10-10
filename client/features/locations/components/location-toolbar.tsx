"use client"

import type { ReactNode } from "react"
import { FilterBar } from "@/features/management/components/management-layout"
import { Choice } from "@/features/management/components/workflow-ui"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import type { StatusFilter } from "@/features/locations/types"

export function LocationToolbar({
  title,
  description,
  action,
  children,
  filters,
  activeCount = 0,
  onClear = () => {},
  onRefresh,
  refreshing,
  total,
  noun,
}: {
  title: string
  description: string
  action?: ReactNode
  children: ReactNode
  filters?: ReactNode
  activeCount?: number
  onClear?: () => void
  onRefresh: () => void
  refreshing?: boolean
  total?: number
  noun: string
}) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-base font-semibold">{title}</h2>
          <p className="mt-1 text-sm text-muted-foreground">{description}</p>
        </div>
        {action}
      </div>
      <FilterBar
        advanced={filters}
        activeCount={activeCount}
        onClear={onClear}
        onRefresh={onRefresh}
        refreshing={refreshing}
        total={total}
        noun={noun}
        showCount={total !== undefined || Boolean(refreshing)}
      >
        {children}
      </FilterBar>
    </div>
  )
}

export function StatusChoice({
  value,
  onChange,
}: {
  value: StatusFilter
  onChange: (value: StatusFilter) => void
}) {
  const access = usePermissions()
  return (
    <Choice
      label="Status"
      value={value}
      onChange={(next) => onChange(next as StatusFilter)}
      options={[
        { value: "active", label: "Active" },
        ...(access.can("locations.read_inactive")
          ? [
              { value: "inactive", label: "Inactive" },
              { value: "all", label: "All statuses" },
            ]
          : []),
      ]}
    />
  )
}
