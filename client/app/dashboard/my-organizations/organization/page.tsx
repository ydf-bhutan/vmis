import {
  ProfileRoute,
  type ProfileSearchParams,
} from "@/features/portfolios/components/profile-route"

export default function Page({
  searchParams,
}: {
  searchParams: ProfileSearchParams
}) {
  return <ProfileRoute view="organization" searchParams={searchParams} />
}
