import Image from "next/image"
import { siteImages } from "@/lib/site-images"

export function AboutHero() {
  return (
    <section
      aria-labelledby="about-page-title"
      className="-mt-20 bg-[#fff7ec] px-4 pt-36 pb-16 text-[#29231d] sm:px-6 sm:pt-40 sm:pb-20 lg:px-8"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-4xl text-center">
          <p className="text-sm font-medium text-[#765331]">
            About Young Volunteers In Action
          </p>
          <h1
            id="about-page-title"
            className="mt-4 text-4xl leading-tight font-semibold sm:text-5xl lg:text-[3.5rem]"
          >
            Young people. A shared purpose. A contribution that matters.
          </h1>
          <p className="mx-auto mt-5 max-w-2xl text-base leading-7 text-[#50473d] sm:text-lg sm:leading-8">
            Y-VIA is a youth network under the Bhutan Youth Development Fund,
            bringing young people together through volunteerism, leadership and
            civic engagement.
          </p>
        </div>
        <div className="relative mt-8 aspect-[4/3] overflow-hidden rounded-lg sm:mt-10 sm:aspect-[16/9] lg:aspect-[2.2/1]">
          <Image
            src={siteImages.hero.volunteersGroup}
            alt="Y-VIA volunteers gathered outdoors in Bhutan"
            fill
            preload
            sizes="(min-width: 84rem) 80rem, (min-width: 64rem) calc(100vw - 4rem), (min-width: 40rem) calc(100vw - 3rem), calc(100vw - 2rem)"
            className="object-cover object-center"
          />
        </div>
      </div>
    </section>
  )
}
