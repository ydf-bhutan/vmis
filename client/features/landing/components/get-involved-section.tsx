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
      <div className="mx-auto w-full max-w-7xl">
        <div className="mx-auto max-w-3xl text-center">
          <p className="mb-4 text-sm font-medium text-[#765331]">
            Get involved
          </p>
          <h2
            id="join-yvia-title"
            className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-[2.75rem]"
          >
            Find your place in <span className="whitespace-nowrap">Y-VIA.</span>
          </h2>
          <p className="mx-auto mt-4 max-w-[65ch] text-sm leading-7 text-[#625950] sm:text-base">
            Contribute as a volunteer, guide young people in an organization /
            institution, or support the network across your Dzongkhag. Each role
            helps turn a shared commitment to service into action.
          </p>
        </div>

        <div className="mt-10 grid gap-x-10 md:grid-cols-2 lg:grid-cols-3">
          {roles.map((role) => (
            <article
              key={role.title}
              className="min-w-0 border-t border-[#d9c8b4] py-6 md:py-7"
            >
              <div className="flex h-full flex-col">
                <p className="text-sm font-medium text-[#765331]">
                  {role.eyebrow}
                </p>
                <h3 className="mt-2 text-2xl font-semibold">{role.title}</h3>
                <p className="mt-4 text-sm leading-7 text-[#625950] sm:text-base">
                  {role.description}
                </p>
                <ul className="mt-5 list-disc space-y-2 pl-5 text-sm leading-6">
                  {role.points.map((point) => (
                    <li key={point}>{point}</li>
                  ))}
                </ul>
                <p className="mt-auto pt-7 text-sm font-medium text-[#625950]">
                  {role.audience}
                </p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  )
}
