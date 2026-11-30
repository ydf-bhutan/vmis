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
      className="bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-sm font-medium text-primary-text">
            Be part of Y-VIA
          </p>
          <h2
            id="why-join-section-title"
            className="mt-4 text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Why join Young Volunteers In Action?
          </h2>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-7 text-[#625950] sm:text-base">
            Discover the opportunities to serve, learn and take part in your
            community.
          </p>
        </div>
        <div className="mt-10 grid gap-x-10 md:grid-cols-2">
          {items.map((item) => (
            <article
              key={item.title}
              className="min-w-0 border-t border-[#eadbc9] py-5"
            >
              <h3 className="text-xl font-semibold">{item.title}</h3>
              <p className="mt-3 text-sm leading-7 text-[#625950]">
                {item.description}
              </p>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
