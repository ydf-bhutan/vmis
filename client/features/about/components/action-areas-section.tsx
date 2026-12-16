import Image from "next/image"
import { siteImages } from "@/lib/site-images"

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
            src={siteImages.about.volunteerSpeaking}
            alt="A Y-VIA volunteer speaking at a volunteer session"
            fill
            sizes="(max-width: 1024px) 100vw, 38vw"
            className="object-cover"
          />
        </div>
        <div>
          <p className="text-sm font-medium text-primary-text">
            Our areas of action
          </p>
          <h2
            id="action-areas-title"
            className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Many ways to serve.
            <br />
            One shared commitment.
          </h2>
          <p className="mt-5 max-w-2xl text-sm leading-7 text-[#50473d] sm:text-base sm:leading-8">
            Y-VIA brings young people into activities that respond to community
            needs and create opportunities to learn, collaborate and contribute.
          </p>
          <ul className="mt-8 grid gap-x-6 sm:grid-cols-2">
            {areas.map((area) => (
              <li
                key={area}
                className="border-t border-[#eadbc9] py-3 text-sm leading-6 text-[#50473d]"
              >
                {area}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
