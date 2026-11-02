import { FieldGroup } from "@/components/ui/field"
import type { RenderCoordinatorField } from "./coordinator-fields"

export function CoordinatorAccount({
  field,
}: {
  field: (
    name: keyof import("../types/registration").PersonalDraft,
    label: string,
    options?: Parameters<RenderCoordinatorField>[2]
  ) => ReturnType<RenderCoordinatorField>
}) {
  return (
    <FieldGroup>
      {field("firstName", "First name", {
        required: true,
        autoComplete: "given-name",
        maxLength: 100,
      })}
      {field("middleName", "Middle name", {
        autoComplete: "additional-name",
        maxLength: 100,
      })}
      {field("lastName", "Last name", {
        autoComplete: "family-name",
        maxLength: 100,
      })}
      {field("email", "Email address", {
        required: true,
        type: "email",
        placeholder: "example@gmail.com",
        autoComplete: "email",
      })}
      {field("password", "Password", {
        required: true,
        type: "password",
        autoComplete: "new-password",
        description:
          "Use at least 12 characters. A memorable passphrase works well.",
      })}
      {field("confirmPassword", "Confirm password", {
        required: true,
        type: "password",
        autoComplete: "new-password",
      })}
    </FieldGroup>
  )
}
