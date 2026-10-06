import Image from "next/image"

import wavesArtwork from "@/assets/topographic-wave-frame.webp"

export function CoordinatorsHero() {
  return (
    <section
      aria-labelledby="coordinators-title"
      className="relative isolate -mt-20 overflow-hidden bg-[#fff7ec] px-5 pt-40 pb-16 text-[#29231d] sm:px-8 sm:pt-44 sm:pb-20"
    >
      <Image
        src={wavesArtwork}
        alt=""
        aria-hidden="true"
        fill
        sizes="100vw"
        className="pointer-events-none -z-10 object-cover opacity-20"
      />
      <div className="mx-auto max-w-7xl">
        <p className="mb-7 inline-flex rounded-full border border-[#eadbc9] bg-white/75 px-3 py-1 text-xs font-medium uppercase">
          Our coordinators
        </p>
        <h1
          id="coordinators-title"
          className="max-w-4xl text-4xl font-semibold tracking-tight sm:text-5xl lg:text-[3.5rem]"
        >
          Guiding young people.
          <br />
          <span className="text-primary-text">Inspiring community action.</span>
        </h1>
        <p className="mt-5 max-w-2xl text-base leading-8 text-[#50473d] sm:text-lg">
          Meet the coordinators who support young volunteers across Bhutan,
          bringing people together to serve their communities, develop their
          abilities, and put compassion into action.
        </p>
      </div>
    </section>
  )
}
