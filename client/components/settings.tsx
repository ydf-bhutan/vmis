"use client"

import {
  useId,
  useState,
  type ComponentProps,
  type FormEvent,
  type ReactNode,
} from "react"
import { flushSync } from "react-dom"
import { useSearchParams } from "next/navigation"
import { AlertCircle, Info, Lock, type LucideIcon } from "lucide-react"
import { cn } from "cn"

import { PageTitle } from "@/components/page-title"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  InputGroup,
  InputGroupAddon,
  InputGroupInput,
  InputGroupText,
} from "@/components/ui/input-group"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"

/** The id of a setting's description, for a control's `aria-describedby`. */
export function settingHelpId(id: string) {
  return `${id}-help`
}

export function SettingsPage({
  title,
  description,
  icon,
  viewOnly = false,
  children,
}: {
  title: string
  description: ReactNode
  icon: LucideIcon
  viewOnly?: boolean
  children: ReactNode
}) {
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 space-y-6 p-5 pb-24 sm:p-7 sm:pb-24 lg:p-8 lg:pb-24">
      <header className="space-y-1">
        <PageTitle icon={icon}>{title}</PageTitle>
        <p className="max-w-[70ch] text-sm text-muted-foreground">
          {description}
        </p>
      </header>
      {viewOnly && (
        <SettingsNotice icon={Lock}>
          You have view-only access to these settings.
        </SettingsNotice>
      )}
      {children}
    </main>
  )
}

/**
 * Splits a long settings page into tabs. Wrap the whole form, not one tab, so
 * that a single save covers them all. The open tab is kept in the address.
 */
export function SettingsTabs({
  label,
  tabs,
  children,
}: {
  label: string
  tabs: readonly { value: string; label: string }[]
  children: ReactNode
}) {
  const requested = useSearchParams().get("tab")
  const [tab, setTab] = useState(
    () => tabs.find(({ value }) => value === requested)?.value ?? tabs[0].value
  )

  function open(next: string) {
    setTab(next)
    const url = new URL(window.location.href)
    url.searchParams.set("tab", next)
    window.history.replaceState(null, "", url)
  }

  /** The browser cannot point at a field in a closed tab, so open that tab. */
  function revealInvalid(event: FormEvent<HTMLDivElement>) {
    const field: EventTarget = event.target
    if (!(field instanceof Element)) return
    const panel = field.closest<HTMLElement>("[data-settings-tab]")
    const next = panel?.dataset.settingsTab
    if (!next || next === tab) return
    const openPanel = event.currentTarget.querySelector(
      "[data-settings-tab]:not([hidden])"
    )
    if (openPanel?.querySelector(":is(input, select, textarea):invalid")) return
    // The browser focuses the field as soon as this handler returns.
    flushSync(() => open(next))
  }

  return (
    <Tabs
      value={tab}
      onValueChange={(next) => open(String(next))}
      onInvalidCapture={revealInvalid}
      className="gap-5"
    >
      <TabsList aria-label={label}>
        {tabs.map(({ value, label: name }) => (
          <TabsTrigger key={value} value={value} className="px-3">
            {name}
          </TabsTrigger>
        ))}
      </TabsList>
      {children}
    </Tabs>
  )
}

/** One tab's sections. It stays mounted, so edits survive switching tabs. */
export function SettingsTab({
  value,
  children,
}: {
  value: string
  children: ReactNode
}) {
  return (
    <TabsContent
      value={value}
      keepMounted
      data-settings-tab={value}
      className="space-y-6"
    >
      {children}
    </TabsContent>
  )
}

/**
 * One card for a group of related settings. Its rows are divided by lines and
 * adapt to the card's own width, since the sidebar narrows it on tablets.
 */
