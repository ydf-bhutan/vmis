import Link from "next/link"
import { UserRound } from "lucide-react"
import { Button } from "@/components/ui/button"

export function ManageAccountLink({ userId }: { userId: string }) {
  return (
    <Button
      variant="outline"
      nativeButton={false}
      role="link"
      render={<Link href={`/dashboard/users/${encodeURIComponent(userId)}`} />}
    >
      <UserRound /> Manage account
    </Button>
  )
}
