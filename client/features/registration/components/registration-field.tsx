"use client"

import { useState } from "react"
import { useFieldValidation } from "@/hooks/use-field-validation"
import type { CountryCode } from "libphonenumber-js/max"
import { registrationPhoneError } from "@/features/registration/lib/phone"
import { Eye, EyeOff } from "lucide-react"
import { Input } from "@/components/ui/input"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group"
import {
  Field,
  FieldDescription,
  FieldError,
  FieldLabel,
} from "@/components/ui/field"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { PhoneInput } from "@/features/registration/components/phone-input"

export type RegistrationFieldProps<Name extends string = string> = {
  name: Name
  label: string
  value: string
  onChange: (name: Name, value: string) => void
  error?: string
  required?: boolean
  optional?: boolean
  validate?: (value: string) => string | undefined
  options?: readonly (string | { label: string; value: string })[]
  disabled?: boolean
  searchable?: boolean
  placeholder?: string
  type?: "text" | "email" | "tel" | "date" | "password" | "textarea" | "url"
  autoComplete?: string
  inputMode?: React.ComponentProps<"input">["inputMode"]
  description?: string
  maxLength?: number
  max?: string
  phoneCountry?: CountryCode
  onPhoneCountryChange?: (country: CountryCode) => void
  validatePhoneOnBlur?: boolean
}

export function RegistrationField<Name extends string>({
  name,
  label,
  value,
  onChange,
  error,
  required,
  optional,
  validate,
  options,
  placeholder,
  type = "text",
  autoComplete,
  inputMode,
  description,
  maxLength,
  max,
  disabled,
  searchable,
  phoneCountry,
  onPhoneCountryChange,
  validatePhoneOnBlur = true,
}: RegistrationFieldProps<Name>) {
  const [showPassword, setShowPassword] = useState(false)
  const [phoneTouched, setPhoneTouched] = useState(false)
  const validation = useFieldValidation(value, error, validate)
  const [selectOpen, setSelectOpen] = useState(false)
  const fieldError =
    (type === "tel" && value && phoneTouched && validatePhoneOnBlur
      ? registrationPhoneError(value, phoneCountry)
      : undefined) || validation.error
  const describedBy =
    [description && `${name}-help`, fieldError && `${name}-error`]
      .filter(Boolean)
      .join(" ") || undefined
  const props = {
    id: name,
    name,
    value,
    "aria-invalid": Boolean(fieldError),
    "aria-describedby": describedBy,
    "aria-required": required,
  }
  const inputProps = {
    ...props,
    required,
    placeholder,
    max,
    maxLength:
      maxLength ?? (type === "password" ? 128 : type === "tel" ? 30 : 255),
    autoComplete,
    inputMode,
    disabled,
    onBlur: validation.onBlur,
    onChange: (event: React.ChangeEvent<HTMLInputElement>) =>
      onChange(name, event.target.value),
  }
  return (
    <Field data-field-name={name} data-invalid={Boolean(fieldError)}>
      <FieldLabel htmlFor={name}>
        {label}
        {required && <span aria-hidden="true">*</span>}
        {!required && optional && (
          <span className="font-normal text-muted-foreground">(optional)</span>
        )}
      </FieldLabel>
      {options ? (
        <Select
          disabled={disabled}
          value={value || null}
          onOpenChange={(open) => {
            setSelectOpen(open)
            if (!open) validation.onBlur()
          }}
          onValueChange={(selected) => onChange(name, selected ?? "")}
          items={options.map((option) =>
            typeof option === "string"
              ? { label: option, value: option }
              : option
          )}
        >
          <SelectTrigger
            id={name}
            className="w-full"
            aria-required={required}
            aria-invalid={Boolean(fieldError)}
            onBlur={() => {
              if (!selectOpen) validation.onBlur()
            }}
            aria-describedby={describedBy}
          >
            <SelectValue
              placeholder={placeholder ?? `Select ${label.toLowerCase()}`}
            />
          </SelectTrigger>
          <SelectContent alignItemWithTrigger={false} searchable={searchable}>
            {options.map((option) => (
              <SelectItem
                key={typeof option === "string" ? option : option.value}
                value={typeof option === "string" ? option : option.value}
              >
                {typeof option === "string" ? option : option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      ) : type === "textarea" ? (
        <Textarea
          disabled={disabled}
          {...props}
          required={required}
          onBlur={validation.onBlur}
          maxLength={maxLength ?? 2000}
          placeholder={placeholder}
          onChange={(event) => onChange(name, event.target.value)}
        />
      ) : type === "tel" ? (
        <PhoneInput
          {...inputProps}
          value={value}
          label={label}
          country={phoneCountry}
          onCountryChange={onPhoneCountryChange}
          onBlur={() => {
            setPhoneTouched(true)
            validation.onBlur()
          }}
          onChange={(phone) => onChange(name, phone)}
        />
      ) : type === "password" ? (
        <InputGroup>
          <InputGroupInput
            {...inputProps}
            type={showPassword ? "text" : "password"}
          />
          <InputGroupAddon align="inline-end">
            <InputGroupButton
              type="button"
              size="icon-xs"
              aria-label={
                showPassword
                  ? `Hide ${label.toLowerCase()}`
                  : `Show ${label.toLowerCase()}`
              }
              aria-pressed={showPassword}
              aria-controls={name}
              onClick={() => setShowPassword((visible) => !visible)}
            >
              {showPassword ? (
                <EyeOff aria-hidden="true" />
              ) : (
                <Eye aria-hidden="true" />
              )}
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      ) : (
        <Input {...inputProps} type={type} />
      )}
      {description && (
        <FieldDescription id={`${name}-help`}>{description}</FieldDescription>
      )}
      {fieldError && <FieldError id={`${name}-error`}>{fieldError}</FieldError>}
    </Field>
  )
}
