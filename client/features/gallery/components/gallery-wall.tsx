"use client"

import Image from "next/image"
import { Eye } from "lucide-react"
import { useState } from "react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card } from "@/components/ui/card"
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet"
import {
  galleryImages,
  type GalleryImage,
} from "@/features/gallery/data/gallery-images"
import { cn } from "@/lib/utils"

export function GalleryWall() {
  const [selectedImage, setSelectedImage] = useState<GalleryImage | null>(null)
  const [detailsOpen, setDetailsOpen] = useState(false)

  return (
    <section
      aria-labelledby="gallery-wall-title"
      className="bg-[#fafaf9] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mb-10 flex flex-col gap-5 sm:mb-12 sm:flex-row sm:items-end sm:justify-between">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
              Life at Y-VIA
            </p>
            <h2
              id="gallery-wall-title"
              className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl"
            >
              The movement, frame by frame.
            </h2>
            <p className="mt-4 text-sm leading-7 text-[#625950] sm:text-base">
              From learning rooms to green hillsides, every image reflects the
              energy, care and connection young volunteers bring to their
              communities.
            </p>
            <p className="mt-3 text-sm font-medium text-[#625950]">
              Select a photo to see its story and available event details.
            </p>
          </div>
          <Badge
            variant="outline"
            className="h-auto border-[#ddd5ca] bg-white px-3 py-1.5"
          >
            {galleryImages.length} moments
          </Badge>
        </div>

        <ul className="columns-1 gap-4 sm:columns-2 lg:columns-3 lg:gap-5">
          {galleryImages.map((item, index) => (
            <li key={item.id} className="mb-4 break-inside-avoid lg:mb-5">
              <Card className="group relative gap-0 overflow-hidden border-0 bg-[#29231d] py-0 shadow-sm ring-1 ring-black/5 transition-shadow focus-within:shadow-lg hover:shadow-lg motion-reduce:transition-none">
                <figure className={cn("relative overflow-hidden", item.aspect)}>
                  <Image
                    src={item.src}
                    alt={item.alt}
                    fill
                    sizes="(max-width: 639px) calc(100vw - 2rem), (max-width: 1023px) calc(50vw - 2rem), calc(33vw - 2rem)"
                    className={cn(
                      "object-cover transition-transform duration-700 ease-out group-focus-within:scale-[1.025] group-hover:scale-[1.025] motion-reduce:transition-none",
                      item.position
                    )}
                    priority={index < 3}
                  />
                  <div
                    aria-hidden="true"
                    className="absolute inset-0 bg-linear-to-t from-black/75 via-black/5 to-transparent"
                  />
                  <figcaption className="absolute inset-x-0 bottom-0 p-4 sm:p-5">
                    <Badge className="mb-2 h-auto bg-white/15 px-2 py-1 text-[11px] text-white backdrop-blur-sm">
                      {item.category}
                    </Badge>
                    <h3 className="max-w-xs text-base font-semibold text-white sm:text-lg">
                      {item.title}
                    </h3>
                    <span className="mt-2 inline-flex items-center gap-1.5 text-xs font-medium text-white/90 opacity-80 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
                      <Eye className="size-3.5" aria-hidden="true" /> View photo
                      details
                    </span>
                  </figcaption>
                </figure>
                <Button
                  variant="ghost"
                  className="absolute inset-0 z-10 h-full w-full rounded-xl bg-transparent p-0 hover:bg-transparent focus-visible:border-white focus-visible:ring-white/80"
                  onClick={() => {
                    setSelectedImage(item)
                    setDetailsOpen(true)
                  }}
                >
                  <span className="sr-only">View details for {item.title}</span>
                </Button>
              </Card>
            </li>
          ))}
        </ul>

        <Sheet open={detailsOpen} onOpenChange={setDetailsOpen}>
          {selectedImage && (
            <SheetContent
              showOverlay={false}
              className="w-full! overflow-y-auto p-0 sm:max-w-2xl!"
            >
              <SheetHeader className="pt-7 pr-12 pb-5 sm:px-8 sm:pr-14">
                <div className="mb-2 flex flex-wrap gap-2">
                  <Badge variant="outline">{selectedImage.category}</Badge>
                  {selectedImage.eventDetails.isSample && (
                    <Badge variant="secondary">Sample event details</Badge>
                  )}
                </div>
                <SheetTitle className="text-2xl font-semibold tracking-tight">
                  {selectedImage.title}
                </SheetTitle>
                <SheetDescription className="leading-6">
                  {selectedImage.story ?? selectedImage.alt}
                </SheetDescription>
              </SheetHeader>

              <div className="relative mx-4 aspect-[4/3] overflow-hidden rounded-xl bg-muted sm:mx-8">
                <Image
                  src={selectedImage.src}
                  alt={selectedImage.alt}
                  fill
                  sizes="(max-width: 639px) calc(100vw - 2rem), 640px"
                  className={cn("object-cover", selectedImage.position)}
                />
              </div>

              <div className="space-y-5 px-4 pt-6 pb-10 sm:px-8">
                <h4 className="text-base font-semibold">About this moment</h4>
                {selectedImage.eventDetails.isSample && (
                  <p className="rounded-xl border border-[#eadbc9] bg-[#fff7ec] p-4 text-sm leading-6 text-[#625950]">
                    The date, venue and participants below are illustrative;
                    they have not been confirmed for this photo.
                  </p>
                )}
                <dl className="grid gap-4 text-sm sm:grid-cols-2">
                  <div className="rounded-xl border bg-muted/30 p-4">
                    <dt className="font-medium text-muted-foreground">When</dt>
                    <dd className="mt-1 font-medium">
                      {selectedImage.eventDetails.date}
                    </dd>
                  </div>
                  <div className="rounded-xl border bg-muted/30 p-4">
                    <dt className="font-medium text-muted-foreground">Where</dt>
                    <dd className="mt-1 font-medium">
                      {selectedImage.eventDetails.venue}
                    </dd>
                  </div>
                  <div className="rounded-xl border bg-muted/30 p-4 sm:col-span-2">
                    <dt className="font-medium text-muted-foreground">
                      Who was there
                    </dt>
                    <dd className="mt-1 font-medium">
                      {selectedImage.eventDetails.participants}
                    </dd>
                  </div>
                </dl>
              </div>
            </SheetContent>
          )}
        </Sheet>
      </div>
    </section>
  )
}
