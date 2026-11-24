import { redirect } from "next/navigation"
import { publicCoordinatorProfileBase } from "@/features/public-coordinators/lib/routes"

export default async function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>
  searchParams: Promise<{ preview?: string }>
}) {
  const [{ id }, query] = await Promise.all([params, searchParams])
  const suffix = query.preview === "1" ? "?preview=1" : ""
  redirect(`${publicCoordinatorProfileBase}/${encodeURIComponent(id)}${suffix}`)
}
