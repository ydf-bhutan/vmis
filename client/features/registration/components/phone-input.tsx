"use client"

import { useMemo, useRef, useState } from "react"
import type { CountryCode } from "libphonenumber-js/max"
import { Button } from "@/components/ui/button"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
  ComboboxTrigger,
} from "@/components/ui/combobox"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group"
import {
  composePhone,
  countryForPhone,
  defaultPhoneCountry,
  nationalPhone,
  phoneCountries,
} from "@/features/registration/lib/phone"

type PhoneInputProps = Omit<
  React.ComponentProps<"input">,
  "value" | "onChange" | "type"
> & {
  value: string
  onChange: (value: string) => void
  label: string
  country?: CountryCode
  onCountryChange?: (country: CountryCode) => void
}

const countryPageSize = 20

function matchesCountry(item: (typeof phoneCountries)[number], query: string) {
  return searchable(
    item.name + " " + item.country + " +" + item.callingCode
  ).includes(searchable(query.trim()))
}

function searchable(value: string): string {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
}

export function PhoneInput({
  value,
  onChange,
  label,
  disabled,
  placeholder,
  country: selectedCountryCode,
  onCountryChange,
  ...props
}: PhoneInputProps) {
  const [country, setCountry] = useState<CountryCode>(defaultPhoneCountry)
  const [search, setSearch] = useState("")
  const [visibleCount, setVisibleCount] = useState(countryPageSize)
  const inputRef = useRef<HTMLInputElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLDivElement>(null)
  const selectedCountry = countryForPhone(value, selectedCountryCode ?? country)
  const selected = phoneCountries.find(
    (item) => item.country === selectedCountry
  )!
  const national = nationalPhone(value, selectedCountry)
  // Keep the current choice reachable on the first page when reopening.
  const countries = useMemo(
    () => [selected, ...phoneCountries.filter((item) => item !== selected)],
    [selected]
  )
  const matchCount = countries.filter((item) =>
    matchesCountry(item, search)
  ).length
  const shownCount = Math.min(visibleCount, matchCount)
  const hasMore = shownCount < matchCount

  function loadMore() {
    setVisibleCount((count) => Math.min(count + countryPageSize, matchCount))
  }

  function resetResults(query: string) {
    setSearch(query)
    setVisibleCount(countryPageSize)
    if (listRef.current) listRef.current.scrollTop = 0
  }

  return (
    <Combobox
      items={countries}
      limit={visibleCount}
      value={selected}
      disabled={disabled}
      autoHighlight
      itemToStringLabel={(item) => item.name}
      itemToStringValue={(item) => item.country}
      filter={matchesCountry}
      onInputValueChange={resetResults}
      onOpenChange={(open) => {
        if (open) resetResults("")
      }}
      onItemHighlighted={(_, details) => {
        if (
          details.reason === "keyboard" &&
          details.index >= shownCount - 1 &&
          hasMore
        )
          loadMore()
      }}
      onValueChange={(item) => {
        if (!item) return
        setCountry(item.country)
        onCountryChange?.(item.country)
        onChange(composePhone(national, item.country))
      }}
    >
      <InputGroup
        className="h-10 overflow-hidden sm:h-8"
        data-disabled={disabled || undefined}
        aria-label={label}
      >
        <InputGroupAddon className="pr-2">
          <ComboboxTrigger
            id={props.id + "-country"}
            aria-label={
              label +
              " country code, " +
              selected.name +
              " +" +
              selected.callingCode
            }
            render={
              <InputGroupButton
                type="button"
                disabled={disabled}
                className="h-8 gap-1.5 px-1.5 sm:h-6"
              />
            }
          >
            <span
              aria-hidden="true"
              className="rounded border border-border bg-muted/50 px-1 py-0.5 text-[10px] font-semibold tracking-wide text-muted-foreground"
            >
              {selected.country}
            </span>
            <span className="text-sm tabular-nums">
              +{selected.callingCode}
            </span>
          </ComboboxTrigger>
          <span aria-hidden="true" className="h-5 w-px bg-border" />
        </InputGroupAddon>
        <InputGroupInput
          {...props}
          ref={inputRef}
          className="h-full"
          type="tel"
          inputMode="tel"
          autoComplete="tel-national"
          disabled={disabled}
          value={national}
          placeholder={
            placeholder && !placeholder.startsWith("+")
              ? placeholder
              : "Phone number"
          }
          onChange={(event) => {
            const next = event.target.value.replace(/[^+\d\s().-]/g, "")
            if (next.trim().startsWith("+")) {
              const detected = countryForPhone(next)
              setCountry(detected)
              onCountryChange?.(detected)
              onChange(next.replace(/[^+\d]/g, ""))
            } else onChange(composePhone(next, selectedCountry))
          }}
        />
      </InputGroup>
      <ComboboxContent
        className="flex max-h-[min(24rem,var(--available-height))] w-80 max-w-[calc(100vw-2rem)] flex-col"
        initialFocus={searchRef}
        finalFocus={inputRef}
      >
        <ComboboxInput
          ref={searchRef}
          showTrigger={false}
          placeholder="Search country or code…"
          aria-label={label + " country search"}
          autoComplete="off"
        />
        <ComboboxEmpty>No country matches your search.</ComboboxEmpty>
        <ComboboxList
          ref={listRef}
          className="max-h-none min-h-0 flex-1"
          data-lenis-prevent
          onScroll={(event) => {
            const list = event.currentTarget
            if (
              hasMore &&
              list.scrollHeight - list.scrollTop - list.clientHeight < 48
            )
              loadMore()
          }}
        >
          {(item) => (
            <ComboboxItem
              key={item.country}
              value={item}
              className="gap-2 py-2"
            >
              <span
                aria-hidden="true"
                className="w-7 shrink-0 rounded border border-border bg-muted/50 py-0.5 text-center text-[10px] font-semibold text-muted-foreground"
              >
                {item.country}
              </span>
              <span className="min-w-0 flex-1 truncate">{item.name}</span>
              <span className="ml-2 shrink-0 text-xs text-muted-foreground tabular-nums">
                +{item.callingCode}
              </span>
            </ComboboxItem>
          )}
        </ComboboxList>
        {matchCount > 0 && (
          <div className="flex shrink-0 items-center justify-between gap-2 border-t border-border px-3 py-2">
            <p
              role="status"
              aria-live="polite"
              className="text-xs text-muted-foreground"
            >
              {shownCount} of {matchCount} countries
            </p>
            {hasMore && (
              <Button
                type="button"
                size="sm"
                variant="ghost"
                onClick={() => {
                  loadMore()
                  searchRef.current?.focus()
                }}
              >
                Load more
              </Button>
            )}
          </div>
        )}
      </ComboboxContent>
    </Combobox>
  )
}
