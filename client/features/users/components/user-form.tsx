"use client"

import { useMemo, useState, type FormEvent } from "react"
import { z } from "zod"
import { toast } from "sonner"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, Save } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { saveDemoUser } from "@/features/users/lib/demo-user-storage"
import type { ManagedUser, ManagedUserInput } from "@/features/users/types/managed-user"

const emptyForm: ManagedUserInput = {
  fullName: "",
  cid: "",
  email: "",
  phone: "",
  dateOfBirth: "",
  gender: "",
  maritalStatus: "",
  qualification: "",
  country: "Bhutan",
  volunteerTerm: "",
  organization: "",
  dzongkhag: "",
  gewog: "",
  village: "",
  role: "",
}

const choices: Record<string, string[]> = {
  gender: ["Female", "Male", "Other"],
  maritalStatus: ["Single", "Married", "Divorced", "Widowed"],
  qualification: [
    "Primary School",
    "High School",
    "College Degree/Diploma",
    "Bachelor's Degree",
    "Master's Degree",
    "Other",
  ],
  country: ["Bhutan", "India", "Nepal", "Bangladesh", "Other"],
  volunteerTerm: ["6 Months", "1 Year", "2 Years", "3 Years"],
  organization: ["BYDF", "GCIT", "Other"],
  dzongkhag: [
    "Bumthang",
    "Chhukha",
    "Paro",
    "Punakha",
    "Sarpang",
    "Thimphu",
    "Wangdue Phodrang",
  ],
  gewog: ["Chang", "Dopshari", "Samtenling", "Thedtsho", "Toepisa"],
  village: ["Changzamtog", "Samtenthang", "Tareythang", "Thedtsho", "Toepisa"],
  role: [
    "Admin",
    "Cluster Coordinator",
    "Dzongkhag Coordinator",
    "School Coordinator",
    "Volunteer",
  ],
}

type FormErrors = Partial<Record<keyof ManagedUserInput, string>>
type Props = {
  user?: ManagedUser
  mode: "create" | "edit"
  showHeader?: boolean
  showActions?: boolean
  formId?: string
}

const userSchema = z.object({
  fullName: z.string().trim().min(1, "Full name is required."),
  cid: z.string().trim().refine((value) => !value || /^\d{11}$/.test(value), "CID must contain exactly 11 digits."),
  email: z.string().trim().min(1, "Email is required.").email("Enter a valid email address."),
  phone: z.string().trim().min(1, "Contact number is required.").regex(/^\+?[\d\s()-]{7,18}$/, "Enter a valid contact number."),
  dateOfBirth: z.string().min(1, "Date of birth is required.").refine((value) => {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
    if (!match) return false
    const [, yearText, monthText, dayText] = match
    const year = Number(yearText)
    const month = Number(monthText)
    const day = Number(dayText)
    const date = new Date(year, month - 1, day)
    if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return false
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    return date < today
  }, "Enter a valid date of birth in the past."),
  gender: z.string().min(1, "Gender is required."),
  maritalStatus: z.string().min(1, "Marital status is required."),
  qualification: z.string(),
  country: z.string().min(1, "Country is required."),
  volunteerTerm: z.string().min(1, "Volunteer term is required."),
  organization: z.string(),
  dzongkhag: z.string().min(1, "Dzongkhag is required."),
  gewog: z.string().min(1, "Gewog is required."),
  village: z.string().min(1, "Village is required."),
  role: z.string().min(1, "Assigned role is required."),
})

