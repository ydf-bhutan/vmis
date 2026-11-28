import { MembershipReviewPage } from "@/features/organization-memberships/pages/membership-review-page"

export default async function Page({
  params,
}: {
  params: Promise<{ membershipId: string }>
}) {
  const { membershipId } = await params
  return <MembershipReviewPage id={membershipId} />
}
