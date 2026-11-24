import { redirect } from "next/navigation"

export default function CoordinatorSignupRedirect() {
  redirect("/register?application=dzongkhag")
}