export function UserForm({
  user,
  mode,
  showHeader = true,
  showActions = true,
  formId,
}: Props) {
  const router = useRouter()
  const initial = useMemo<ManagedUserInput>(
    () =>
      user
        ? {
            fullName: user.fullName,
            cid: user.cid,
            email: user.email,
            phone: user.phone,
            dateOfBirth: user.dateOfBirth,
            gender: user.gender,
            maritalStatus: user.maritalStatus,
            qualification: user.qualification,
            country: user.country,
            volunteerTerm: user.volunteerTerm,
            organization: user.organization,
            dzongkhag: user.dzongkhag,
            gewog: user.gewog,
            village: user.village,
            role: user.role,
          }
        : emptyForm,
    [user]
  )
  const [values, setValues] = useState<ManagedUserInput>(initial)
  const [errors, setErrors] = useState<FormErrors>({})

  function update(key: keyof ManagedUserInput, value: string) {
    setValues((current) => ({ ...current, [key]: value }))
    setErrors((current) => ({ ...current, [key]: undefined }))
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const result = userSchema.safeParse(values)
    const nextErrors: FormErrors = {}
    if (!result.success) {
      for (const issue of result.error.issues) {
        const key = issue.path[0] as keyof ManagedUserInput | undefined
        if (key && !nextErrors[key]) nextErrors[key] = issue.message
      }
    }
    setErrors(nextErrors)
    if (!result.success) return

    saveDemoUser(result.data, user?.id)
    toast.success(mode === "create" ? "Demo invitation created successfully." : "User details saved in this browser.")
    if (mode === "create") router.push("/dashboard/users")
  }

  function textField(
    key: keyof ManagedUserInput,
    title: string,
    required = false,
    placeholder = ""
  ) {
    return (
      <div className="space-y-2" key={key}>
        <Label htmlFor={key}>
          {title}
          {required ? " *" : ""}
        </Label>
        <Input
          id={key}
          name={key}
          value={values[key]}
          onChange={(event) => update(key, event.target.value)}
          placeholder={placeholder}
          aria-invalid={Boolean(errors[key])}
          aria-describedby={errors[key] ? `${key}-error` : undefined}
          className="h-9 bg-card"
        />
        {errors[key] ? (
          <FieldError id={`${key}-error`}>{errors[key]}</FieldError>
        ) : null}
      </div>
    )
  }

  function selectField(
    key: keyof ManagedUserInput,
    title: string,
    required = false,
    placeholder = `Select ${title.toLowerCase()}`
  ) {
    return (
      <div className="space-y-2" key={key}>
        <Label htmlFor={key}>
          {title}
          {required ? " *" : ""}
        </Label>
        <Select
          name={key}
          value={values[key] || null}
          onValueChange={(value) => update(key, typeof value === "string" ? value : "")}
        >
          <SelectTrigger
            id={key}
            aria-invalid={Boolean(errors[key])}
            aria-describedby={errors[key] ? `${key}-error` : undefined}
          >
            <SelectValue placeholder={placeholder} />
          </SelectTrigger>
          <SelectContent searchable>
            {(choices[key] ?? []).map((choice) => (
              <SelectItem key={choice} value={choice}>
                {choice}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {errors[key] ? (
          <FieldError id={`${key}-error`}>{errors[key]}</FieldError>
        ) : null}
      </div>
    )
  }

  return (
    <div
      className={
        showHeader ? "mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10" : "w-full"
      }
    >
      {showHeader ? (
        <>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/users" />}
            className="mb-5 h-8 gap-2 bg-card"
          >
            <ArrowLeft className="size-4" /> Back
          </Button>
          <div className="mb-6">
            <h1 className="text-lg font-semibold">
              {mode === "create" ? "Add new user" : "Edit user details"}
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              {mode === "create"
                ? "Create a new account and assign a user role."
                : "Update the user's account information and role."}
            </p>
          </div>
        </>
      ) : null}

      <form id={formId} onSubmit={submit} noValidate>
        <div className="grid grid-cols-1 gap-x-5 gap-y-6 rounded-xl border border-border bg-card p-5 sm:grid-cols-2 sm:p-6 lg:grid-cols-12">
          <div className="lg:col-span-6">
            {textField("fullName", "Full name", true, "Full Name")}
          </div>
          <div className="lg:col-span-6">
            {textField("cid", "CID No.", false, "Enter your CID")}
          </div>
          <div className="lg:col-span-6">
            {textField("email", "Email", true, "example@bydf.org.bt")}
          </div>
          <div className="lg:col-span-6">
            {textField("phone", "Contact No", true, "+975 17xxxxxx / 16xxxxxx / 77xxxxxx")}
          </div>
          <div className="space-y-2 lg:col-span-3">
            <Label htmlFor="dateOfBirth">DOB *</Label>
            <Calendar
              id="dateOfBirth"
              value={values.dateOfBirth}
              onValueChange={(value) => update("dateOfBirth", value)}
              onManualError={(message) =>
                setErrors((current) => ({ ...current, dateOfBirth: message }))
              }
              disabled={(date) => {
                const today = new Date()
                today.setHours(0, 0, 0, 0)
                return date >= today
              }}
              aria-invalid={Boolean(errors.dateOfBirth)}
              aria-describedby={errors.dateOfBirth ? "dateOfBirth-error" : undefined}
            />
            {errors.dateOfBirth ? (
              <FieldError id="dateOfBirth-error">{errors.dateOfBirth}</FieldError>
            ) : null}
          </div>
          <div className="lg:col-span-3">
            {selectField("gender", "Gender", true, "Select your gender")}
          </div>
          <div className="lg:col-span-6">
            {selectField("maritalStatus", "Marital Status", true, "Select your marital status")}
          </div>
          <div className="lg:col-span-6">
            {selectField("qualification", "Qualification")}
          </div>
          <div className="lg:col-span-6">
            {selectField("country", "Country", true)}
          </div>
          <div className="lg:col-span-6">
            {selectField("volunteerTerm", "Volunteer Term", true)}
          </div>
          <div className="lg:col-span-6">
            {selectField("organization", "Organization")}
          </div>
          <div className="lg:col-span-6">
            {selectField("dzongkhag", "Dzongkhag", true, "Select a dzongkhag")}
          </div>
          <div className="lg:col-span-6">
            {selectField("gewog", "Gewog", true)}
          </div>
          <div className="lg:col-span-6">
            {selectField("village", "Village", true)}
          </div>
          <div className="lg:col-span-6">
            {selectField("role", "Assign role", true, "Assign a role")}
          </div>
        </div>
        {showActions ? (
          <div className="mt-5 flex flex-wrap justify-end gap-3">
            <Button
              type="button"
              variant="outline"
              nativeButton={false}
              render={<Link href="/dashboard/users" />}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              {mode === "create" ? "Send Invitation" : <><Save className="size-4" /> Save Changes</>}
            </Button>
          </div>
        ) : null}
      </form>
    </div>
  )
}
