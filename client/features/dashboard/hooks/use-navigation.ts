"use client"

import { useQuery } from "@tanstack/react-query"
import { publicCoordinatorEligibility } from "@/features/public-coordinators/api/directory-api"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useRegistrationOptions } from "@/features/registration/hooks/use-registration-options"
import { useShowsServiceProgress } from "@/features/service-hours/hooks"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import {
  canReviewOrganizationRequests,
  catalogGroups,
  catalogHub,
  dashboardItem,
  navigationGroups,
  myOrganizationsItem,
  navigationItemVisible,
  personalItems,
  primaryItems,
  personalizeItem,
} from "../lib/navigation"

export function useNavigation() {
  const access = usePermissions()
  const user = useCurrentUser()
  const options = useRegistrationOptions()
  const permissions = new Set(access.isError ? [] : access.permissions)
  const membershipReview =
    options.data?.membership_requires_verification === true
  const roleCodes = new Set(access.isError ? [] : (user.data?.role_codes ?? []))
  const showsServiceProgress = useShowsServiceProgress()
  const eligibility = useQuery({
    queryKey: ["public-coordinators", "eligibility", user.data?.id],
    queryFn: ({ signal }) => publicCoordinatorEligibility(signal),
    enabled:
      !!user.data?.id &&
      (roleCodes.has("CLUSTER_COORDINATOR") ||
        roleCodes.has("DZONGKHAG_COORDINATOR")),
    retry: false,
    staleTime: 0,
  })
  const visible = (item: Parameters<typeof navigationItemVisible>[0]) =>
    (!item.publicCoordinatorOwner ||
      (eligibility.isEnabled && eligibility.data === true)) &&
    (item.href !== "/dashboard/volunteer-progress" || showsServiceProgress) &&
    // Administrators manage every Organization / Institution from the directory,
    // so their own page appears only when it has something in it.
    (item !== myOrganizationsItem ||
      !roleCodes.has("ADMIN") ||
      user.data?.has_own_organizations !== false) &&
    (!item.organizationReview ||
      canReviewOrganizationRequests(
        permissions,
        options.data?.area_can_review_organizations
      )) &&
    navigationItemVisible(item, permissions, membershipReview, roleCodes)
  const groups = navigationGroups
    .map((group) => ({
      ...group,
      items: group.items
        .filter(visible)
        .map((item) => personalizeItem(item, permissions)),
    }))
    .filter((group) => group.items.length > 0)
  const catalogs = catalogGroups
    .map((group) => ({ ...group, items: group.items.filter(visible) }))
    .filter((group) => group.items.length > 0)

  return {
    primary: primaryItems.filter(visible),
    groups,
    catalogs,
    accountId: access.isError ? undefined : user.data?.id,
    isLoading: access.isLoading,
    isError: access.isError,
    searchGroups: [
      {
        id: "personal",
        label: "Your Workspace",
        items: [dashboardItem, ...personalItems].filter(visible),
      },
      ...groups.filter((group) => group.id !== "catalogs"),
      {
        id: "catalogs",
        label: "Categories & Frameworks",
        items: [
          ...(visible(catalogHub) ? [catalogHub] : []),
          ...catalogs.flatMap((group) => group.items),
        ],
      },
    ].filter((group) => group.items.length > 0),
  }
}
