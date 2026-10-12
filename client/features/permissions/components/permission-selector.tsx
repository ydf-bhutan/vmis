"use client"

import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import type { PermissionGroup } from "@/features/permissions/data/permission-groups"
import type { PermissionCode } from "@/features/permissions/types/permission"

type PermissionSelectorProps = {
  groups: PermissionGroup[]
  value: PermissionCode[]
  onChange: (permissions: PermissionCode[]) => void
  error?: string
}

export function PermissionSelector({
  groups,
  value,
  onChange,
  error,
}: PermissionSelectorProps) {
  const allPermissionCodes = groups.flatMap((group) =>
    group.permissions.map((permission) => permission.code)
  )
  const selectedCount = allPermissionCodes.filter((code) =>
    value.includes(code)
  ).length
  const allSelected =
    allPermissionCodes.length > 0 && selectedCount === allPermissionCodes.length

  function setSelection(codes: PermissionCode[], selected: boolean) {
    const codeSet = new Set(codes)
    onChange(
      selected
        ? [...new Set([...value, ...codes])]
        : value.filter((code) => !codeSet.has(code))
    )
  }

  return (
    <fieldset className="min-w-0">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <legend className="text-sm font-semibold">
            Permissions <span aria-hidden="true">*</span>
          </legend>
          <p className="mt-1 text-xs text-muted-foreground">
            Choose the actions members with this role can perform.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-full border border-border bg-card px-2.5 py-1 text-xs font-medium text-muted-foreground">
            {selectedCount} of {allPermissionCodes.length} selected
          </span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => setSelection(allPermissionCodes, !allSelected)}
            disabled={allPermissionCodes.length === 0}
          >
            {allSelected ? "Clear all permissions" : "Select all permissions"}
          </Button>
        </div>
      </div>
      <Accordion
        multiple
        defaultValue={groups[0] ? [groups[0].module] : []}
        className={`overflow-hidden rounded-lg border bg-card ${error ? "border-destructive" : "border-border"}`}
      >
        {groups.map((group) => {
          const selectedInGroup = group.permissions.filter((item) =>
            value.includes(item.code)
          ).length
          return (
            <AccordionItem
              key={group.module}
              value={group.module}
              className="border-border/70"
            >
              <AccordionTrigger className="min-h-12 cursor-pointer items-center gap-3 rounded-none bg-muted/20 px-4 text-sm font-semibold hover:no-underline focus-visible:ring-inset">
                <span className="flex min-w-0 flex-wrap items-center gap-2">
                  {group.title}
                  <span className="shrink-0 rounded-full border border-border bg-background px-2 py-0.5 text-xs font-medium text-muted-foreground">
                    {selectedInGroup} / {group.permissions.length}
                  </span>
                </span>
              </AccordionTrigger>
              <AccordionContent className="pb-0">
                <div className="flex justify-end px-3 pt-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={group.permissions.length === 0}
                    onClick={() =>
                      setSelection(
                        group.permissions.map((permission) => permission.code),
                        selectedInGroup !== group.permissions.length
                      )
                    }
                  >
                    {selectedInGroup === group.permissions.length
                      ? "Clear section"
                      : "Select all in section"}
                  </Button>
                </div>
                <div className="grid gap-x-8 px-3 pb-3 sm:grid-cols-2">
                  {group.permissions.map((permission) => (
                    <label
                      key={permission.code}
                      className="flex min-h-11 cursor-pointer items-center gap-3 border-b border-border/60 px-2 text-sm"
                    >
                      <Checkbox
                        checked={value.includes(permission.code)}
                        onCheckedChange={(checked) =>
                          setSelection([permission.code], Boolean(checked))
                        }
                      />
                      <span className="leading-snug">{permission.label}</span>
                    </label>
                  ))}
                </div>
              </AccordionContent>
            </AccordionItem>
          )
        })}
      </Accordion>
      {error ? (
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </fieldset>
  )
}
