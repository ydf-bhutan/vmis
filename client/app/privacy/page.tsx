import { PrivacyPolicy } from "@/features/legal/components/privacy-policy"
import { publicMetadata } from "@/lib/seo/metadata"

export const metadata = publicMetadata(
  "/privacy",
  "Privacy Policy | VMIS",
  "What personal information VMIS collects, why, who can see it, and the choices you have."
)

export default function PrivacyPage() {
  return <PrivacyPolicy />
}
