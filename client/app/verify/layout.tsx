import type { Metadata } from "next"
import type { ReactNode } from "react"

import { Footer } from "@/components/footer"

export const metadata: Metadata = {
  title: "Check a certificate | Y-VIA",
  description:
    "Confirm that a Young Volunteers In Action certificate is genuine and has not been revoked.",
  robots: { index: false, follow: false },
}

export default function VerifyLayout({ children }: { children: ReactNode }) {
  return (
    <>
      {children}
      <Footer />
    </>
  )
}
