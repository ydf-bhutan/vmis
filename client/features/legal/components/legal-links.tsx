import Link from "next/link"

import { cn } from "@/lib/utils"
import { legalLinks } from "../legal-details"

export function LegalLinks({
  className,
  linkClassName,
}: {
  className?: string
  linkClassName?: string
}) {
  return (
    <nav
      aria-label="Legal"
      className={cn("flex flex-wrap gap-x-5 gap-y-1 text-sm", className)}
    >
      {legalLinks.map(({ label, href }) => (
        <Link
          key={href}
          href={href}
          className={cn(
            "underline-offset-4 hover:underline focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
            linkClassName
          )}
        >
          {label}
        </Link>
      ))}
    </nav>
  )
}
