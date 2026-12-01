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

export const registrationPaths = {
  volunteer: "/register/volunteer",
  cluster: "/register/cluster-coordinator",
  dzongkhag: "/register/dzongkhag-coordinator",
} as const

export const registrationOptions = [
  {
    kind: "volunteer",
    label: "Volunteer registration",
    shortLabel: "Volunteer",
    desktopLabel: "Volunteer registration",
    href: registrationPaths.volunteer,
  },
  {
    kind: "cluster",
    label: "Cluster coordinator",
    shortLabel: "Cluster",
    desktopLabel: "Cluster coordinator",
    href: registrationPaths.cluster,
  },
  {
    kind: "dzongkhag",
    label: "Dzongkhag coordinator",
    shortLabel: "Dzongkhag",
    desktopLabel: "Dzongkhag coordinator",
    href: registrationPaths.dzongkhag,
  },
] as const

export function registrationOptionForPath(
  pathname: string
): RegistrationOption {
  return (
    registrationOptions.find(
      (option) => option.href === pathname.replace(/\/+$/, "")
    )?.kind ?? "volunteer"
  )
}
