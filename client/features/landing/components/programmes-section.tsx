import Image, { type StaticImageData } from "next/image"

import nurtureImage from "@/assets/home-page/programme-nurture-a-tree.webp"
import upshiftImage from "@/assets/home-page/programme-upshift.webp"
import walkImage from "@/assets/home-page/programme-walk-the-talk.webp"
import { Badge } from "@/components/ui/badge"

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
    image: nurtureImage,
    alt: "Y-VIA members tending young trees outdoors",
  },
  {
    category: "Health & wellbeing",
    title: "Walk the Talk",
    description:
      "Creating awareness and advocacy on non-communicable diseases (NCDs) through partnership with releavant organizations / institutions, while empowering young people as Health Ambassadors to lead peer education, community outreach, and healthy lifestyle promotion.",
    image: walkImage,
    alt: "Y-VIA volunteers and partners gathered for a health programme",
  },
  {
    category: "Social innovation & skills development",
    title: "UPSHIFT",
    description:
      "A social innovation and entrepreneurship programme implemented in collaboration with the Ministry of Education & Skills Development (MoESD) and UNICEF, equipping young people with the mindset, skills, and opportunities to address real- world challenges through creativity, critical thinking, and civic engagement.",
    image: upshiftImage,
    alt: "Young volunteers speaking together at a community event",
  },
]

export function ProgrammesSection() {
  return (
    <section
      id="opportunities"
      aria-labelledby="programmes-title"
      className="px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="max-w-3xl">
          <Badge variant="outline" className="mb-5">
            Programmes we take part in
          </Badge>
          <h2
            id="programmes-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            Learn, lead and contribute.
          </h2>
          <p className="mt-5 text-sm leading-7 sm:text-base sm:leading-8">
            Through programmes supported by YDF and partner organizations / institutions, Y-VIA
            members take part in climate action, health advocacy and skills
            development, contributing to their communities while growing through
            experience.
          </p>
        </div>

        <div className="mt-10 grid gap-10 sm:grid-cols-2 sm:gap-6 lg:grid-cols-3">
          {programmes.map((programme) => (
            <article
              key={programme.title}
              className="min-w-0 sm:last:col-span-2 sm:last:mx-auto sm:last:w-[calc(50%-0.75rem)] lg:last:col-span-1 lg:last:w-auto"
            >
              <div className="relative aspect-[1.75] overflow-hidden rounded-2xl">
                <Image
                  src={programme.image}
                  alt={programme.alt}
                  fill
                  sizes="(max-width: 768px) 100vw, 33vw"
                  className="object-cover"
                />
              </div>
              <Badge variant="outline" className="mt-5 inline-flex">
                {programme.category}
              </Badge>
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
