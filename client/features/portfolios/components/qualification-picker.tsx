"use client"

import { useEffect, useId, useRef, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Check, ChevronLeft, ChevronRight, GraduationCap } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Combobox,
  ComboboxContent,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import { Field, FieldDescription, FieldLabel } from "@/components/ui/field"
import { Skeleton } from "@/components/ui/skeleton"
import { searchPublicQualifications } from "@/features/qualifications/api/qualifications-api"

const noneValue = "not-specified"

export function QualificationPicker({
  value,
  valueName,
  onChange,
  disabled = false,
  filter = false,
}: {
  value: string
  valueName: string
  onChange: (id: string, name: string) => void
  disabled?: boolean
  filter?: boolean
}) {
  const id = useId()
  const searchRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState("")
  const [debounced, setDebounced] = useState("")
  const [page, setPage] = useState(1)

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(search.trim()), 250)
    return () => clearTimeout(timer)
  }, [search])

  const searchPending = search.trim() !== debounced
  const results = useQuery({
    queryKey: ["public", "qualifications", debounced, page],
    queryFn: ({ signal }) =>
      searchPublicQualifications(debounced, page, signal),
    enabled: open && !searchPending,
    staleTime: 60_000,
  })
  const loading = searchPending || results.isPending || results.isFetching
  const ready = !loading && results.isSuccess
  const rows = ready ? results.data.data : []
  const meta = ready ? results.data.meta : null
  const options = [
    { id: noneValue, name: filter ? "Any qualification" : "Not specified" },
    ...rows,
  ]
  const lastPage = Math.max(1, meta?.total_pages ?? 1)
  if (ready && page > lastPage) setPage(lastPage)

  function changeSearch(next: string) {
    setSearch(next)
    if (next.trim() !== search.trim()) setPage(1)
    if (listRef.current) listRef.current.scrollTop = 0
  }

  function changePage(next: number) {
    setPage(next)
    if (listRef.current) listRef.current.scrollTop = 0
    searchRef.current?.focus()
  }

  return (
    <Field className={filter ? "min-w-0 gap-2" : "min-w-0"}>
      <FieldLabel htmlFor={id} className={filter ? "leading-none" : undefined}>
        Highest qualification
      </FieldLabel>
      <Combobox<string>
        items={options.map((row) => row.id)}
        filter={null}
        value={value || null}
        open={open}
        disabled={disabled}
        inputValue={search}
        autoHighlight
        itemToStringLabel={(selected) =>
          options.find((row) => row.id === selected)?.name ??
          (selected === value ? valueName : "")
        }
        onInputValueChange={(next, details) => {
          if (
            details.reason === "input-change" ||
            details.reason === "input-clear"
          )
            changeSearch(next)
        }}
        onOpenChange={(next) => {
          setOpen(next)
          if (next) {
            changeSearch("")
            setPage(1)
          }
        }}
        onValueChange={(selected) => {
          if (selected === noneValue) {
            onChange("", "")
            return
          }
          const row = rows.find((item) => item.id === selected)
          if (row) onChange(row.id, row.name)
        }}
      >
        <ComboboxTrigger
          id={id}
          aria-label="Highest qualification"
          render={
            <Button
              type="button"
              variant="outline"
              className="w-full min-w-0 justify-between bg-card font-normal"
            />
          }
        >
          {value ? (
            <Check aria-hidden="true" className="shrink-0 text-primary" />
          ) : (
            !filter && (
              <GraduationCap
                aria-hidden="true"
                className="shrink-0 text-muted-foreground"
              />
            )
          )}
          <span
            className={`min-w-0 flex-1 truncate text-left ${value || filter ? "" : "text-muted-foreground"}`}
            title={value ? valueName : undefined}
          >
            {value
              ? valueName || "Selected qualification"
              : filter
                ? "Any qualification"
                : "Not specified"}
          </span>
        </ComboboxTrigger>
        <ComboboxContent
          initialFocus={searchRef}
          className="flex max-h-[min(26rem,var(--available-height))] max-w-[calc(100vw-2rem)] min-w-0 flex-col"
        >
          <ComboboxInput
            ref={searchRef}
            showTrigger={false}
            aria-label="Search qualifications"
            placeholder="Search qualifications…"
            maxLength={150}
            autoComplete="off"
          />
          {loading && (
            <div
              className="space-y-2 p-3"
              role="status"
              aria-label="Loading qualifications"
            >
              <Skeleton className="h-9 w-full" />
              <Skeleton className="h-9 w-full" />
              <span className="sr-only">Loading qualifications…</span>
            </div>
          )}
          {!loading && results.isError && (
            <div role="alert" className="space-y-2 p-3 text-sm">
              <p>Qualifications could not be loaded.</p>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => void results.refetch()}
              >
                Try again
              </Button>
            </div>
          )}
          {ready && !rows.length && (
            <p role="status" className="p-3 text-sm text-muted-foreground">
              {debounced
                ? "No matching qualifications."
                : "No active qualifications are available."}
            </p>
          )}
          <ComboboxList
            ref={listRef}
            aria-label="Qualification search results"
            aria-busy={loading}
            className="max-h-none min-h-0 flex-1"
            data-lenis-prevent
          >
            {(selected: string) => {
              const option = options.find((row) => row.id === selected)
              if (!option) return null
              return (
                <ComboboxItem
                  key={option.id}
                  value={option.id}
                  aria-label={option.name}
                >
                  {option.name}
                </ComboboxItem>
              )
            }}
          </ComboboxList>
          {meta && (
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t p-2">
              <p
                role="status"
                aria-live="polite"
                className="text-xs text-muted-foreground"
              >
                {meta.total_items
                  ? `${(page - 1) * meta.page_size + 1}–${Math.min(page * meta.page_size, meta.total_items)} of ${meta.total_items}`
                  : "0 qualifications"}
                {meta.total_pages > 1 && (
                  <span className="block">
                    Page {page} of {meta.total_pages}
                  </span>
                )}
              </p>
              {meta.total_pages > 1 && (
                <div className="flex gap-1">
                  <Button
                    type="button"
                    variant="outline"
                    size="icon-sm"
                    aria-label="Previous qualification page"
                    disabled={!meta.has_previous}
                    onClick={() => changePage(page - 1)}
                  >
                    <ChevronLeft />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon-sm"
                    aria-label="Next qualification page"
                    disabled={!meta.has_next}
                    onClick={() => changePage(page + 1)}
                  >
                    <ChevronRight />
                  </Button>
                </div>
              )}
            </div>
          )}
        </ComboboxContent>
      </Combobox>
      {!filter && (
        <FieldDescription>
          Search and select an active qualification. This field is optional.
        </FieldDescription>
      )}
    </Field>
  )
}
