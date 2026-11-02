import Link from "next/link"
import { ArrowUpRight, CheckCircle2 } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

const paths = [
  {
    audience: "For young people aged 8–24",
    title: "Join as a volunteer.",
    description:
      "Take part in community service and teamwork, contribute ideas to youth-led initiatives, and grow through practical experience.",
    points: [
      "Join regular activities",
      "Respect and support others",
      "Share ideas and take initiative",
    ],
    action: "Join as Volunteer",
    href: "/register/volunteer",
  },
  {
    audience: "For teachers, youth workers & professionals",
    title: "Support as a coordinator.",
    description:
      "Guide young people, facilitate monthly meetings and engagement and connect volunteers with YDF and the wider Y-VIA network.",
    points: [
      "Guide youth-led action",
      "Volunteer for at least one year",
      "Submit reports and safeguard youth",
    ],
    action: "Apply as Coordinator",
    href: "/register/cluster-coordinator",
  },
] as const

export function AboutJoinSection() {
  return (
    <section
      id="get-involved"
      aria-labelledby="about-join-title"
      className="scroll-mt-28 bg-[#fafaf9] px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
          Be part of Y-VIA
        </p>
        <h2
          id="about-join-title"
          className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
        >
          A place to contribute.
          <br />
          Support to help you grow.
        </h2>
        <p className="mt-5 max-w-3xl text-sm leading-7 text-[#625950] sm:text-base">
          Young volunteers and dedicated coordinators each have a role in
          building an active, supportive network.
        </p>

        <div className="mt-10 grid gap-5 lg:grid-cols-2">
          {paths.map((path) => (
            <Card
              key={path.title}
              className="rounded-2xl border border-[#e8e0d6] bg-white shadow-none ring-0"
            >
              <CardContent className="flex h-full flex-col p-6 sm:p-8">
                <Badge variant="outline" className="h-auto whitespace-normal">
                  {path.audience}
                </Badge>
                <h3 className="mt-5 text-2xl font-semibold">{path.title}</h3>
                <p className="mt-4 text-sm leading-7 text-[#625950] sm:text-base">
                  {path.description}
                </p>
                <ul className="mt-6 space-y-3 text-sm">
                  {path.points.map((point) => (
                    <li key={point} className="flex items-start gap-2.5">
                      <CheckCircle2
                        aria-hidden="true"
                        className="mt-0.5 size-4 shrink-0 text-primary-text"
                      />
                      <span>{point}</span>
                    </li>
                  ))}
                </ul>
                <Button
                  nativeButton={false}
                  render={<Link href={path.href} />}
                  className="mt-8 w-full sm:w-fit"
                >
                  {path.action} <ArrowUpRight aria-hidden="true" />
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="mt-8 rounded-2xl border border-[#eadbc9] bg-[#fff7ec] p-5 sm:p-7">
          <h3 className="font-semibold">The coordinator application process</h3>
          <p className="mt-2 text-sm leading-7 text-[#625950]">
            Interested coordinators apply through a Letter of Interest.
            Applications are verified by the head of the school, institute or
            organisation, and YDF issues a Letter of Appointment or Endorsement
            as official recognition.
          </p>
        </div>
      </div>
    </section>
  )
}
