export type RegistrationOption = "volunteer" | "cluster" | "dzongkhag"

export const myCoordinatorApplicationsPath =
  "/dashboard/my-coordinator-applications"

export function myCoordinatorApplicationHref(applicationId: string) {
  return `${myCoordinatorApplicationsPath}/${encodeURIComponent(applicationId)}`
}

export const coordinatorApplicationPaths = {
  cluster: "/dashboard/my-coordinator-applications/cluster",
  dzongkhag: "/dashboard/my-coordinator-applications/dzongkhag",
} as const

export function registrationDestination(intent?: string) {
  return intent === "cluster" || intent === "dzongkhag"
    ? `/dashboard/profile?application=${intent}`
    : "/dashboard/profile"
}
