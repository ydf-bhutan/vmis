import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { InviteUserForm } from "@/features/users/components/invite-user-form"

export function UserCreatePage() {
  return (
    <PermissionGate permissions={["users.create", "roles.assign"]}>
      <InviteUserForm />
    </PermissionGate>
  )
}
