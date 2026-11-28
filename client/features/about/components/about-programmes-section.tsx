import Image, { type StaticImageData } from "next/image"

import nurtureImage from "@/assets/home-page/programme-nurture-a-tree.webp"
import upshiftImage from "@/assets/home-page/programme-upshift.webp"
import walkImage from "@/assets/home-page/programme-walk-the-talk.webp"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent } from "@/components/ui/card"

const programmes: {
  title: string
  category: string
  description: string
  image: StaticImageData
  alt: string
}[] = [
  {
    title: "Nurture A Tree",
    category: "Climate Change",
    description:
      "Scaling up tree plantation initiatives while empowering young people to lead climate action as Earth Ambassadors, promoting environmental stewardship, sustainability and community resilience.",
    image: nurtureImage,
    alt: "Y-VIA members caring for newly planted trees",
  },
  {
    title: "Walk the Talk",
    category: "Health & wellbeing",
    description:
      "Creating awareness and advocacy on non-communicable diseases (NCDs) through partnership with relevant organisations, while empowering young people as Health Ambassadors to lead peer education, community outreach and healthy lifestyle promotion.",
    image: walkImage,
    alt: "Y-VIA volunteers gathered for a health programme",
  },
  {
    title: "UPSHIFT",
    category: "Skills Building",
    description:
      "A social innovation and entrepreneurship programme implemented in collaboration with the Ministry of Education & Skills Development (MoESD) and UNICEF, equipping young people with the mindset, skills and opportunities to address real-world challenges through creativity, critical thinking and civic engagement.",
    image: upshiftImage,
    alt: "Young volunteers participating in a community programme",
  },
]

export function AboutProgrammesSection() {
  return (
    <section
      aria-labelledby="about-programmes-title"
      className="bg-[#fff7ec] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
          Programmes we take part in
        </p>
        <h2
          id="about-programmes-title"
          className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl"
        >
          Learn, lead and contribute.
        </h2>
        <p className="mt-4 max-w-3xl text-sm leading-7 text-[#625950] sm:text-base">
          Through programmes supported by YDF and partner organisations, Y-VIA
          members take part in climate action, health advocacy and skills
          development.
        </p>

        <div className="mt-10 grid gap-5 lg:grid-cols-3">
          {programmes.map((programme) => (
            <Card
              key={programme.title}
              className="gap-0 overflow-hidden rounded-2xl border border-[#eadbc9] bg-white py-0 shadow-none ring-0"
            >
              <div className="relative aspect-[16/9]">
                <Image
                  src={programme.image}
                  alt={programme.alt}
                  fill
                  sizes="(max-width: 1024px) 100vw, 33vw"
                  className="object-cover"
                />
              </div>
              <CardContent className="p-6">
                <Badge variant="outline" className="h-auto whitespace-normal">
                  {programme.category}
                </Badge>
                <h3 className="mt-4 text-xl font-semibold">
                  {programme.title}
                </h3>
                <p className="mt-3 text-sm leading-7 text-[#625950]">
                  {programme.description}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
        <div className="mt-8 rounded-2xl border border-[#eadbc9] bg-white p-6 sm:p-8">
          <h3 className="text-xl font-semibold">The Eight Essential Skills</h3>
          <p className="mt-3 text-sm leading-7 text-[#625950]">
            The Building Eight Essential Skills Universal Framework focuses on
            Communication (Listening, Speaking), Creative Problem Solving
            (Creativity, Problem Solving), Self-Management (adapting, planning),
            and Collaboration (Leadership, Teamwork).
          </p>
        </div>
      </div>
    </section>
  )
}
