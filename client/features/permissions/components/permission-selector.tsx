"use client"

import { ChevronDown } from "lucide-react"

import type { PermissionCode } from "@/features/permissions/types/permission"

type PermissionGroup = {
  title: string
  permissions: { code: PermissionCode; label: string }[]
}

type PermissionSelectorProps = {
  groups: PermissionGroup[]
  value: PermissionCode[]
  onChange: (code: PermissionCode) => void
  error?: string
}

export function PermissionSelector({
  groups,
  value,
  onChange,
  error,
}: PermissionSelectorProps) {
  return (
    <fieldset className="min-w-0">
      <div className="mb-2 flex items-end justify-between gap-3">
        <legend className="text-sm font-medium">
          Permissions <span aria-hidden="true">*</span>
        </legend>
        <span className="text-xs text-muted-foreground">
          {value.length} of{" "}
          {groups.reduce((total, group) => total + group.permissions.length, 0)}{" "}
          selected
        </span>
      </div>
      <div
        className={`overflow-hidden rounded-lg border bg-card ${error ? "border-destructive" : "border-border"}`}
      >
        {groups.map((group, groupIndex) => {
          const selectedInGroup = group.permissions.filter((item) =>
            value.includes(item.code)
          ).length
          return (
            <details
              key={group.title}
              open={groupIndex === 0}
              className="group/permissions"
            >
              <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3 px-3 text-sm font-medium outline-none hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
                <span>
                  {group.title}
                  <span className="ml-2 text-xs font-normal text-muted-foreground">
                    {selectedInGroup}/{group.permissions.length}
                  </span>
                </span>
                <ChevronDown className="size-4 text-muted-foreground transition-transform group-open/permissions:rotate-180" />
              </summary>
              <div className="grid gap-1 px-3 pb-3 sm:grid-cols-2">
                {group.permissions.map((permission) => (
                  <label
                    key={permission.code}
                    className="flex min-h-9 cursor-pointer items-center gap-2.5 rounded-md px-2 text-sm hover:bg-muted/50"
                  >
                    <input
                      type="checkbox"
                      checked={value.includes(permission.code)}
                      onChange={() => onChange(permission.code)}
                      className="size-4 shrink-0 accent-primary-button focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                    />
                    <span>{permission.label}</span>
                  </label>
                ))}
              </div>
            </details>
          )
        })}
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      ) : null}
      <p className="mt-2 text-xs text-muted-foreground">
        Choose what members assigned to this role can access.
      </p>
    </fieldset>
  )
}
