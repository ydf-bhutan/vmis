const statistics = [
  { value: "1999", label: "Founded" },
  { value: "19", label: "Dzongkhags" },
  { value: "1", label: "GMC" },
  { value: "9,000+", label: "Youth volunteers" },
  { value: "67", label: "Schools linked" },
  { value: "619+", label: "Social entrepreneurs" },
] as const

export function StorySection() {
  return (
    <section
      id="our-story"
      aria-labelledby="our-story-title"
      className="scroll-mt-28 bg-white px-4 py-16 text-[#29231d] sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto w-full max-w-7xl">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-20">
          <div>
            <p className="text-xs font-semibold tracking-[0.18em] text-primary-text uppercase">
              Our story
            </p>
            <h2
              id="our-story-title"
              className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl lg:text-5xl"
            >
              From 30 members to a network across Bhutan.
            </h2>
          </div>
          <div className="space-y-5 text-sm leading-7 text-[#50473d] sm:text-base sm:leading-8">
            <p>
              Young Volunteers in Action began in 2003 with 30 members and a
              commitment to volunteerism and youth leadership. Since then, the
              network has grown across schools and communities, connecting young
              people through service and shared responsibility.
            </p>
            <p>
              Through Y-VIA, young people take part in community activities,
              raise awareness of issues that affect others, and develop the
              confidence and skills to lead. Coordinators guide this
              participation and connect local initiatives with YDF.
            </p>
          </div>
        </div>

        <dl className="mt-12 grid grid-cols-2 gap-x-5 gap-y-8 border-t border-[#eadbc9] pt-8 sm:grid-cols-3 lg:grid-cols-6">
          {statistics.map((item) => (
            <div key={item.label}>
              <dd className="text-2xl font-semibold text-primary-text tabular-nums sm:text-3xl">
                {item.value}
              </dd>
              <dt className="mt-1 text-xs leading-5 text-[#625950] sm:text-sm">
                {item.label}
              </dt>
            </div>
          ))}
        </dl>
      </div>
    </section>
  )
}
