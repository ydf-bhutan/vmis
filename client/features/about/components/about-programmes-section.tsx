import Image, { type StaticImageData } from "next/image"
import { siteImages } from "@/lib/site-images"

const programmes: {
  title: string
  category: string
  description: string | string[]
  image: StaticImageData
  alt: string
}[] = [
  {
    title: "Nurture A Tree",
    category: "Climate Change",
    description:
      "Scaling up tree plantation initiatives while empowering young people to lead climate action as Earth Ambassadors, promoting environmental stewardship, sustainability and community resilience.",
    image: siteImages.programmes.nurtureATree,
    alt: "Hands planting a young sapling in freshly dug soil",
  },
  {
    title: "Walk the Talk",
    category: "Health & wellbeing",
    description: [
      "Walk the Talk is a youth-led health advocacy initiative under YDF’s Health and Wellbeing pillar. It provides a platform for young people to become champions of health by raising awareness, promoting healthy lifestyles, and advocating for positive health behaviours within their schools and communities.",
      "Through awareness campaigns, peer engagement, community outreach and advocacy activities, the programme empowers young people to take the lead in addressing health issues, influencing positive behaviour change and building healthier, more informed communities.",
    ],
    image: siteImages.programmes.walkTheTalk,
    alt: "Y-VIA volunteers gathered for a health programme",
  },
  {
    title: "UPSHIFT",
    category: "Skills Building",
    description:
      "A social innovation and entrepreneurship programme implemented in collaboration with the Ministry of Education & Skills Development (MoESD) and UNICEF, equipping young people with the mindset, skills and opportunities to address real-world challenges through creativity, critical thinking and civic engagement.",
    image: siteImages.programmes.upshift,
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
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-sm font-medium text-primary-text">
            Programmes we take part in
          </p>
          <h2
            id="about-programmes-title"
            className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Learn, lead and contribute.
          </h2>
          <p className="mx-auto mt-4 max-w-[65ch] text-sm leading-7 text-[#625950] sm:text-base">
            Through programmes supported by YDF and partner organisations, Y-VIA
            members take part in climate action, health advocacy and skills
            development.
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
              <p className="mt-5 text-sm font-medium text-primary-text">
                {programme.category}
              </p>
              <h3 className="mt-2 text-2xl font-semibold tracking-tight">
                {programme.title}
              </h3>
              <div className="mt-3 space-y-3 text-sm leading-7 text-[#625950]">
                {(Array.isArray(programme.description)
                  ? programme.description
                  : [programme.description]
                ).map((paragraph) => (
                  <p key={paragraph}>{paragraph}</p>
                ))}
              </div>
            </article>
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
