"use client"

import { useId, useState } from "react"
import { Lock } from "lucide-react"
import { EmptyState } from "@/components/empty-state"
import { SearchField } from "@/components/search-field"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"
import type { PermissionGroup } from "../data/permission-groups"
import type { PermissionCode } from "../types/permission"

type Props = {
  groups: PermissionGroup[]
  value: PermissionCode[]
  onChange: (permissions: PermissionCode[]) => void
  error?: string
  /** Already granted, and cannot be taken away. */
  required?: PermissionCode[]
}

export function PermissionSelector({
  groups,
  value,
  onChange,
  error,
  required = [],
}: Props) {
  const id = useId()
  const [search, setSearch] = useState("")
  const [open, setOpen] = useState<string[]>(
    groups[0] ? [groups[0].module] : []
  )
  const query = search.trim().toLocaleLowerCase()
  const selected = new Set(value)
  const locked = new Set(required)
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
  const allVisibleSelected =
    visibleCodes.length > 0 && visibleCodes.every((code) => selected.has(code))
  const allOpen = groups.every((group) => open.includes(group.module))

  function setSelection(codes: PermissionCode[], checked: boolean) {
    const affected = new Set(codes)
    onChange(
      checked
        ? [...new Set([...value, ...codes])]
        : value.filter((code) => locked.has(code) || !affected.has(code))
    )
  }

  return (
    <fieldset
      className="min-w-0"
      aria-describedby={error ? `${id}-error` : undefined}
    >
      <legend className="text-base font-semibold">Permissions</legend>
      <p className="mt-1 text-sm text-muted-foreground">
        Choose what people with this role can see and do. Each permission works
        on its own.
      </p>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
        <li>
          <strong className="font-medium text-foreground">All</strong> means
          every area.
        </li>
        <li>
          <strong className="font-medium text-foreground">Assigned</strong>{" "}
          means only the Organizations / Institutions or Dzongkhags a
          coordinator is appointed to.
        </li>
        <li>
          <strong className="font-medium text-foreground">Sensitive</strong>{" "}
          marks access to private details or control over other people’s access.
          Give it only to people who need it.
        </li>
      </ul>
      {locked.size > 0 && (
        <Alert role="note" className="mt-4">
          <Lock />
          <AlertTitle>Some permissions are always on</AlertTitle>
          <AlertDescription>
            Permissions marked “Always on” cannot be removed from this role, so
            that administrators can always manage VMIS.
          </AlertDescription>
        </Alert>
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
      <div className="mt-5 mb-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <SearchField
          label="Search permissions"
          value={search}
          onChange={setSearch}
          onKeyDown={(event) => {
            // Searching must not submit the surrounding role form.
            if (event.key === "Enter") event.preventDefault()
          }}
        />
        <div className="flex flex-wrap items-center gap-2">
          {!query ? (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() =>
                setOpen(allOpen ? [] : groups.map((group) => group.module))
              }
            >
              {allOpen ? "Collapse all" : "Expand all"}
            </Button>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!visibleCodes.length}
              onClick={() => setSelection(visibleCodes, !allVisibleSelected)}
            >
              {allVisibleSelected ? "Clear results" : "Select results"}
            </Button>
          )}
        </div>
      </div>
      {visible.length ? (
        <Accordion
          multiple
          value={query ? visible.map((group) => group.module) : open}
          onValueChange={(next) => {
            // Search results always stay open; keep the previous layout for later.
            if (!query) setOpen(next)
          }}
          className={cn(
            "overflow-hidden rounded-lg border bg-card",
            error && "border-destructive"
          )}
        >
          {visible.map((group) => {
            const codes = group.permissions.map(({ code }) => code)
            const count = codes.filter((code) => selected.has(code)).length
            const allSelected = count === codes.length
            const allLocked = codes.every((code) => locked.has(code))
            return (
              <AccordionItem key={group.module} value={group.module}>
                <div className="flex items-center pl-4 hover:bg-muted/40 sm:pl-5">
                  <Checkbox
                    checked={allSelected}
                    indeterminate={count > 0 && !allSelected}
                    onCheckedChange={() => setSelection(codes, !allSelected)}
                    disabled={allLocked}
                    aria-label={`Select all ${group.title} permissions`}
                  />
                  <div className="min-w-0 flex-1">
                    <AccordionTrigger className="items-center gap-3 px-3 py-3.5 font-semibold sm:pr-5">
                      <span className="min-w-0 flex-1">{group.title}</span>
                      <span
                        className={cn(
                          "shrink-0 text-xs font-normal tabular-nums",
                          count ? "text-foreground" : "text-muted-foreground"
                        )}
                      >
                        {count} of {codes.length}
                      </span>
                    </AccordionTrigger>
                  </div>
                </div>
                <AccordionContent className="pb-0">
                  <div className="divide-y border-t">
                    {group.permissions.map((permission) => {
                      const key = `${id}-${permission.code}`
                      const alwaysOn = locked.has(permission.code)
                      return (
                        <Label
                          key={permission.code}
                          htmlFor={key}
                          className="min-w-0 cursor-pointer items-start gap-3 py-3 pr-4 pl-11 transition-colors hover:bg-muted/40 sm:pr-5 sm:pl-12"
                        >
                          <Checkbox
                            id={key}
                            checked={selected.has(permission.code)}
                            disabled={alwaysOn}
                            onCheckedChange={(checked) =>
                              setSelection([permission.code], checked)
                            }
                            aria-labelledby={`${key}-label`}
                            aria-describedby={
                              [
                                alwaysOn && `${key}-locked`,
                                permission.sensitive && `${key}-sensitive`,
                                permission.description && `${key}-description`,
                              ]
                                .filter(Boolean)
                                .join(" ") || undefined
                            }
                            className="mt-0.5"
                          />
                          <span className="min-w-0">
                            <span
                              id={`${key}-label`}
                              className="block leading-5 break-words"
                            >
                              {permission.label}
                            </span>
                            {(alwaysOn || permission.sensitive) && (
                              <span className="mt-1 flex flex-wrap gap-1">
                                {alwaysOn && (
                                  <Badge
                                    id={`${key}-locked`}
                                    variant="secondary"
                                  >
                                    <Lock /> Always on
                                  </Badge>
                                )}
                                {permission.sensitive && (
                                  <Badge
                                    id={`${key}-sensitive`}
                                    variant="outline"
                                  >
                                    Sensitive
                                  </Badge>
                                )}
                              </span>
                            )}
                            {permission.description && (
                              <span
                                id={`${key}-description`}
                                className="mt-0.5 block leading-5 font-normal text-muted-foreground"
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
    </fieldset>
  )
}
