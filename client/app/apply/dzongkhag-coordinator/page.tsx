import type { Metadata } from "next"
import { CoordinatorApplicationPage } from "@/features/registration/components/coordinator-application-page"

export const metadata: Metadata = {
  title: "Apply as Dzongkhag Coordinator | Y-VIA",
  description:
    "Apply to connect local coordinators and support youth participation across your Dzongkhag.",
  robots: { index: false, follow: true },
}

export default function DzongkhagCoordinatorPage() {
  return <CoordinatorApplicationPage kind="dzongkhag" />
}
