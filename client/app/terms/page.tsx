import type { Metadata } from "next"

import { TermsOfService } from "@/features/legal/components/terms-of-service"

export const metadata: Metadata = {
  title: "Terms of service | Y-VIA",
  description:
    "The rules for using VMIS and taking part in Y-VIA volunteering through it.",
}

export default function TermsPage() {
  return <TermsOfService />
}
