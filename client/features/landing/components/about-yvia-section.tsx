import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"
import geometricArchArtwork from "@/assets/geometric-arch-frame.webp"
import communityImage from "@/assets/home-page/about-community.webp"
import plantingImage from "@/assets/home-page/about-tree-planting.webp"

export function AboutYviaSection() {
  return (
    <section
      id="about-yvia"
      aria-labelledby="about-yvia-title"
      className="relative isolate overflow-hidden bg-[#fff7ec] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <Image
        src={geometricArchArtwork}
        alt=""
        aria-hidden="true"
        sizes="100vw"
        className="pointer-events-none absolute inset-x-0 bottom-0 -z-10 h-auto w-full opacity-10"
      />
      <div className="mx-auto grid w-full max-w-7xl items-center gap-10 md:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] md:gap-12 lg:gap-20">
        <div className="max-w-xl">
          <p className="mb-5 inline-flex rounded-full border border-[#eadbc9] bg-white/75 px-3 py-1 text-xs font-medium">
            Young Volunteers In Action
          </p>
          <h2
            id="about-yvia-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            A place to serve.
            <br />A chance to lead.
          </h2>
          <div className="mt-5 space-y-4 text-sm leading-7 text-[#50473d] sm:mt-6 sm:space-y-5 sm:text-base sm:leading-8">
            <p>
              Young Volunteers in Action (Y-VIA) is the Bhutan Youth Development
              Fund&apos;s network for youth volunteerism, leadership and civic
              engagement.
            </p>
            <p>
              Through community service, advocacy and skills development, young
              people work together on issues that matter to Bhutan&apos;s
              people, culture and environment. At the heart of Y-VIA is a shared
              ambition: to contribute to Gross National Happiness through
              volunteerism and leadership.
            </p>
          </div>
          <Button
            nativeButton={false}
            render={<Link href="/about-us" />}
            size="lg"
            className="mt-8 h-11 rounded-xl px-5"
          >
            Get to know Y-VIA <ArrowUpRight aria-hidden="true" />
          </Button>
        </div>

        <figure className="mx-auto grid w-full max-w-2xl grid-cols-2 items-end gap-3 sm:gap-6 lg:max-w-none">
          <div className="relative mt-8 aspect-[3/4] overflow-hidden rounded-2xl shadow-lg shadow-[#8d5b37]/10 sm:mt-16 sm:rounded-3xl">
            <Image
              src={communityImage}
              alt="Y-VIA volunteer working outdoors"
              fill
              sizes="(max-width: 767px) 45vw, (max-width: 1024px) 23vw, 24vw"
              className="object-cover"
            />
          </div>
          <div className="relative mb-8 aspect-[3/4] overflow-hidden rounded-2xl shadow-lg shadow-[#8d5b37]/10 sm:mb-16 sm:rounded-3xl">
            <Image
              src={plantingImage}
              alt="Two young volunteers planting a tree together"
              fill
              sizes="(max-width: 767px) 45vw, (max-width: 1024px) 23vw, 24vw"
              className="object-cover"
            />
          </div>
          <figcaption className="sr-only">
            Y-VIA volunteers serving their communities
          </figcaption>
        </figure>
      </div>
    </section>
  )
}
