import { redirect } from "next/navigation"
import { shortlistDetailBase } from "@/features/volunteer-shortlisting/lib/routes"
export default function Page() {
  redirect(`${shortlistDetailBase}/new`)
}
