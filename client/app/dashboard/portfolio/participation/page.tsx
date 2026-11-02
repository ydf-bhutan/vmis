import { redirect } from "next/navigation"
import { profileHref } from "@/features/portfolios/lib/profile-paths"
import type { ProfileSearchParams } from "@/features/portfolios/components/profile-route"
export default async function Page({
  searchParams,
}: {
  searchParams: ProfileSearchParams
}) {
  const { application } = await searchParams
  redirect(
    profileHref(
      "participation",
      application === "cluster" || application === "dzongkhag"
        ? application
        : undefined
    )
  )
}
