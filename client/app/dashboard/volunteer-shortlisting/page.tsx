import { redirect } from "next/navigation"
import { shortlistListRoute } from "@/features/volunteer-shortlisting/lib/routes"
export default function Page() {
  redirect(shortlistListRoute)
}
