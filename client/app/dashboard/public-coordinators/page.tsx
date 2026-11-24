import { redirect } from "next/navigation"
import { publicCoordinatorDirectoryRoute } from "@/features/public-coordinators/lib/routes"

export default function Page() {
  redirect(publicCoordinatorDirectoryRoute)
}
