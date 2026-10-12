import Link from "next/link"

import { Button } from "@/components/ui/button"

const links = [
  { label: "Our story", href: "#our-story" },
  { label: "Our purpose", href: "#our-purpose" },
  { label: "Our values", href: "#our-values" },
  { label: "Our work", href: "#our-work" },
  { label: "YDF & Y-VIA", href: "#ydf-and-yvia" },
  { label: "Get involved", href: "#get-involved" },
] as const

export function AboutSectionNav() {
  return (
    <nav
      aria-label="About page sections"
      className="border-y border-[#eadbc9] bg-[#fffdfa] px-4 sm:px-6 lg:px-8"
    >
      <div className="mx-auto flex max-w-7xl [scrollbar-width:none] gap-1 overflow-x-auto py-3 [&::-webkit-scrollbar]:hidden">
        {links.map((link) => (
          <Button
            key={link.href}
            variant="ghost"
            size="sm"
            nativeButton={false}
            render={<Link href={link.href} />}
            className="shrink-0 rounded-full text-[#50473d] hover:bg-[#fff1df] hover:text-primary-text"
          >
            {link.label}
          </Button>
        ))}
      </div>
    </nav>
  )
}
