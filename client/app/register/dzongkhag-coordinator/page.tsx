import { redirect } from "next/navigation"

export default function CoordinatorSignupRedirect() {
  redirect("/signup?application=dzongkhag")
}
