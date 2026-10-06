import Image from "next/image"

import { Badge } from "@/components/ui/badge"
import { Card } from "@/components/ui/card"
import { galleryImages } from "@/features/gallery/data/gallery-images"
import { cn } from "@/lib/utils"

export function GalleryWall() {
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
              <Card className="group gap-0 overflow-hidden border-0 bg-[#29231d] py-0 shadow-sm ring-1 ring-black/5">
                <figure className={cn("relative overflow-hidden", item.aspect)}>
                  <Image
                    src={item.src}
                    alt={item.alt}
                    fill
                    sizes="(max-width: 639px) calc(100vw - 2rem), (max-width: 1023px) calc(50vw - 2rem), calc(33vw - 2rem)"
                    className={cn(
                      "object-cover transition-transform duration-700 ease-out group-hover:scale-[1.025] motion-reduce:transition-none",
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
                  </figcaption>
                </figure>
              </Card>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
