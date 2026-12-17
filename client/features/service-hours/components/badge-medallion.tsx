"use client"

import Image from "next/image"
import type { CSSProperties } from "react"
import { Award } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { cn } from "@/lib/utils"

/**
 * Badge artwork in a round medallion. Size it with rem-based classes
 * (e.g. `size-12`). `reveal` (0–1) desaturates artwork that has not been
 * earned yet, so the next badge "colours in" as progress grows. Set `eager`
 * for the main medallion above the fold; presigned artwork URLs are short
 * lived, so they are loaded eagerly rather than preloaded in the page head.
 */
export function BadgeMedallion({
  source,
  reveal = 1,
  previewName,
  className,
  eager = false,
}: {
  source: string | null
  reveal?: number
  previewName?: string
  className?: string
  eager?: boolean
}) {
  const filter =
    reveal >= 1
      ? "none"
      : `grayscale(${1 - reveal}) opacity(${0.55 + 0.45 * reveal})`
  const canPreview = source && previewName
  const artwork = source ? (
    <Image
      src={source}
      alt=""
      width={128}
      height={128}
      unoptimized
      loading={eager ? "eager" : "lazy"}
      className={cn(
        "size-full rounded-full object-contain filter-(--badge-filter)",
        canPreview &&
          "group-hover/button:filter-none group-focus-visible/button:filter-none motion-safe:transition-[filter]"
      )}
    />
  ) : (
    <Award className="size-1/2 text-primary-text" style={{ filter }} />
  )

  return (
    <span
      aria-hidden={canPreview ? undefined : true}
      className={cn(
        "grid shrink-0 place-items-center rounded-full bg-primary/10",
        className
      )}
      style={{ "--badge-filter": filter } as CSSProperties}
    >
      {source && previewName ? (
        <Dialog>
          <DialogTrigger
            render={
              <Button
                type="button"
                variant="ghost"
                className="relative size-full cursor-zoom-in rounded-full p-0 hover:bg-transparent pointer-coarse:size-full"
                aria-label={`Enlarge ${previewName}`}
              />
            }
          >
            {artwork}
          </DialogTrigger>
          <DialogContent>
            <DialogTitle className="pr-8">{previewName}</DialogTitle>
            <div className="mx-auto grid aspect-square w-full max-w-72 place-items-center rounded-full bg-primary/10 p-4 sm:p-6">
              <Image
                src={source}
                alt=""
                width={320}
                height={320}
                unoptimized
                className="size-full object-contain"
              />
            </div>
          </DialogContent>
        </Dialog>
      ) : (
        artwork
      )}
    </span>
  )
}
