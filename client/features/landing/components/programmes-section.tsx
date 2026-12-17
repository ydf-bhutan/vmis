import Image, { type StaticImageData } from "next/image"
import { siteImages } from "@/lib/site-images"

const programmes: {
  category: string
  title: string
  description: string
  image: StaticImageData
  alt: string
}[] = [
  {
    category: "Climate change",
    title: "Nurture A Tree",
    description:
      "Scaling up tree plantation initiatives while empowering young people to lead climate action as Earth Ambassadors, promoting environmental stewardship, sustainability, and community resilience.",
    image: siteImages.programmes.nurtureATree,
    alt: "Hands planting a young sapling in freshly dug soil",
  },
  {
    category: "Health & wellbeing",
    title: "Walk the Talk",
    description:
      "Young people work with partner organizations / institutions as Health Ambassadors, raising awareness of non-communicable diseases through peer education and community outreach.",
    image: siteImages.programmes.walkTheTalk,
    alt: "Walk the Talk health campaign participants and Y-VIA volunteers gathered around a campaign banner",
  },
  {
    category: "Social innovation & skills development",
    title: "UPSHIFT",
    description:
      "A social innovation and entrepreneurship programme with the Ministry of Education & Skills Development (MoESD) and UNICEF, helping young people develop skills to address challenges in their communities.",
    image: siteImages.programmes.upshift,
    alt: "Y-VIA participants working together on a hands-on activity during a workshop",
  },
]

export function ProgrammesSection() {
  return (
    <section
      id="opportunities"
      aria-labelledby="programmes-title"
      className="bg-[#fffdfa] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="mb-4 text-sm font-medium text-[#765331]">
            Our programmes
          </p>
          <h2
            id="programmes-title"
            className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Learning through action.
          </h2>
          <p className="mx-auto mt-4 max-w-[65ch] text-sm leading-7 sm:text-base">
            Through programmes supported by YDF and partner organizations /
            institutions, Y-VIA members take part in climate action, health
            advocacy and skills development, contributing to their communities
            while growing through experience.
          </p>
        </div>

        <div className="mt-10 grid gap-10 sm:grid-cols-2 sm:gap-6 lg:grid-cols-3">
          {programmes.map((programme) => (
            <article
              key={programme.title}
              className="min-w-0 sm:last:col-span-2 sm:last:mx-auto sm:last:w-[calc(50%-0.75rem)] lg:last:col-span-1 lg:last:w-auto"
            >
              <div className="relative aspect-[1.75] overflow-hidden rounded-lg">
                <Image
                  src={programme.image}
                  alt={programme.alt}
                  fill
                  sizes="(min-width: 84rem) 26rem, (min-width: 64rem) calc((100vw - 7rem) / 3), (min-width: 40rem) calc((100vw - 4.5rem) / 2), calc(100vw - 2rem)"
                  className="object-cover"
                />
              </div>
              <p className="mt-5 text-sm font-medium text-[#765331]">
                {programme.category}
              </p>
              <h3 className="mt-2 text-2xl font-semibold tracking-tight">
                {programme.title}
              </h3>
              <p className="mt-3 text-sm leading-7 sm:text-base">
                {programme.description}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
