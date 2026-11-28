const items = [
  "Community Service",
  "Peer Help",
  "Advocacy Campaigns",
  "Networking",
  "Capacity Building",
  "Care & Support for all sentient beings",
  "Promotion of culture (Flora & Fauna)",
  "Raise Fund",
] as const

export function ActionAreasSection() {
  return (
    <section
      aria-labelledby="action-areas-section-title"
      className="bg-[#fff7ec] px-4 py-12 text-[#29231d] sm:px-6 sm:py-16 lg:px-8"
    >
      <div className="mx-auto w-full max-w-7xl">
        <h2
          id="action-areas-section-title"
          className="text-3xl font-semibold sm:text-4xl"
        >
          Focus areas
        </h2>
        <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {items.map((item) => (
            <li
              key={item}
              className="min-w-0 rounded-xl border border-[#eadbc9] bg-white p-5 text-base leading-7"
            >
              {item}
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}
