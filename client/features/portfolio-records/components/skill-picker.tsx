"use client"
import { useRef, useState } from "react"
import { ChevronLeft, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Combobox,
  ComboboxContent,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import { Field, FieldError, FieldLabel } from "@/components/ui/field"
import { useManagementQuery } from "@/features/management/hooks/use-management-mutation"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import { searchSkills } from "../api"
import { listCatalog } from "@/features/catalog-management/api/catalog-api"

export function SkillPicker({
  value,
  name,
  onChange,
  error,
  disabled,
  catalog = false,
  optional = false,
}: {
  value: string
  name: string
  onChange: (id: string, name: string) => void
  error?: string
  disabled?: boolean
  catalog?: boolean
  optional?: boolean
}) {
  const [open, setOpen] = useState(false),
    [search, setSearch] = useState(""),
    [page, setPage] = useState(1)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const term = useDebouncedValue(search.trim())
  const query = useManagementQuery({
    queryKey: ["portfolio-records", "skills", catalog, term, page],
    queryFn: ({ signal }) =>
      catalog
        ? listCatalog(
            "skills",
            { page, search: term, status: "active" },
            signal
          )
        : searchSkills(term, page, signal),
    enabled: open && term === search.trim(),
  })
  const waiting = term !== search.trim() || query.isFetching || query.isPending
  const rows = waiting ? [] : (query.data?.data ?? [])
  return (
    <Field data-field-name="skill_id" data-invalid={Boolean(error)}>
      <FieldLabel htmlFor="skill_id">
        {optional ? (
          "Verified skill"
        ) : (
          <>
            Skill <span aria-hidden="true">*</span>
          </>
        )}
      </FieldLabel>
      <Combobox<string>
        items={rows.map((r) => r.id)}
        filter={null}
        value={value || null}
        open={open}
        disabled={disabled}
        inputValue={search}
        autoHighlight
        itemToStringLabel={(id) =>
          rows.find((r) => r.id === id)?.name ?? (id === value ? name : "")
        }
        onOpenChange={(next) => {
          setOpen(next)
          if (next) {
            setSearch("")
            setPage(1)
          }
        }}
        onInputValueChange={(next, details) => {
          if (["input-change", "input-clear"].includes(details.reason)) {
            setSearch(next)
            setPage(1)
          }
        }}
        onValueChange={(id) => {
          const selected = rows.find((r) => r.id === id)
          if (selected) onChange(selected.id, selected.name)
        }}
      >
        <ComboboxTrigger
          ref={triggerRef}
          id="skill_id"
          aria-required={!optional}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? "skill-error" : undefined}
          render={
            <Button
              variant="outline"
              className="w-full min-w-0 justify-between font-normal"
            />
          }
        >
          <span
            className={`min-w-0 flex-1 truncate text-left ${name ? "" : "text-muted-foreground"}`}
          >
            {name || (optional ? "Any verified skill" : "Choose a skill")}
          </span>
        </ComboboxTrigger>
        <ComboboxContent
          anchor={triggerRef}
          initialFocus={searchRef}
          className="flex max-h-[min(26rem,var(--available-height))] max-w-[calc(100vw-2rem)] min-w-0 flex-col"
        >
          {optional && value && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                onChange("", "")
                setOpen(false)
              }}
            >
              Clear skill
            </Button>
          )}
          <ComboboxInput
            ref={searchRef}
            showTrigger={false}
            aria-label="Search skills"
            placeholder="Search skills"
            maxLength={100}
          />
          {waiting ? (
            <p role="status" className="p-3 text-sm text-muted-foreground">
              Loading skills...
            </p>
          ) : query.isError ? (
            <div role="alert" className="p-3 text-sm">
              Unable to load skills.{" "}
              <Button variant="ghost" onClick={() => void query.refetch()}>
                Try again
              </Button>
            </div>
          ) : (
            <>
              {!rows.length && (
                <p className="p-3 text-sm text-muted-foreground">
                  No available skills match your search.
                </p>
              )}
              <ComboboxList
                className="max-h-none min-h-0 flex-1"
                data-lenis-prevent
              >
                {rows.map((row) => (
                  <ComboboxItem
                    key={row.id}
                    value={row.id}
                    className="min-w-0 [overflow-wrap:anywhere] whitespace-normal"
                  >
                    {row.name}
                  </ComboboxItem>
                ))}
              </ComboboxList>
              {query.data && query.data.meta.total_pages > 1 && (
                <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t p-2 text-xs text-muted-foreground">
                  <span>
                    Page {page} of {query.data.meta.total_pages}
                  </span>
                  <div className="flex gap-1">
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="outline"
                      aria-label="Previous skill page"
                      disabled={page === 1}
                      onClick={() => setPage((p) => p - 1)}
                    >
                      <ChevronLeft />
                    </Button>
                    <Button
                      type="button"
                      size="icon-sm"
                      variant="outline"
                      aria-label="Next skill page"
                      disabled={!query.data?.meta.has_next}
                      onClick={() => setPage((p) => p + 1)}
                    >
                      <ChevronRight />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </ComboboxContent>
      </Combobox>
      {error && <FieldError id="skill-error">{error}</FieldError>}
    </Field>
  )
}