export function SettingsSection({
  title,
  description,
  icon: Icon,
  action,
  children,
}: {
  title: string
  description?: ReactNode
  icon?: LucideIcon
  action?: ReactNode
  children: ReactNode
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className="min-w-0">
      <Card className="@container gap-0 py-0">
        <CardHeader className="flex flex-col gap-3 border-b px-4 py-4 @lg:flex-row @lg:justify-between @lg:gap-6 @lg:px-5">
          <div className="flex min-w-0 items-start gap-3">
            {Icon && (
              <span
                aria-hidden="true"
                className="flex size-9 shrink-0 items-center justify-center rounded-lg border bg-muted/50 text-muted-foreground"
              >
                <Icon className="size-4" />
              </span>
            )}
            <div className="min-w-0 space-y-0.5">
              <CardTitle>
                <h2 id={id} className="font-semibold">
                  {title}
                </h2>
              </CardTitle>
              {description && (
                <CardDescription className="max-w-[70ch]">
                  {description}
                </CardDescription>
              )}
            </div>
          </div>
          {action && (
            <CardAction className="ml-12 shrink-0 @lg/card-header:ml-0">
              {action}
            </CardAction>
          )}
        </CardHeader>
        <div className="divide-y">{children}</div>
      </Card>
    </section>
  )
}

/**
 * A setting's name and explanation beside its control. The control sits below
 * in narrow cards, or always when `stacked`. Switches stay `inline` at every width.
 */
