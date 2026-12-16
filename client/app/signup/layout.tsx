import type { ReactNode } from "react"
import { RegistrationPageLayout } from "@/features/registration/components/registration-page-layout"

export default function RegistrationLayout({
  children,
}: {
  children: ReactNode
}) {
  return <RegistrationPageLayout>{children}</RegistrationPageLayout>
}
