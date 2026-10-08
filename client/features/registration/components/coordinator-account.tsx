import { FieldGroup } from "@/components/ui/field"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import type { RenderCoordinatorField } from "@/features/registration/components/coordinator-fields"
import type { AccountMode } from "@/features/registration/types/coordinator-application"

type CoordinatorAccountProps = {
  mode: AccountMode
  onModeChange: (mode: AccountMode) => void
  field: RenderCoordinatorField
}

export function CoordinatorAccount({
  mode,
  onModeChange,
  field,
}: CoordinatorAccountProps) {
  return (
    <Tabs
      value={mode}
      onValueChange={(value) => {
        if (value === "new" || value === "existing") onModeChange(value)
      }}
      className="gap-5"
    >
      <TabsList className="w-full">
        <TabsTrigger value="new">I’m new to VMIS</TabsTrigger>
        <TabsTrigger value="existing">I have an account</TabsTrigger>
      </TabsList>
      <TabsContent value="new">
        <FieldGroup>
          <p className="text-sm leading-6 text-muted-foreground">
            Create a basic account and continue directly to your coordinator
            application.
          </p>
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
          {field("username", "Username", {
            required: true,
            autoComplete: "username",
            maxLength: 100,
            description:
              "Use 3?100 letters, numbers, dots, underscores or hyphens.",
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
      </TabsContent>
      <TabsContent value="existing">
        <FieldGroup>
          <p className="text-sm leading-6 text-muted-foreground">
            Continue with the account you already use. Existing volunteers can
            apply for a coordinator role using the same account.
          </p>
          {field("email", "Email address", {
            required: true,
            type: "email",
            placeholder: "Your VMIS email",
            autoComplete: "username",
          })}
          {field("password", "Password", {
            required: true,
            type: "password",
            autoComplete: "current-password",
          })}
        </FieldGroup>
      </TabsContent>
    </Tabs>
  )
}
