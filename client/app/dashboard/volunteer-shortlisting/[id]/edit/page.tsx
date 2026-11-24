import { redirect } from "next/navigation"
import { shortlistDetailBase } from "@/features/volunteer-shortlisting/lib/routes"
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>
}) {
  const { id } = await params
  redirect(`${shortlistDetailBase}/${encodeURIComponent(id)}/edit`)
}
