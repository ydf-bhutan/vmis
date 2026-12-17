import Image from "next/image"
import { siteImages } from "@/lib/site-images"

export function EventBannerBackground({
  imageUrl,
}: {
  imageUrl?: string | null
}) {
  if (imageUrl) {
    return (
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-cover bg-center"
        style={{ backgroundImage: `url("${imageUrl}")` }}
      />
    )
  }

  return (
    <div
      aria-hidden="true"
      className="absolute inset-0 overflow-hidden bg-[#fff6eb] dark:brightness-75"
    >
      <div className="absolute inset-0 bg-gradient-to-br from-[#fffaf4] via-[#ffedd9] to-[#fbd5ae]" />
      <div className="absolute -top-20 right-[12%] size-44 rounded-full border border-[#dc8f55]/20 sm:size-56" />
      <div className="absolute -top-14 right-[15%] size-32 rounded-full border border-[#dc8f55]/15 sm:size-44" />
      <div className="absolute inset-x-0 bottom-0 h-[85%]">
        <Image
          src={siteImages.backgrounds.eventBannerHills}
          alt=""
          fill
          sizes="(max-width: 768px) 100vw, 1200px"
          className="object-fill object-bottom opacity-85"
        />
      </div>
    </div>
  )
}
