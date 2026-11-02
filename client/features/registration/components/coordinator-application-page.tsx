import { AccountRegistrationForm } from "./account-registration-form"
import { GuestGate } from "@/features/auth/components/guest-gate"
import { RegistrationFormSkeleton } from "./registration-form-skeleton"
import { coordinatorApplicationPaths } from "../data/registration-paths"
import type { CoordinatorKind } from "@/features/registration/types/coordinator-application"

export function CoordinatorApplicationPage({
  kind,
}: {
  kind: CoordinatorKind
}) {
  return (
    <GuestGate
      authenticatedDestination={coordinatorApplicationPaths[kind]}
      pendingFallback={<RegistrationFormSkeleton />}
    >
      <AccountRegistrationForm key={kind} kind={kind} />
    </GuestGate>
  )
}
