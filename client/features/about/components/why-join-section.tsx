import { Card, CardContent } from "@/components/ui/card"

const items = [
  {
    title: "Proven Platform",
    description:
      "Be part of a credible, experienced and scalable youth network with a track record in leadership and community impact.",
  },
  {
    title: "Lead & Serve",
    description:
      "Build practical leadership skills while driving civic engagement and grassroots development.",
  },
  {
    title: "Create Real Change",
    description:
      "Contribute as an active agent of change in shaping communities and national development.",
  },
  {
    title: "Values-Driven",
    description:
      "Engage in initiatives aligned with Gross National Happiness (GNH) and the Sustainable Development Goals (SDGs).",
  },
  {
    title: "Shape Democracy",
    description:
      "Strengthen your role in promoting accountable governance and informed citizenship.",
  },
] as const

export function WhyJoinSection() {
  return (
    <section
      aria-labelledby="why-join-section-title"
      className="bg-white px-4 py-12 text-[#29231d] sm:px-6 sm:py-16 lg:px-8"
    >
      <div className="mx-auto w-full max-w-7xl">
        <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
          Be part of Y-VIA
        </p>
        <h2
          id="why-join-section-title"
          className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl"
        >
          Why join Young Volunteers In Action?
        </h2>
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {items.map((item) => (
            <Card
              key={item.title}
              className="min-w-0 rounded-2xl border border-[#eadbc9] bg-[#fffdfa] shadow-none ring-0"
            >
              <CardContent className="p-6 sm:p-8">
                <h3 className="text-xl font-semibold">{item.title}</h3>
                <p className="mt-3 text-sm leading-7 text-[#625950]">
                  {item.description}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </section>
  )
}
