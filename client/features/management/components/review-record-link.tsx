import Link from "next/link"
import { EllipsisVertical } from "lucide-react"
import { Button } from "@/components/ui/button"

export function ReviewRecordLink({
  href,
  name,
}: {
  href: string
  name: string
}) {
  return (
    <Button
      variant="ghost"
      size="icon-sm"
      nativeButton={false}
      role="link"
      aria-label={`Review ${name}`}
      title="Open review"
      render={<Link href={href} />}
    >
      <EllipsisVertical />
    </Button>
  )
}
