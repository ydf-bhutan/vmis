export const shortlistPermissions = [
  "volunteers.read_all",
  "volunteers.read_scoped",
] as const

export const shortlistListRoute = "/dashboard/volunteers?tab=shortlists"
export const shortlistDetailBase = "/dashboard/volunteers/shortlists"

export type ShortlistKind = "volunteer" | "coordinator"

export const coordinatorShortlistListRoute =
  "/dashboard/coordinators?tab=shortlists"

export function shortlistWorkspace(kind: ShortlistKind) {
  return kind === "coordinator"
    ? {
        detailBase: "/dashboard/coordinators/shortlists",
        listRoute: coordinatorShortlistListRoute,
        permissions: ["coordinators.assignments.read"] as const,
        people: "coordinators",
        person: "coordinator",
      }
    : {
        detailBase: shortlistDetailBase,
        listRoute: shortlistListRoute,
        permissions: shortlistPermissions,
        people: "volunteers",
        person: "volunteer",
      }
}
