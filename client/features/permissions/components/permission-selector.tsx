"use client"

import { useId, useState } from "react"
import { Search } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"
import type { PermissionGroup } from "../data/permission-groups"
import type { PermissionCode } from "../types/permission"

type Props = {
  groups: PermissionGroup[]
  value: PermissionCode[]
  onChange: (permissions: PermissionCode[]) => void
  error?: string
}

export function PermissionSelector({ groups, value, onChange, error }: Props) {
  const id = useId()
  const [search, setSearch] = useState("")
  const [open, setOpen] = useState<string[]>(
    groups[0] ? [groups[0].module] : []
  )
  const query = search.trim().toLocaleLowerCase()
  const selected = new Set(value)
  const visible = groups
    .map((group) => ({
      ...group,
      permissions: group.permissions.filter((permission) =>
        [group.title, permission.label, permission.description, permission.code]
          .join(" ")
          .toLocaleLowerCase()
          .includes(query)
      ),
    }))
    .filter((group) => group.permissions.length)
  const visibleCodes = visible.flatMap((group) =>
    group.permissions.map((permission) => permission.code)
  )
  const allDisplayedSelected =
    visibleCodes.length > 0 && visibleCodes.every((code) => selected.has(code))

  function setSelection(codes: PermissionCode[], checked: boolean) {
    const affected = new Set(codes)
    onChange(
      checked
        ? [...new Set([...value, ...codes])]
        : value.filter((code) => !affected.has(code))
    )
  }

  return (
    <fieldset
      className="min-w-0"
      aria-describedby={error ? `${id}-error` : undefined}
    >
      <legend className="text-base font-semibold">Permissions</legend>
      <p className="mt-1 text-sm text-muted-foreground">
        Choose what this role can access.
      </p>
      <div className="mt-5 mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-sm">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label="Search permissions"
            placeholder="Search permissions"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="bg-card pl-9"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
          <span
            className="text-sm text-muted-foreground tabular-nums"
            aria-live="polite"
          >
            {selected.size} selected
          </span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!visibleCodes.length}
            onClick={() => setSelection(visibleCodes, !allDisplayedSelected)}
          >
            {allDisplayedSelected
              ? "Clear displayed permissions"
              : "Select displayed permissions"}
          </Button>
        </div>
      </div>
      {visible.length ? (
        <Accordion
          multiple
          value={query ? visible.map((group) => group.module) : open}
          onValueChange={setOpen}
          className={cn(
            "overflow-hidden rounded-lg border bg-card",
            error && "border-destructive"
          )}
        >
          {visible.map((group) => {
            const count = group.permissions.filter(({ code }) =>
              selected.has(code)
            ).length
            return (
              <AccordionItem key={group.module} value={group.module}>
                <AccordionTrigger className="items-center gap-3 px-4 py-3.5 text-sm font-semibold hover:bg-muted/40 sm:px-5">
                  <span className="flex min-w-0 flex-1 items-center justify-between gap-3">
                    <span className="text-left">{group.title}</span>
                    <span className="shrink-0 text-xs font-normal text-muted-foreground tabular-nums">
                      {count} / {group.permissions.length} selected
                    </span>
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  <div className="grid gap-1 px-3 pb-3 sm:grid-cols-2 sm:px-4">
                    {group.permissions.map((permission) => {
                      const key = `${id}-${permission.code}`
                      return (
                        <Label
                          key={permission.code}
                          htmlFor={key}
                          className={cn(
                            "flex min-h-11 min-w-0 cursor-pointer items-start gap-3 rounded-md px-3 py-3 transition-colors hover:bg-muted",
                            selected.has(permission.code) && "bg-muted/50"
                          )}
                        >
                          <Checkbox
                            id={key}
                            checked={selected.has(permission.code)}
                            onCheckedChange={(checked) =>
                              setSelection([permission.code], checked)
                            }
                            aria-describedby={
                              permission.description
                                ? `${key}-description`
                                : undefined
                            }
                            className="mt-0.5"
                          />
                          <span className="min-w-0">
                            <span className="block leading-5 break-words">
                              {permission.label}
                            </span>
                            {permission.description && (
                              <span
                                id={`${key}-description`}
                                className="mt-1 block text-xs leading-relaxed font-normal text-muted-foreground"
                              >
                                {permission.description}
                              </span>
                            )}
                          </span>
                        </Label>
                      )
                    })}
                  </div>
                </AccordionContent>
              </AccordionItem>
            )
          })}
        </Accordion>
      ) : (
        <EmptyState
          title="No matching permissions"
          action={
            <Button
              type="button"
              variant="outline"
              onClick={() => setSearch("")}
            >
              Clear search
            </Button>
          }
        />
      )}
      {error && (
        <p
          id={`${id}-error`}
          role="alert"
          className="mt-2 text-sm text-destructive"
        >
          {error}
        </p>
      )}
    </fieldset>
  )
}
