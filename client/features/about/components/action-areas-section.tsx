import Image from "next/image"

import communityImage from "@/assets/home-page/about-community.webp"
import { Badge } from "@/components/ui/badge"

const areas = [
  "Community Service",
  "Peer Help",
  "Advocacy Campaigns",
  "Raise Fund",
  "Networking",
  "Capacity Building",
  "Care & Support for all sentient beings",
  "Promotion of culture (Flora & Fauna)",
] as const

export function ActionAreasSection() {
  return (
    <section
      id="our-work"
      aria-labelledby="action-areas-title"
      className="scroll-mt-28 bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto grid w-full max-w-7xl items-center gap-10 lg:grid-cols-[minmax(0,0.75fr)_minmax(0,1.25fr)] lg:gap-20">
        <div className="relative aspect-[4/5] overflow-hidden rounded-3xl sm:aspect-[16/10] lg:aspect-[4/5]">
          <Image
            src={communityImage}
            alt="Y-VIA volunteers serving their community"
            fill
            sizes="(max-width: 1024px) 100vw, 38vw"
            className="object-cover"
          />
        </div>
        <div>
          <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
            Our areas of action
          </p>
          <h2
            id="action-areas-title"
            className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            Many ways to serve.
            <br />
            One shared commitment.
          </h2>
          <p className="mt-5 max-w-2xl text-sm leading-7 text-[#50473d] sm:text-base sm:leading-8">
            Y-VIA brings young people into activities that respond to community
            needs and create opportunities to learn, collaborate and contribute.
          </p>
          <div className="mt-8 flex flex-wrap gap-2.5">
            {areas.map((area) => (
              <Badge
                key={area}
                variant="outline"
                className="h-auto border-[#eadbc9] bg-[#fff7ec] px-3 py-2 text-sm whitespace-normal"
              >
                {area}
              </Badge>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}
