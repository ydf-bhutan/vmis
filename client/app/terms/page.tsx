import { TermsOfService } from "@/features/legal/components/terms-of-service"
import { publicMetadata } from "@/lib/seo/metadata"

export const metadata = publicMetadata(
  "/terms",
  "Terms of Service | VMIS",
  "The rules for using VMIS and taking part in Y-VIA volunteering through it."
)

export default function TermsPage() {
  return <TermsOfService />
}
