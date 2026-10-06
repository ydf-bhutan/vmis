import type { ReactNode } from "react"
import type { RegistrationFieldProps } from "@/features/registration/components/registration-field"
import type { CoordinatorDraft } from "@/features/registration/types/coordinator-application"

export type CoordinatorFieldOptions = Omit<
  RegistrationFieldProps<keyof CoordinatorDraft>,
  "name" | "label" | "value" | "error" | "onChange"
>
export type RenderCoordinatorField = (
  name: keyof CoordinatorDraft,
  label: string,
  options?: CoordinatorFieldOptions
) => ReactNode
