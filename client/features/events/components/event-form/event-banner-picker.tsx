"use client"

import Image from "next/image"
import { useId, useRef, useState } from "react"
import { ImagePlus, Palette, Shuffle, Upload, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { cn } from "@/lib/utils"
import { EventBannerBackground } from "@/features/events/components/event-banner-background"
import {
  BANNER_THEME_GROUPS,
  DEFAULT_BANNER_THEMES,
  bannerThemeSrc,
  isEventBannerTheme,
  resolveBannerTheme,
  type EventBannerTheme,
} from "@/features/events/lib/default-banners"
import type { AttachmentDraft } from "./event-form-types"

const ACCEPTED_TYPES = ["image/png", "image/jpeg"]

type Mode = "designs" | "upload"

export function EventBannerPicker({
  title,
  theme,
  onThemeChange,
  bannerImage,
  bannerImageUrl,
  selectBannerImage,
  clearBannerImage,
  canUpload,
  error,
}: {
  title: string
  theme: EventBannerTheme | null
  onThemeChange: (theme: EventBannerTheme) => void
  bannerImage: AttachmentDraft | null
  bannerImageUrl?: string
  selectBannerImage: (file: File) => void
  clearBannerImage: () => void
  canUpload: boolean
  error?: string
}) {
  const headingId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [mode, setMode] = useState<Mode>(bannerImage ? "upload" : "designs")
  const [dragging, setDragging] = useState(false)
  // Until a design is chosen, show the one the event name suggests; it is
  // saved with the event so the banner never shifts later.
  const design = resolveBannerTheme(theme, title)

  function chooseDesign(next: EventBannerTheme) {
    onThemeChange(next)
    if (bannerImage) clearBannerImage()
  }

  function shuffle() {
    const others = DEFAULT_BANNER_THEMES.filter(
      (item) => item.name !== design.name
    )
    chooseDesign(others[Math.floor(Math.random() * others.length)].name)
  }

  function takeFile(file: File | undefined) {
    if (file && ACCEPTED_TYPES.includes(file.type)) selectBannerImage(file)
  }

  return (
    <section aria-labelledby={headingId} className="space-y-3">
      <div>
        <h3 id={headingId} className="text-sm font-medium">
          Event banner
        </h3>
        <p className="mt-1 text-sm text-muted-foreground">
          Pick a design or upload your own image. The preview matches the banner
          volunteers see.
        </p>
      </div>

      <div
        role="img"
        aria-label={
          bannerImageUrl
            ? "Preview of your uploaded banner"
            : `Preview of the ${design.label} banner design`
        }
        className="relative h-32 overflow-hidden rounded-xl border sm:h-40"
      >
        <EventBannerBackground imageUrl={bannerImageUrl} theme={design.name} />
        <span className="absolute bottom-2 left-2 rounded-md bg-background/90 px-2 py-1 text-xs font-medium shadow-sm">
          {bannerImageUrl ? "Your image" : design.label}
        </span>
      </div>

      <Tabs value={mode} onValueChange={(value) => setMode(value as Mode)}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <TabsList>
            <TabsTrigger value="designs">
              <Palette />
              Designs
            </TabsTrigger>
            <TabsTrigger value="upload">
              <ImagePlus />
              Your image
            </TabsTrigger>
          </TabsList>
          {mode === "designs" && (
            <Button type="button" variant="ghost" size="sm" onClick={shuffle}>
              <Shuffle />
              Shuffle
            </Button>
          )}
        </div>

        <TabsContent value="designs" className="space-y-4 pt-1">
          {bannerImage && (
            <p className="text-sm text-muted-foreground">
              Your uploaded image is in use. Choosing a design replaces it.
            </p>
          )}
          <RadioGroup
            value={bannerImage ? null : design.name}
            onValueChange={(value) => {
              if (isEventBannerTheme(value as string))
                chooseDesign(value as EventBannerTheme)
            }}
            aria-labelledby={headingId}
            className="gap-4"
          >
            {BANNER_THEME_GROUPS.map((group) => (
              <div key={group.id} className="space-y-2">
                <p className="text-xs font-medium text-muted-foreground">
                  {group.label}
                </p>
                <div className="grid grid-cols-2 gap-x-2 gap-y-3 sm:grid-cols-4 lg:grid-cols-7">
                  {DEFAULT_BANNER_THEMES.filter(
                    (item) => item.group === group.id
                  ).map((item) => (
                    <Label
                      key={item.name}
                      className="flex min-w-0 cursor-pointer flex-col items-stretch gap-1.5 font-normal"
                    >
                      <span className="relative block aspect-[2/1] overflow-hidden rounded-md border ring-offset-2 ring-offset-background transition-shadow has-focus-visible:ring-2 has-focus-visible:ring-ring has-data-checked:ring-2 has-data-checked:ring-primary-button motion-reduce:transition-none">
                        <Image
                          src={bannerThemeSrc(item.name)}
                          alt=""
                          fill
                          unoptimized
                          className={cn(
                            "object-cover",
                            item.scene ? "object-bottom" : "object-center"
                          )}
                        />
                        <RadioGroupItem
                          value={item.name}
                          className="absolute top-1.5 right-1.5 bg-background shadow-sm"
                        />
                      </span>
                      <span className="truncate text-xs">{item.label}</span>
                    </Label>
                  ))}
                </div>
              </div>
            ))}
          </RadioGroup>
        </TabsContent>

        <TabsContent value="upload" className="pt-1">
          {bannerImage ? (
            <div className="flex flex-wrap items-center gap-2 rounded-lg border bg-muted/20 px-3 py-2 text-sm">
              <ImagePlus className="size-4 shrink-0 text-muted-foreground" />
              <span className="min-w-0 flex-1 truncate font-medium">
                {bannerImage.name}
              </span>
              <span className="text-xs text-muted-foreground">
                {(bannerImage.size / 1024 / 1024).toFixed(2)} MB
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={!canUpload}
                onClick={() => inputRef.current?.click()}
              >
                Replace
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  clearBannerImage()
                  setMode("designs")
                }}
              >
                <X />
                Use a design
              </Button>
            </div>
          ) : (
            <Button
              type="button"
              variant="outline"
              disabled={!canUpload}
              onClick={() => inputRef.current?.click()}
              onDragOver={(event) => {
                event.preventDefault()
                setDragging(true)
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault()
                setDragging(false)
                if (canUpload) takeFile(event.dataTransfer.files[0])
              }}
              className={cn(
                "h-auto w-full flex-col gap-1 border-dashed py-8 whitespace-normal",
                dragging && "border-primary-button bg-accent"
              )}
            >
              <Upload className="size-5 text-muted-foreground" />
              <span className="font-medium">
                Upload an image or drag it here
              </span>
              <span className="text-xs font-normal text-muted-foreground">
                PNG or JPEG, up to 5 MB. Wide images (about 3:1) look best.
              </span>
            </Button>
          )}
        </TabsContent>
      </Tabs>

      <Input
        id="event-banner"
        ref={inputRef}
        type="file"
        accept={ACCEPTED_TYPES.join(",")}
        disabled={!canUpload}
        className="sr-only"
        aria-label="Upload an event banner image"
        onChange={(event) => {
          takeFile(event.target.files?.[0])
          event.currentTarget.value = ""
        }}
      />
      {error && <FieldError>{error}</FieldError>}
    </section>
  )
}
