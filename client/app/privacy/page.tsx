import type { Metadata } from "next"

import { PrivacyPolicy } from "@/features/legal/components/privacy-policy"

export const metadata: Metadata = {
  title: "Privacy policy | Y-VIA",
  description:
    "What personal information VMIS collects, why, who can see it, and the choices you have.",
}

export default function PrivacyPage() {
  return <PrivacyPolicy />
}
