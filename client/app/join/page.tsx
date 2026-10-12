import type { Metadata } from "next"
import Link from "next/link"
import { ArrowUpRight, Building2, HeartHandshake, MapPin } from "lucide-react"
import { Footer } from "@/components/footer"
import { InnerPageHero } from "@/components/inner-page-hero"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader } from "@/components/ui/card"

export const metadata: Metadata = {
  title: "Find your place in Y-VIA",
  description:
    "Join as a volunteer or apply to support young people as a Cluster or Dzongkhag Coordinator.",
}

const paths = [
  {
    title: "Volunteer",
    icon: HeartHandshake,
    eyebrow: "Participate & grow",
    description:
      "Bring your ideas and energy to community activities. Learn through service and grow alongside other young people.",
    audience: "For young people aged 8–24",
    action: "Join as Volunteer",
    href: "/register",
    points: [
      "Take part in community activities",
      "Build teamwork and leadership skills",
      "Contribute to your community",
    ],
  },
  {
    title: "Cluster coordinator",
    icon: Building2,
    eyebrow: "Guide & encourage",
    description:
      "Guide volunteers in your school, institution or organization. Apply using your existing account or create a basic account to begin.",
    audience: "For teachers, youth workers & professionals",
    action: "Apply as Cluster Coordinator",
    href: "/apply/cluster-coordinator",
    points: [
      "Select your organization",
      "Request to add a missing organization",
      "Apply for YDF review and approval",
    ],
  },
  {
    title: "Dzongkhag coordinator",
    icon: MapPin,
    eyebrow: "Connect & support",
    description:
      "Help local coordinators work together and support youth participation across your Dzongkhag.",
    audience: "Coordination at Dzongkhag level",
    action: "Apply as Dzongkhag Coordinator",
    href: "/apply/dzongkhag-coordinator",
    points: [
      "Select an existing Dzongkhag",
      "Share your experience and motivation",
      "Apply for YDF review and approval",
    ],
  },
] as const

export default function JoinPage() {
  return (
    <>
      <main>
        <InnerPageHero
          id="join-title"
          eyebrow="Find your place in Y-VIA"
          title="How would you like"
          accent="to get involved?"
          description="Join as a volunteer or apply to coordinate activities in your organization or across a Dzongkhag."
        />
        <section
          aria-label="Ways to join Y-VIA"
          className="bg-card px-5 py-12 sm:px-8 sm:py-16"
        >
          <div className="mx-auto grid max-w-7xl gap-5 md:grid-cols-2 lg:grid-cols-3">
            {paths.map((path) => (
              <Card
                key={path.href}
                className="min-w-0 gap-0 rounded-2xl border py-0 shadow-none md:last:col-span-2 lg:last:col-span-1"
              >
                <CardHeader className="px-6 pt-6">
                  <path.icon
                    className="mb-4 size-7 text-primary-text"
                    aria-hidden="true"
                  />
                  <p className="text-xs font-medium text-muted-foreground">
                    {path.eyebrow}
                  </p>
                  <h2 className="mt-2 text-2xl font-semibold">{path.title}</h2>
                </CardHeader>
                <CardContent className="flex flex-1 flex-col px-6 pt-4 pb-6">
                  <p className="text-sm leading-7 text-muted-foreground">
                    {path.description}
                  </p>
                  <ul className="mt-5 list-disc space-y-2 pl-5 text-sm leading-6">
                    {path.points.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                  <p className="mt-auto pt-7 text-xs leading-6 text-muted-foreground">
                    {path.audience}
                  </p>
                  <Button
                    nativeButton={false}
                    render={<Link href={path.href} />}
                    className="mt-4 h-auto min-h-11 w-full justify-between gap-2 px-4 py-2 text-left whitespace-normal"
                  >
                    {path.action}
                    <ArrowUpRight aria-hidden="true" />
                  </Button>
                </CardContent>
              </Card>
            ))}
          </div>
          <p className="mx-auto mt-8 max-w-2xl text-center text-sm leading-7 text-muted-foreground">
            Coordinators apply using one VMIS account. An approved application
            adds a role and an organization or Dzongkhag assignment to that
            account.
          </p>
        </section>
      </main>
      <Footer />
    </>
  )
}
