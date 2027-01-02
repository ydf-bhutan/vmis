"use client"

import { useId, type ReactNode } from "react"
import {
  CalendarDays,
  Flower2,
  Leaf,
  Monitor,
  Moon,
  Snowflake,
  Sun,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Separator } from "@/components/ui/separator"
import { Switch } from "@/components/ui/switch"
import { cn } from "@/lib/utils"
import { useAppearance } from "../hooks/use-appearance"
import { defaultAppearance, type Appearance } from "../lib/appearance"

const themes = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "Match device", icon: Monitor },
] as const

// Sample sizes are fixed pixels so they compare the options, not the setting.
const textSizes = [
  { value: "small", label: "Small", sample: 15 },
  { value: "default", label: "Default", sample: 18 },
  { value: "large", label: "Large", sample: 22 },
  { value: "extra_large", label: "Extra large", sample: 26 },
] as const

const seasons = [
  { value: "auto", label: "Match calendar", icon: CalendarDays },
  { value: "winter", label: "Winter", icon: Snowflake },
  { value: "spring", label: "Spring", icon: Flower2 },
  { value: "summer", label: "Summer", icon: Sun },
  { value: "autumn", label: "Autumn", icon: Leaf },
] as const

export function AppearanceSettings() {
  const { appearance, ready, update } = useAppearance()
  const motionId = useId()
  const seasonalId = useId()
  const changed = (Object.keys(defaultAppearance) as (keyof Appearance)[]).some(
    (key) => appearance[key] !== defaultAppearance[key]
  )

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Appearance</h2>
        </CardTitle>
        <CardDescription>
          Choose how VMIS looks when you are signed in. Changes save
          automatically and follow your account to other devices.
        </CardDescription>
        <CardAction>
          <Button
            variant="ghost"
            size="sm"
            disabled={!ready || !changed}
            onClick={() => update(defaultAppearance)}
          >
            Reset
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="space-y-6">
        <Section title="Theme">
          {(labelId) => (
            <RadioGroup
              aria-labelledby={labelId}
              value={appearance.theme}
              disabled={!ready}
              onValueChange={(value) =>
                update({ theme: value as Appearance["theme"] })
              }
              className="gap-3 sm:grid-cols-3"
            >
              {themes.map(({ value, label, icon: Icon }) => (
                <Option key={value} value={value} label={label} icon={<Icon />}>
                  <ThemePreview theme={value} />
                </Option>
              ))}
            </RadioGroup>
          )}
        </Section>
        <Separator />
        <Section
          title="Text size"
          description="Also adjusts the size of buttons, menus and spacing."
        >
          {(labelId) => (
            <RadioGroup
              aria-labelledby={labelId}
              value={appearance.text_size}
              disabled={!ready}
              onValueChange={(value) =>
                update({ text_size: value as Appearance["text_size"] })
              }
              className="grid-cols-2 gap-3 sm:grid-cols-4"
            >
              {textSizes.map(({ value, label, sample }) => (
                <Option key={value} value={value} label={label}>
                  <span
                    aria-hidden="true"
                    className="grid h-12 place-items-center rounded-md bg-muted font-medium"
                    style={{ fontSize: `${sample}px` }}
                  >
                    Aa
                  </span>
                </Option>
              ))}
            </RadioGroup>
          )}
        </Section>
        <Separator />
        <div className="flex items-center justify-between gap-6">
          <div className="space-y-1">
            <Label htmlFor={motionId}>Reduce motion</Label>
            <p
              id={`${motionId}-description`}
              className="text-sm text-muted-foreground"
            >
              Turn off animations and transitions. Your device&apos;s own
              setting always applies too.
            </p>
          </div>
          <Switch
            id={motionId}
            aria-describedby={`${motionId}-description`}
            checked={appearance.reduce_motion}
            disabled={!ready}
            onCheckedChange={(reduce_motion) => update({ reduce_motion })}
          />
        </div>
        <Separator />
        <div className="flex items-center justify-between gap-6">
          <div className="space-y-1">
            <Label htmlFor={seasonalId}>Seasonal effects</Label>
            <p
              id={`${seasonalId}-description`}
              className="text-sm text-muted-foreground"
            >
              Show snow in winter, petals in spring, butterflies in summer and
              leaves in autumn. They settle on cards and buttons until you brush
              them away with your mouse or finger. They stay off while motion is
              reduced.
            </p>
          </div>
          <Switch
            id={seasonalId}
            aria-describedby={`${seasonalId}-description`}
            checked={appearance.seasonal_effects}
            disabled={!ready}
            onCheckedChange={(seasonal_effects) => update({ seasonal_effects })}
          />
        </div>
        <Section
          title="Season"
          description="Match calendar changes with the time of year. Pick a season to see it all year."
        >
          {(labelId) => (
            <RadioGroup
              aria-labelledby={labelId}
              value={appearance.season}
              disabled={
                !ready ||
                !appearance.seasonal_effects ||
                appearance.reduce_motion
              }
              onValueChange={(value) =>
                update({ season: value as Appearance["season"] })
              }
              className="gap-3 sm:grid-cols-3 xl:grid-cols-5"
            >
              {seasons.map(({ value, label, icon: Icon }) => (
                <Option
                  key={value}
                  value={value}
                  label={label}
                  icon={<Icon />}
                  seasonLedge
                />
              ))}
            </RadioGroup>
          )}
        </Section>
      </CardContent>
    </Card>
  )
}

