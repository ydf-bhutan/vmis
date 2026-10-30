"use client"

import { useId, useState } from "react"
import { Search } from "lucide-react"
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { EmptyState } from "@/components/empty-state"
import type { PermissionGroup } from "../data/permission-groups"
import type { PermissionCapability, PermissionCode } from "../types/permission"

type Props = {
  groups: PermissionGroup[]
  value: PermissionCode[]
  onChange: (permissions: PermissionCode[]) => void
  error?: string
}

function choicesFor(
  group: PermissionGroup,
  individual: boolean
): PermissionCapability[] {
  if (!individual && group.capabilities?.length) return group.capabilities
  return group.permissions.map((permission) => ({
    id: permission.code,
    name: permission.label,
    description: permission.description ?? "Allow this action.",
    codes: [permission.code],
    risk: permission.risk ?? "standard",
  }))
}

export function PermissionSelector({ groups, value, onChange, error }: Props) {
  const id = useId()
  const [search, setSearch] = useState("")
  const [individual, setIndividual] = useState(false)
  const [open, setOpen] = useState<string[]>(
    groups[0] ? [groups[0].module] : []
  )
  const query = search.trim().toLocaleLowerCase()
  const visible = groups
    .map((group) => ({
      ...group,
      choices: choicesFor(group, individual).filter((choice) =>
        [
          group.title,
          group.category,
          choice.name,
          choice.description,
          ...choice.codes,
        ]
          .join(" ")
          .toLocaleLowerCase()
          .includes(query)
      ),
    }))
    .filter((group) => group.choices.length)
  const visibleCodes = [
    ...new Set(
      visible.flatMap((group) =>
        group.choices.flatMap((choice) => choice.codes)
      )
    ),
  ]
  const allSelected =
    visibleCodes.length > 0 &&
    visibleCodes.every((code) => value.includes(code))
  const allChoices = groups.flatMap((group) => choicesFor(group, individual))
  const selected = allChoices.filter((choice) =>
    choice.codes.every((code) => value.includes(code))
  ).length
  const custom = allChoices.filter(
    (choice) =>
      choice.codes.some((code) => value.includes(code)) &&
      !choice.codes.every((code) => value.includes(code))
  ).length

  function setSelection(codes: PermissionCode[], checked: boolean) {
    const affected = new Set(codes)
    onChange(
      checked
        ? [...new Set([...value, ...codes])]
        : value.filter((code) => !affected.has(code))
    )
  }

  return (
    <fieldset className="min-w-0" aria-describedby={`${id}-help`}>
      <legend className="text-sm font-semibold">
        Permissions <span aria-hidden="true">*</span>
      </legend>
      <p id={`${id}-help`} className="mt-1 text-sm text-muted-foreground">
        Choose what this role can do. Custom selections keep their existing
        access until you change them.
      </p>
      <div className="my-4 flex flex-wrap items-center gap-3">
        <div className="relative w-full sm:max-w-sm">
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            aria-label="Search permissions"
            placeholder="Search actions, features or descriptions"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            className="pl-9"
          />
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={() => setIndividual(!individual)}
          aria-pressed={individual}
        >
          {individual ? "Show simple choices" : "Customize individual actions"}
        </Button>
        <span className="text-xs text-muted-foreground">
          {selected} selected{custom ? `, ${custom} custom` : ""}
        </span>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="ml-auto"
          disabled={!visibleCodes.length}
          onClick={() => setSelection(visibleCodes, !allSelected)}
        >
          {allSelected
            ? "Clear displayed permissions"
            : "Select displayed permissions"}
        </Button>
      </div>
      {visible.length ? (
        <Accordion
          multiple
          value={query ? visible.map((group) => group.module) : open}
          onValueChange={setOpen}
          className={`overflow-hidden rounded-lg border bg-card ${error ? "border-destructive" : "border-border"}`}
        >
          {visible.map((group) => {
            const codes = [
              ...new Set(group.choices.flatMap((choice) => choice.codes)),
            ]
            const complete = codes.every((code) => value.includes(code))
            const count = group.choices.filter((choice) =>
              choice.codes.every((code) => value.includes(code))
            ).length
            return (
              <AccordionItem key={group.module} value={group.module}>
                <AccordionTrigger className="items-center gap-3 px-4 text-sm font-semibold">
                  <span className="min-w-0 text-left">
                    <span className="block">{group.title}</span>
                    {group.category && (
                      <span className="block text-xs font-normal text-muted-foreground">
                        {group.category}
                      </span>
                    )}
                  </span>
                  <span className="ml-auto shrink-0 text-xs font-normal text-muted-foreground">
                    {count} / {group.choices.length}
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  <div className="flex justify-end px-4 pb-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setSelection(codes, !complete)}
                    >
                      {complete ? "Clear section" : "Select displayed actions"}
                    </Button>
                  </div>
                  <div className="grid gap-3 px-4 pb-3 lg:grid-cols-2">
                    {group.choices.map((choice) => {
                      const key = `${id}-${choice.id}`
                      const matches = choice.codes.filter((code) =>
                        value.includes(code)
                      ).length
                      const mixed = matches > 0 && matches < choice.codes.length
                      return (
                        <label
                          key={choice.id}
                          htmlFor={key}
                          className="flex cursor-pointer items-start gap-3 rounded-lg border border-border p-3"
                        >
                          <Checkbox
                            id={key}
                            checked={matches === choice.codes.length}
                            indeterminate={mixed}
                            onCheckedChange={(checked) =>
                              setSelection(choice.codes, checked)
                            }
                            aria-labelledby={`${key}-title`}
                            aria-describedby={`${key}-description`}
                            className="mt-0.5"
                          />
                          <span className="min-w-0">
                            <span
                              id={`${key}-title`}
                              className="block text-sm font-medium"
                            >
                              {choice.name}
                            </span>
                            <span
                              id={`${key}-description`}
                              className="mt-1 block text-xs leading-relaxed text-muted-foreground"
                            >
                              {choice.description}
                            </span>
                            {mixed && (
                              <Badge variant="outline" className="mt-2">
                                Custom access
                              </Badge>
                            )}
                            {choice.risk !== "standard" && (
                              <Badge variant="secondary" className="mt-2">
                                {choice.risk === "access"
                                  ? "Access administration"
                                  : choice.risk === "destructive"
                                    ? "Deletion"
                                    : "Sensitive action"}
                              </Badge>
                            )}
                          </span>
                        </label>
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
          description="Try another action, feature or keyword."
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
        <p role="alert" className="mt-2 text-xs text-destructive">
          {error}
        </p>
      )}
    </fieldset>
  )
}