export function SettingRow({
  id,
  label,
  description,
  error,
  layout = "beside",
  children,
}: {
  id: string
  label: ReactNode
  description?: ReactNode
  error?: string
  layout?: "beside" | "inline" | "stacked"
  children: ReactNode
}) {
  return (
    <div
      className={cn(
        // Keeps a focused field clear of the top bar and the save dock.
        "[&_input]:scroll-mt-24 [&_input]:scroll-mb-32",
        "flex min-w-0 gap-x-8 gap-y-3 px-4 py-4 @lg:px-5",
        layout === "inline" && "items-start justify-between gap-x-5",
        layout === "stacked" && "flex-col",
        layout === "beside" &&
          "flex-col @xl:flex-row @xl:items-start @xl:justify-between"
      )}
    >
      <div className="max-w-[62ch] min-w-0 space-y-1">
        <Label
          id={layout === "stacked" ? `${id}-label` : undefined}
          htmlFor={layout === "stacked" ? undefined : id}
          className="leading-5"
        >
          {label}
        </Label>
        {description && (
          <p
            id={settingHelpId(id)}
            className="text-sm leading-5 text-muted-foreground"
          >
            {description}
          </p>
        )}
      </div>
      <div
        className={cn(
          "min-w-0",
          layout === "inline" && "shrink-0",
          layout === "beside" && "w-full @xl:w-64 @xl:shrink-0"
        )}
      >
        {children}
        {error && (
          <p role="alert" className="mt-2 text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
    </div>
  )
}

export function SettingSwitch({
  id,
  label,
  description,
  ...props
}: {
  id: string
  label: ReactNode
  description: ReactNode
} & Pick<
  ComponentProps<typeof Switch>,
  "checked" | "onCheckedChange" | "disabled" | "name"
>) {
  return (
    <SettingRow id={id} label={label} description={description} layout="inline">
      <Switch id={id} aria-describedby={settingHelpId(id)} {...props} />
    </SettingRow>
  )
}

export function SettingSelect<T extends string>({
  id,
  label,
  description,
  value,
  options,
  disabled,
  icon,
  onChange,
}: {
  id: string
  label: ReactNode
  description?: ReactNode
  value: T
  options: readonly { value: T; label: string; icon?: ReactNode }[]
  disabled?: boolean
  /** Shown beside the chosen value. */
  icon?: ReactNode
  onChange: (value: T) => void
}) {
  return (
    <SettingRow id={id} label={label} description={description}>
      <Select
        items={[...options]}
        value={value}
        disabled={disabled}
        onValueChange={(next) => next && onChange(next as T)}
      >
        <SelectTrigger
          id={id}
          className="w-full min-w-0"
          aria-describedby={description ? settingHelpId(id) : undefined}
        >
          {icon}
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {options.map((option) => (
            <SelectItem key={option.value} value={option.value}>
              {option.icon ? (
                <span className="flex items-center gap-2">
                  {option.icon}
                  {option.label}
                </span>
              ) : (
                option.label
              )}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </SettingRow>
  )
}

/** A few choices shown with what each one does, so they can be compared. */
export function SettingOptions<T extends string>({
  id,
  label,
  description,
  value,
  options,
  disabled,
  onChange,
}: {
  id: string
  label: string
  description?: ReactNode
  value: T
  options: readonly { value: T; label: string; description: string }[]
  disabled?: boolean
  onChange: (value: T) => void
}) {
  return (
    <SettingRow
      id={id}
      label={label}
      description={description}
      layout="stacked"
    >
      <RadioGroup
        aria-label={label}
        aria-describedby={description ? settingHelpId(id) : undefined}
        value={value}
        disabled={disabled}
        onValueChange={(next) => onChange(next as T)}
        className={cn(
          "gap-3",
          options.length === 3 ? "@2xl:grid-cols-3" : "@xl:grid-cols-2"
        )}
      >
        {options.map((option) => {
          const optionId = `${id}-${option.value.toLowerCase()}`
          return (
            <Label
              key={option.value}
              className="flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition-colors hover:bg-muted/50 has-data-checked:border-primary-text has-data-checked:bg-accent/50 has-data-disabled:cursor-not-allowed has-data-disabled:opacity-60"
            >
              <RadioGroupItem
                value={option.value}
                className="mt-0.5"
                aria-labelledby={`${optionId}-label`}
                aria-describedby={`${optionId}-help`}
              />
              <span className="min-w-0 space-y-1">
                <span
                  id={`${optionId}-label`}
                  className="block leading-5 font-medium"
                >
                  {option.label}
                </span>
                <span
                  id={`${optionId}-help`}
                  className="block text-sm leading-5 font-normal text-muted-foreground"
                >
                  {option.description}
                </span>
              </span>
            </Label>
          )
        })}
      </RadioGroup>
    </SettingRow>
  )
}

/** An input that shows its unit, such as days or minutes. */
export function UnitInput({
  unit,
  ...props
}: ComponentProps<typeof InputGroupInput> & { unit: string }) {
  return (
    <InputGroup>
      <InputGroupInput {...props} />
      <InputGroupAddon align="inline-end">
        <InputGroupText>{unit}</InputGroupText>
      </InputGroupAddon>
    </InputGroup>
  )
}

/** Explains how the settings above it behave, at the end of a section. */
export function SettingsNote({ children }: { children: ReactNode }) {
  return (
    <div className="flex gap-3 bg-muted/40 px-4 py-4 text-sm leading-5 text-muted-foreground @lg:px-5">
      <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
      <div className="max-w-[70ch] min-w-0 space-y-2">{children}</div>
    </div>
  )
}

export function SettingsNotice({
  icon: Icon = Info,
  role,
  children,
}: {
  icon?: LucideIcon
  role?: "status"
  children: ReactNode
}) {
  return (
    <div
      role={role}
      className="flex items-start gap-3 rounded-xl border bg-card px-4 py-3 text-sm leading-5"
    >
      <Icon
        aria-hidden="true"
        className="mt-0.5 size-4 shrink-0 text-muted-foreground"
      />
      <div className="min-w-0 space-y-1">{children}</div>
    </div>
  )
}

export function SettingsError({
  message,
  reloadLabel = "Reload latest settings",
  onReload,
  disabled,
}: {
  message: string
  reloadLabel?: string
  onReload?: () => void
  disabled?: boolean
}) {
  return (
    <Alert variant="destructive" className="px-4 py-3">
      <AlertCircle aria-hidden="true" />
      <AlertDescription className="space-y-3">
        <p>{message}</p>
        {onReload && (
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="text-foreground"
            disabled={disabled}
            onClick={onReload}
          >
            {reloadLabel}
          </Button>
        )}
      </AlertDescription>
    </Alert>
  )
}

/** Read-only facts, such as when something last ran. */
export function SettingsFacts({
  items,
  className,
}: {
  items: readonly { label: string; value: ReactNode }[]
  className?: string
}) {
  return (
    <dl
      className={cn(
        "grid gap-x-8 gap-y-5 px-4 py-4 text-sm @lg:grid-cols-2 @lg:px-5",
        className
      )}
    >
      {items.map(({ label, value }) => (
        <div key={label} className="min-w-0 space-y-1">
          <dt className="text-muted-foreground">{label}</dt>
          <dd className="font-medium [overflow-wrap:anywhere] tabular-nums">
            {value}
          </dd>
        </div>
      ))}
    </dl>
  )
}
