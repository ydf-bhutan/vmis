import Image from "next/image"
import Link from "next/link"
import { ArrowUpRight } from "lucide-react"

import { Button } from "@/components/ui/button"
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
    action: "Join as Volunteer",
    href: "/register",
  },
  {
    eyebrow: "Guide & encourage",
    title: "Cluster coordinator",
    description:
      "Help young people in your school, institution or community organization turn their ideas into meaningful action.",
    points: [
      "Guide youth-led initiatives",
      "Organize regular activities",
      "Connect your volunteers with YDF",
    ],
    audience: "For teachers, youth workers & professionals",
    action: "Apply as Cluster Coordinator",
    href: "/apply/cluster-coordinator",
  },
  {
    eyebrow: "Connect & support",
    title: "Dzongkhag coordinator",
    description:
      "Support local coordinators and help connect volunteering efforts across schools and organisations in your Dzongkhag.",
    points: [
      "Support local coordinators",
      "Monitor participation across the district",
      "Bring together updates and reports",
    ],
    audience: "Coordination at Dzongkhag level",
    action: "Apply as Dzongkhag Coordinator",
    href: "/apply/dzongkhag-coordinator",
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
            Contribute as a volunteer, guide young people in your organization
            or institution, or support the network across your Dzongkhag. Each
            role helps turn a shared commitment to service into action.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {roles.map((role, index) => (
            <article
              key={role.title}
              className="min-w-0 md:last:col-span-2 md:last:mx-auto md:last:w-[calc(50%-0.625rem)] lg:last:col-span-1 lg:last:w-auto"
            >
              <Card
                className={`h-full gap-0 rounded-2xl border py-0 shadow-none ${index === 0 ? "border-[#a9340c] bg-primary-button text-white" : "border-[#e7ddd2] bg-white text-[#29231d]"}`}
              >
                <CardHeader className="px-6 pt-6">
                  <p
                    className={`w-fit rounded-full border px-2.5 py-1 text-xs font-medium ${index === 0 ? "border-white/50" : "border-[#e9e3db]"}`}
                  >
                    {role.eyebrow}
                  </p>
                  <h3 className="mt-4 text-2xl font-semibold">{role.title}</h3>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col px-6 pt-4 pb-6">
                  <p
                    className={`text-sm leading-7 sm:text-base lg:min-h-24 ${index === 0 ? "text-white/90" : "text-[#625950]"}`}
                  >
                    {role.description}
                  </p>
                  <ul className="mt-5 list-disc space-y-2 pl-5 text-sm leading-6">
                    {role.points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                  <p
                    className={`mt-auto pt-9 text-sm ${index === 0 ? "text-white/90" : "text-[#625950]"}`}
                  >
                    {role.audience}
                  </p>
                  <Button
                    nativeButton={false}
                    render={<Link href={role.href} />}
                    variant="outline"
                    className="mt-4 h-auto min-h-9 w-full justify-between rounded-lg border-[#e8ddd1] bg-white px-3 text-left whitespace-normal text-[#29231d] hover:bg-[#fff7ec] hover:text-[#29231d] sm:w-fit"
                  >
                    {role.action} <ArrowUpRight aria-hidden="true" />
                  </Button>
                </CardContent>
              </Card>
            </article>
          ))}
        </div>
        <p className="mt-8 text-center text-sm">
          Not sure where to begin?{" "}
          <Link
            href="/resources"
            className="font-medium text-primary-text underline-offset-4 hover:underline"
          >
            Explore the Y-VIA guidance <span aria-hidden="true">→</span>
          </Link>
        </p>
      </div>
    </section>
  )
}
