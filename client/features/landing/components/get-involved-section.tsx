import Image from "next/image"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import hillsArtwork from "@/assets/abstract-rounded-hills.webp"

const roles = [
  {
    eyebrow: "Participate & grow",
    title: "Volunteer",
    description:
      "Bring your ideas and energy to community activities. Learn through service and grow alongside other young people.",
    points: [
      "Take part in activities and projects",
      "Build teamwork and leadership skills",
      "Contribute to your community",
    ],
    audience: "For young people aged 8–24",
  },
  {
    eyebrow: "Guide & encourage",
    title: "Cluster coordinator",
    description:
      "Help young people in your school or community organization / institution turn their ideas into meaningful action.",
    points: [
      "Guide youth-led initiatives",
      "Organize regular activities",
      "Connect your volunteers with YDF",
    ],
    audience: "For teachers, youth workers & professionals",
  },
  {
    eyebrow: "Connect & support",
    title: "Dzongkhag coordinator",
    description:
      "Support local coordinators and help connect volunteering efforts across schools and Organizations / Institutions in your Dzongkhag.",
    points: [
      "Support local coordinators",
      "Monitor participation across the district",
      "Bring together updates and reports",
    ],
    audience: "Coordination at Dzongkhag level",
  },
] as const

export function GetInvolvedSection() {
  return (
    <section
      id="join-yvia"
      aria-labelledby="join-yvia-title"
      className="relative isolate overflow-hidden bg-[#fff7ec] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <Image
        src={hillsArtwork}
        alt=""
        aria-hidden="true"
        sizes="100vw"
        className="pointer-events-none absolute inset-x-0 bottom-0 -z-10 h-auto w-full opacity-20"
      />
      <div className="mx-auto w-full max-w-7xl">
        <div className="max-w-3xl">
          <p className="mb-5 inline-flex rounded-full border border-[#eadbc9] bg-white/75 px-3 py-1 text-xs font-medium">
            Be part of the network
          </p>
          <h2
            id="join-yvia-title"
            className="text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
          >
            Find your place in <span className="whitespace-nowrap">Y-VIA.</span>
          </h2>
          <p className="mt-5 text-sm leading-7 text-[#625950] sm:text-base sm:leading-8">
            Contribute as a volunteer, guide young people in an organization /
            institution, or support the network across your Dzongkhag. Each role
            helps turn a shared commitment to service into action.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {roles.map((role) => (
            <article
              key={role.title}
              className="min-w-0 md:last:col-span-2 md:last:mx-auto md:last:w-[calc(50%-0.625rem)] lg:last:col-span-1 lg:last:w-auto"
            >
              <Card className="h-full gap-0 rounded-2xl border border-[#eadbc9] bg-white py-0 text-[#29231d] shadow-none ring-0">
                <CardHeader className="px-6 pt-6">
                  <p className="w-fit rounded-full border border-[#e9e3db] px-2.5 py-1 text-xs font-medium">
                    {role.eyebrow}
                  </p>
                  <h3 className="mt-4 text-2xl font-semibold">{role.title}</h3>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col px-6 pt-4 pb-6">
                  <p className="text-sm leading-7 text-[#625950] sm:text-base lg:min-h-24">
                    {role.description}
                  </p>
                  <ul className="mt-5 list-disc space-y-2 pl-5 text-sm leading-6">
                    {role.points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                  <p className="mt-auto pt-9 text-sm text-[#625950]">
                    {role.audience}
                  </p>
                </CardContent>
              </Card>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