function Section({
  title,
  description,
  children,
}: {
  title: string
  description?: string
  children: (labelId: string) => ReactNode
}) {
  const id = useId()
  return (
    <section className="space-y-3">
      <div className="space-y-1">
        <h3 id={id} className="text-sm font-medium">
          {title}
        </h3>
        {description && (
          <p className="text-sm text-muted-foreground">{description}</p>
        )}
      </div>
      {children(id)}
    </section>
  )
}

function Option({
  value,
  label,
  icon,
  seasonLedge,
  children,
}: {
  value: string
  label: string
  icon?: ReactNode
  /** Lets seasonal effects settle here, so a picked season shows at once. */
  seasonLedge?: boolean
  children?: ReactNode
}) {
  return (
    <Label
      data-season-ledge={seasonLedge ? "" : undefined}
      className="flex cursor-pointer flex-col items-stretch gap-3 rounded-lg border p-3 transition-colors hover:bg-muted/50 has-data-checked:border-primary-text has-data-checked:bg-accent/50 has-data-disabled:cursor-not-allowed has-data-disabled:opacity-50"
    >
      {children}
      <span className="flex items-center gap-2 text-sm font-medium [&>svg]:size-4 [&>svg]:shrink-0 [&>svg]:text-muted-foreground">
        {icon}
        <span className="min-w-0 flex-1">{label}</span>
        <RadioGroupItem value={value} />
      </span>
    </Label>
  )
}

function ThemePreview({ theme }: { theme: Appearance["theme"] }) {
  return (
    <span
      aria-hidden="true"
      className="flex h-20 overflow-hidden rounded-md border"
    >
      {theme !== "dark" && <PreviewPane className="light" />}
      {theme !== "light" && <PreviewPane className="dark" />}
    </span>
  )
}

function PreviewPane({ className }: { className: string }) {
  return (
    <span className={cn("flex min-w-0 flex-1 bg-background", className)}>
      <span className="w-1/4 border-r border-border bg-sidebar p-1.5">
        <span className="block h-1.5 rounded-full bg-primary" />
        <span className="mt-1.5 block h-1.5 rounded-full bg-muted-foreground/30" />
        <span className="mt-1.5 block h-1.5 rounded-full bg-muted-foreground/30" />
      </span>
      <span className="flex-1 p-2">
        <span className="block h-2 w-1/2 rounded-full bg-foreground/80" />
        <span className="mt-2 block h-9 rounded border border-border bg-card" />
      </span>
    </span>
  )
}
