import Image from "next/image"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"
import { siteImages } from "@/lib/site-images"

export function YdfSection() {
  return (
    <section
      id="about-ydf"
      aria-labelledby="about-ydf-title"
      className="bg-[#fffdfa] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto grid w-full max-w-7xl items-center gap-10 md:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] md:gap-12 lg:grid-cols-2 lg:gap-20">
        <figure className="flex flex-col items-center text-center">
          <Image
            src={siteImages.brand.ydfEmblem}
            alt="Bhutan Youth Development Fund emblem"
            width={210}
            height={224}
            sizes="210px"
            className="h-auto w-36 object-contain sm:w-44 lg:w-52"
          />
          <figcaption>
            <strong className="mt-5 block text-xl font-semibold sm:text-2xl">
              Bhutan Youth Development Fund
            </strong>
            <span className="mt-2 block text-sm text-[#625950] sm:text-base">
              A better today, a brighter tomorrow for the youth of Bhutan
            </span>
          </figcaption>
        </figure>

        <div className="max-w-xl">
          <p className="mb-4 text-sm font-medium text-[#765331]">
            The organisation behind Y-VIA
          </p>
          <h2
            id="about-ydf-title"
            className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Supporting Bhutan&apos;s
            <br /> young people.
          </h2>
          <div className="mt-4 space-y-4 text-sm leading-7 text-[#50473d] sm:text-base">
            <p>
              The Bhutan Youth Development Fund supports young people through
              education, skills development, leadership and community
              engagement. Y-VIA brings this commitment to life through a network
              dedicated to youth participation and service.
            </p>
            <p>
              Supported by YDF&apos;s Programmes &amp; Skills Development
              Department, volunteers and coordinators connect local initiative
              with a shared purpose across Bhutan.
            </p>
          </div>
          <Button
            nativeButton={false}
            render={
              <a
                href="https://www.bhutanyouth.org/"
                target="_blank"
                rel="noopener noreferrer"
              />
            }

            className="mt-8 px-5"
          >
            Learn more about YDF <ArrowUpRight aria-hidden="true" />
          </Button>
        </div>
      </div>
    </section>
  )
}
