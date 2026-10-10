"use client"

import { useRef, useState } from "react"
import type { CountryCode } from "libphonenumber-js/min"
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
> & { value: string; onChange: (value: string) => void; label: string }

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
  ...props
}: PhoneInputProps) {
  const [country, setCountry] = useState<CountryCode>(defaultPhoneCountry)
  const inputRef = useRef<HTMLInputElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)
  const selectedCountry = countryForPhone(value, country)
  const selected = phoneCountries.find(
    (item) => item.country === selectedCountry
  )!
  const national = nationalPhone(value, selectedCountry)

  return (
    <Combobox
      items={phoneCountries}
      value={selected}
      disabled={disabled}
      autoHighlight
      itemToStringLabel={(item) => item.name}
      itemToStringValue={(item) => item.country}
      filter={(item, query) =>
        searchable(
          item.name + " " + item.country + " +" + item.callingCode
        ).includes(searchable(query.trim()))
      }
      onValueChange={(item) => {
        if (!item) return
        setCountry(item.country)
        onChange(composePhone(national, item.country))
      }}
    >
      <InputGroup
        className="h-10 sm:h-8"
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
              const detected = countryForPhone(next, selectedCountry)
              setCountry(detected)
              onChange(next.replace(/[^+\d]/g, ""))
            } else onChange(composePhone(next, selectedCountry))
          }}
        />
      </InputGroup>
      <ComboboxContent
        className="w-80 max-w-[calc(100vw-2rem)]"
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
        <ComboboxList>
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
      </ComboboxContent>
    </Combobox>
  )
}
