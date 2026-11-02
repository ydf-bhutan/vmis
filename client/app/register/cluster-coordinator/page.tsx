import type { Metadata } from "next"
import { CoordinatorApplicationPage } from "@/features/registration/components/coordinator-application-page"

export const metadata: Metadata = {
  title: "Apply as Cluster Coordinator | Y-VIA",
  description:
    "Apply to guide young volunteers in your school or organization / institution through Y-VIA.",
  robots: { index: false, follow: true },
}

export default function ClusterCoordinatorPage() {
  return <CoordinatorApplicationPage kind="cluster" />
}
