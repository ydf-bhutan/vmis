export type ProfileApplication = "cluster" | "dzongkhag"
export type ProfileView =
  | "overview"
  | "complete"
  | "organization"
  | "personal"
  | "bio"
  | "programme"
  | "identity"
  | "photo"
  | "participation"

export const profilePaths = {
  overview: "/dashboard/profile",
  complete: "/dashboard/profile/complete",
  organization: "/dashboard/profile/organization",
  personal: "/dashboard/profile/edit",
  bio: "/dashboard/profile/bio",
  programme: "/dashboard/profile/programme",
  identity: "/dashboard/profile/identity",
  photo: "/dashboard/profile/photo",
  participation: "/dashboard/profile/participation",
} as const

export function profileHref(
  view: ProfileView,
  application?: ProfileApplication
) {
  return profilePaths[view] + (application ? `?application=${application}` : "")
}
