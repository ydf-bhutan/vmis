"use client"

import { useMemo, useState, type FormEvent, type ReactNode } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { z } from "zod"
import { toast } from "sonner"
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ArrowLeft, Save, UserRoundPlus } from "lucide-react"

import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import { Calendar } from "@/components/ui/calendar"
import { FieldError } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import {
  createManagedUser,
  getAssignableRoles,
  toApiUserInput,
  updateManagedUser,
} from "@/features/users/api/users-api"
import { userQueryKeys } from "@/features/users/api/query-keys"
import type {
  ManagedUser,
  ManagedUserInput,
  UpdateApiUserInput,
} from "@/features/users/types/managed-user"
import { publicCatalog } from "@/features/registration/api/registration-api"
import type {
  DirectoryItem,
  Organization,
} from "@/features/registration/types/api"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { CountrySelect } from "@/features/locations/components/selectors/country-select"
import {
  useCountryHierarchy,
  useCountryOptions,
  useLocationChildren,
  useRootLocations,
} from "@/features/locations/hooks/use-public-locations"
import type { LocationSummary } from "@/features/locations/types"

const KEEP_ROLES = "__KEEP_CURRENT_ROLES__"

const emptyForm: ManagedUserInput = {
  fullName: "",
  cid: "",
  email: "",
  phone: "",
  dateOfBirth: "",
  gender: "",
  maritalStatus: "",
  qualification: "",
  country: "",
  volunteerTerm: "",
  organization: "",
  dzongkhag: "",
  gewog: "",
  chiwog: "",
  role: "",
  reasonForJoining: "",
}

const choices: Record<string, string[]> = {
  gender: ["Female", "Male", "Other", "Prefer Not To Say"],
  maritalStatus: [
    "Single",
    "Married",
    "Divorced",
    "Widowed",
    "Separated",
    "Prefer Not To Say",
  ],
}

type FormErrors = Partial<Record<keyof ManagedUserInput, string>>
type Props = {
  user?: ManagedUser
  mode: "create" | "edit"
  showHeader?: boolean
  showActions?: boolean
  formId?: string
  statusControl?: ReactNode
}

const userSchema = z.object({
  fullName: z
    .string()
    .trim()
    .min(1, "Full name is required.")
    .max(200, "Full name must be 200 characters or fewer."),
  cid: z
    .string()
    .trim()
    .refine(
      (value) => !value || /^\d{11}$/.test(value),
      "CID must contain exactly 11 digits."
    ),
  email: z
    .string()
    .trim()
    .min(1, "Email is required.")
    .email("Enter a valid email address."),
  phone: z
    .string()
    .trim()
    .min(1, "Contact number is required.")
    .regex(/^\+?[\d\s()-]{7,18}$/, "Enter a valid contact number."),
  dateOfBirth: z
    .string()
    .min(1, "Date of birth is required.")
    .refine((value) => {
      const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value)
      if (!match) return false
      const [, yearText, monthText, dayText] = match
      const year = Number(yearText)
      const month = Number(monthText)
      const day = Number(dayText)
      const date = new Date(year, month - 1, day)
      if (
        date.getFullYear() !== year ||
        date.getMonth() !== month - 1 ||
        date.getDate() !== day
      )
        return false
      const today = new Date()
      today.setHours(0, 0, 0, 0)
      return date < today
    }, "Enter a valid date of birth in the past."),
  gender: z.string().min(1, "Gender is required."),
  maritalStatus: z.string().min(1, "Marital status is required."),
  qualification: z.string(),
  country: z.string().trim().min(1, "Country is required."),
  volunteerTerm: z.string().trim().min(1, "Volunteer term is required."),
  organization: z.string().trim(),
  dzongkhag: z.string().trim().min(1, "Dzongkhag is required."),
  gewog: z.string().trim().min(1, "Gewog is required."),
  chiwog: z.string().trim(),
  role: z.string().min(1, "Assigned role is required."),
  reasonForJoining: z.string(),
})

export function UserForm({
  user,
  mode,
  showHeader = true,
  showActions = true,
  formId,
  statusControl,
}: Props) {
  const router = useRouter()
  const queryClient = useQueryClient()
  const currentUser = useCurrentUser()
  const rolesQuery = useQuery({
    queryKey: ["assignable-roles", currentUser.data?.id],
    queryFn: getAssignableRoles,
    enabled: Boolean(currentUser.data?.id),
  })
  const volunteerTermsQuery = useQuery({
    queryKey: ["public", "volunteer-terms"],
    queryFn: ({ signal }) =>
      publicCatalog<DirectoryItem>("/public/volunteer-terms", signal),
  })
  const countriesQuery = useCountryOptions()
  const qualificationsQuery = useQuery({
    queryKey: ["public", "qualifications"],
    queryFn: async ({ signal }) => ({
      data: await publicCatalog<DirectoryItem>(
        "/public/qualifications",
        signal
      ),
    }),
  })
  const organizationsQuery = useQuery({
    queryKey: ["public", "organizations"],
    queryFn: async ({ signal }) => ({
      data: await publicCatalog<Organization>("/organizations", signal),
    }),
  })
  const [selectedCountryId, setSelectedCountryId] = useState("")
  const [selectedLocationPath, setSelectedLocationPath] = useState<
    LocationSummary[]
  >([])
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
            chiwog: user.chiwog,
            role: KEEP_ROLES,
            reasonForJoining: user.reasonForJoining,
          }
        : emptyForm,
    [user]
  )
  const [values, setValues] = useState<ManagedUserInput>(initial)
  const [errors, setErrors] = useState<FormErrors>({})
  const countryId =
    selectedCountryId ||
    countriesQuery.data?.find((country) => country.name === values.country)
      ?.id ||
    ""
  const locationHierarchyQuery = useCountryHierarchy(countryId)
  const locationTypes = locationHierarchyQuery.data?.types ?? []
  const dzongkhagType = locationTypes.find((type) => type.code === "DZONGKHAG")
  const gewogType = locationTypes.find((type) => type.code === "GEWOG")
  const chiwogType = locationTypes.find((type) => type.code === "CHIWOG")
  const rootLocationsQuery = useRootLocations(
    countryId,
    { page: 1, page_size: 100 },
    Boolean(countryId)
  )
  const selectedDzongkhag = selectedLocationPath.find(
    (location) => location.location_type_id === dzongkhagType?.id
  )
  const selectedGewog = selectedLocationPath.find(
    (location) => location.location_type_id === gewogType?.id
  )
  const selectedChiwog = selectedLocationPath.find(
    (location) => location.location_type_id === chiwogType?.id
  )
  const gewogsQuery = useLocationChildren(
    countryId,
    selectedDzongkhag?.id ?? "",
    { location_type_code: "GEWOG", page: 1, page_size: 100 },
    Boolean(selectedDzongkhag)
  )
  const chiwogsQuery = useLocationChildren(
    countryId,
    selectedGewog?.id ?? "",
    { location_type_code: "CHIWOG", page: 1, page_size: 100 },
    Boolean(selectedGewog)
  )
  const createMutation = useMutation({
    mutationFn: createManagedUser,
    onSuccess: async (createdUser) => {
      toast.success(`Invitation created for ${createdUser.email}.`)
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
      router.push("/dashboard/users")
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not create the user invitation."
      ),
  })
  const updateMutation = useMutation({
    mutationFn: (payload: UpdateApiUserInput) =>
      updateManagedUser(user!.id, payload),
    onSuccess: async () => {
      toast.success("User details updated.")
      await queryClient.invalidateQueries({ queryKey: userQueryKeys.all })
      router.refresh()
    },
    onError: (error) =>
      toast.error(
        error instanceof Error
          ? error.message
          : "Could not update user details."
      ),
  })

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
    const role = rolesQuery.data?.find(
      (item) => item.is_active && item.name === result.data.role
    )
    const keepRoles = mode === "edit" && result.data.role === KEEP_ROLES
    if (!role && !keepRoles) {
      setErrors((current) => ({
        ...current,
        role: "Select a role available from the API.",
      }))
      return
    }
    const payload = toApiUserInput({
      email: result.data.email.trim(),
      full_name: result.data.fullName.trim(),
      cid: result.data.cid.trim() || null,
      date_of_birth: result.data.dateOfBirth,
      gender: result.data.gender,
      marital_status: result.data.maritalStatus,
      phone: result.data.phone.trim() || null,
      qualification: result.data.qualification.trim() || null,
      country: selectedCountryId
        ? (countriesQuery.data?.find(
            (country) => country.id === selectedCountryId
          )?.name ?? result.data.country)
        : result.data.country,
      volunteer_term: result.data.volunteerTerm,
      organization: result.data.organization || null,
      dzongkhag: selectedLocationPath.length
        ? (selectedLocationPath[0]?.name ?? "")
        : result.data.dzongkhag,
      gewog: selectedLocationPath.length
        ? (selectedLocationPath[1]?.name ?? "")
        : result.data.gewog,
      chiwog: selectedLocationPath.length
        ? (selectedLocationPath[2]?.name ?? "")
        : result.data.chiwog,
      role_id: keepRoles ? null : role!.id,
    })
    if (mode === "create") createMutation.mutate({ ...payload, role_id: role!.id })
    else updateMutation.mutate(payload)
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
          className="bg-card"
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
          items={key === "role" ? [...(mode === "edit" ? [{ value: KEEP_ROLES, label: "Keep current roles" }] : []), ...(rolesQuery.data ?? []).filter((item) => item.is_active).map((item) => ({ value: item.name, label: item.name }))] : undefined}
          disabled={
            (key === "role" && rolesQuery.isPending) ||
            (key === "volunteerTerm" && volunteerTermsQuery.isPending)
          }
          value={values[key] || null}
          onValueChange={(value) =>
            update(key, typeof value === "string" ? value : "")
          }
        >
          <SelectTrigger
            id={key}
            className="w-full bg-card"
            aria-invalid={Boolean(errors[key])}
            aria-describedby={errors[key] ? `${key}-error` : undefined}
          >
            <SelectValue
              placeholder={
                key === "role" && rolesQuery.isPending
                  ? "Loading roles…"
                  : key === "volunteerTerm" && volunteerTermsQuery.isPending
                    ? "Loading volunteer terms…"
                    : placeholder
              }
            />
          </SelectTrigger>
          <SelectContent searchable>
            {key === "role" && mode === "edit" && <SelectItem value={KEEP_ROLES}>Keep current roles</SelectItem>}
            {(key === "role"
              ? (rolesQuery.data
                  ?.filter((item) => item.is_active)
                  .map((item) => item.name) ?? [])
              : key === "volunteerTerm"
                ? (volunteerTermsQuery.data?.map((term) => term.name) ?? [])
                : (choices[key] ?? [])
            ).map((choice) => (
              <SelectItem key={choice} value={choice}>
                {choice}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {errors[key] ? (
          <FieldError id={`${key}-error`}>{errors[key]}</FieldError>
        ) : null}
        {key === "role" && mode === "edit" && <p className="text-xs text-muted-foreground">Current roles: {user?.role}. Keep them for profile edits; choosing another role replaces the selection.</p>}
        {key === "role" && rolesQuery.isError ? (
          <p role="alert" className="text-xs text-destructive">
            Could not load roles from the API.
          </p>
        ) : null}
        {key === "volunteerTerm" && volunteerTermsQuery.isError ? (
          <div
            role="alert"
            className="flex items-center gap-2 text-xs text-destructive"
          >
            <span>Could not load volunteer terms from the API.</span>
            <Button
              type="button"
              variant="link"
              size="sm"
              onClick={() => void volunteerTermsQuery.refetch()}
              className="h-auto p-0 text-xs"
            >
              Retry
            </Button>
          </div>
        ) : null}
      </div>
    )
  }

  return (
    <div
      className={
        showHeader
          ? "mx-auto w-full max-w-[1050px] p-5 sm:p-7 lg:p-10"
          : "w-full"
      }
    >
      {showHeader ? (
        <>
          <Button
            variant="outline"
            nativeButton={false}
            render={<Link href="/dashboard/users" />}
            className="mb-5 gap-2 bg-card"
          >
            <ArrowLeft className="size-4" /> Back
          </Button>
          <div className="mb-6">
            <PageTitle icon={UserRoundPlus}>
              {mode === "create" ? "Add new user" : "Edit user details"}
            </PageTitle>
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
            {textField(
              "phone",
              "Contact No",
              true,
              "+975 17xxxxxx / 16xxxxxx / 77xxxxxx"
            )}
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
              aria-describedby={
                errors.dateOfBirth ? "dateOfBirth-error" : undefined
              }
            />
            {errors.dateOfBirth ? (
              <FieldError id="dateOfBirth-error">
                {errors.dateOfBirth}
              </FieldError>
            ) : null}
          </div>
          <div className="lg:col-span-3">
            {selectField("gender", "Gender", true, "Select your gender")}
          </div>
          <div className="lg:col-span-6">
            {selectField(
              "maritalStatus",
              "Marital Status",
              true,
              "Select your marital status"
            )}
          </div>
          <div className="space-y-2 lg:col-span-6">
            <Label htmlFor="qualification">Qualification</Label>
            <Select
              value={values.qualification || null}
              onValueChange={(value) => update("qualification", value ?? "")}
            >
              <SelectTrigger
                id="qualification"
                className="w-full bg-card"
                aria-invalid={Boolean(errors.qualification)}
              >
                <SelectValue
                  placeholder={
                    qualificationsQuery.isPending
                      ? "Loading qualifications…"
                      : "Select qualification"
                  }
                />
              </SelectTrigger>
              <SelectContent searchable>
                {values.qualification &&
                !(qualificationsQuery.data?.data ?? []).some(
                  (item) => item.name === values.qualification
                ) ? (
                  <SelectItem value={values.qualification}>
                    {values.qualification}
                  </SelectItem>
                ) : null}
                {(qualificationsQuery.data?.data ?? []).map((item) => (
                  <SelectItem key={item.id} value={item.name}>
                    {item.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {errors.qualification ? (
              <FieldError>{errors.qualification}</FieldError>
            ) : null}
            {qualificationsQuery.isError ? (
              <p role="alert" className="text-xs text-destructive">
                Could not load qualifications from the API.
              </p>
            ) : null}
          </div>
          <div className="lg:col-span-6">
            <CountrySelect
              label="Country"
              required
              value={countryId}
              onValueChange={(id) => {
                const country = countriesQuery.data?.find(
                  (item) => item.id === id
                )
                setSelectedCountryId(id)
                setSelectedLocationPath([])
                update("country", country?.name ?? "")
                update("dzongkhag", "")
                update("gewog", "")
                update("chiwog", "")
              }}
            />
            {errors.country ? <FieldError>{errors.country}</FieldError> : null}
          </div>
          <div className="lg:col-span-6">
            {selectField(
              "volunteerTerm",
              "Volunteer Term",
              true,
              "Select volunteer term"
            )}
          </div>
          <div className="space-y-2 lg:col-span-6">
            <Label htmlFor="organization">Organization</Label>
            <Select
              value={values.organization || "none"}
              onValueChange={(value) =>
                update("organization", value === "none" ? "" : (value ?? ""))
              }
            >
              <SelectTrigger id="organization" className="w-full bg-card">
                <SelectValue
                  placeholder={
                    organizationsQuery.isPending
                      ? "Loading organizations…"
                      : "Select organization (optional)"
                  }
                />
              </SelectTrigger>
              <SelectContent searchable>
                <SelectItem value="none">No organization</SelectItem>
                {[
                  ...(values.organization &&
                  !(organizationsQuery.data?.data ?? []).some(
                    (item) => item.name === values.organization
                  )
                    ? [
                        {
                          id: `current-${values.organization}`,
                          name: values.organization,
                        },
                      ]
                    : []),
                  ...(organizationsQuery.data?.data ?? []),
                ].map((item) => (
                  <SelectItem key={item.id} value={item.name}>
                    {item.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {organizationsQuery.isError ? (
              <p role="alert" className="text-xs text-destructive">
                Could not load organizations from the API.
              </p>
            ) : null}
          </div>
          <div className="space-y-2 lg:col-span-6">
            <Label htmlFor="dzongkhag">Dzongkhag *</Label>
            <Select
              value={selectedDzongkhag?.id ?? (values.dzongkhag || null)}
              items={[
                ...(values.dzongkhag && !selectedDzongkhag
                  ? [{ value: values.dzongkhag, label: values.dzongkhag }]
                  : []),
                ...(rootLocationsQuery.data?.data ?? [])
                  .filter(
                    (location) =>
                      !dzongkhagType ||
                      location.location_type_id === dzongkhagType.id
                  )
                  .map((location) => ({
                    value: location.id,
                    label: location.name,
                  })),
              ]}
              disabled={
                rootLocationsQuery.isPending || rootLocationsQuery.isError
              }
              onValueChange={(id) => {
                const row = rootLocationsQuery.data?.data.find(
                  (location) => location.id === id
                )
                setSelectedLocationPath(row ? [row] : [])
                update("dzongkhag", row?.name ?? "")
                update("gewog", "")
                update("chiwog", "")
              }}
            >
              <SelectTrigger
                id="dzongkhag"
                className="w-full bg-card"
                aria-invalid={Boolean(errors.dzongkhag)}
              >
                <SelectValue placeholder="Select Dzongkhag" />
              </SelectTrigger>
              <SelectContent searchable>
                {values.dzongkhag && !selectedDzongkhag ? (
                  <SelectItem value={values.dzongkhag}>
                    {values.dzongkhag}
                  </SelectItem>
                ) : null}
                {(rootLocationsQuery.data?.data ?? [])
                  .filter(
                    (location) =>
                      !dzongkhagType ||
                      location.location_type_id === dzongkhagType.id
                  )
                  .map((location) => (
                    <SelectItem key={location.id} value={location.id}>
                      {location.name}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
            {errors.dzongkhag ? (
              <FieldError>{errors.dzongkhag}</FieldError>
            ) : null}
          </div>
          {(selectedDzongkhag || values.gewog) && (
            <div className="space-y-2 lg:col-span-6">
              <Label htmlFor="gewog">Gewog *</Label>
              <Select
                value={selectedGewog?.id ?? (values.gewog || null)}
                items={[
                  ...(values.gewog && !selectedGewog
                    ? [{ value: values.gewog, label: values.gewog }]
                    : []),
                  ...(gewogsQuery.data?.data ?? []).map((location) => ({
                    value: location.id,
                    label: location.name,
                  })),
                ]}
                disabled={
                  !selectedDzongkhag ||
                  gewogsQuery.isPending ||
                  gewogsQuery.isError
                }
                onValueChange={(id) => {
                  const row = gewogsQuery.data?.data.find(
                    (location) => location.id === id
                  )
                  setSelectedLocationPath(
                    selectedDzongkhag
                      ? row
                        ? [selectedDzongkhag, row]
                        : [selectedDzongkhag]
                      : []
                  )
                  update("gewog", row?.name ?? "")
                  update("chiwog", "")
                }}
              >
                <SelectTrigger
                  id="gewog"
                  className="w-full bg-card"
                  aria-invalid={Boolean(errors.gewog)}
                >
                  <SelectValue placeholder="Select Gewog" />
                </SelectTrigger>
                <SelectContent searchable>
                  {values.gewog && !selectedGewog ? (
                    <SelectItem value={values.gewog}>{values.gewog}</SelectItem>
                  ) : null}
                  {(gewogsQuery.data?.data ?? []).map((location) => (
                    <SelectItem key={location.id} value={location.id}>
                      {location.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {errors.gewog ? <FieldError>{errors.gewog}</FieldError> : null}
            </div>
          )}
          {(selectedGewog || values.chiwog) && (
            <div className="space-y-2 lg:col-span-6">
              <Label htmlFor="chiwog">Chiwog</Label>
              <Select
                value={selectedChiwog?.id ?? (values.chiwog || null)}
                items={[
                  ...(values.chiwog && !selectedChiwog
                    ? [{ value: values.chiwog, label: values.chiwog }]
                    : []),
                  ...(chiwogsQuery.data?.data ?? []).map((location) => ({
                    value: location.id,
                    label: location.name,
                  })),
                ]}
                disabled={
                  !selectedGewog ||
                  chiwogsQuery.isPending ||
                  chiwogsQuery.isError
                }
                onValueChange={(id) => {
                  const row = chiwogsQuery.data?.data.find(
                    (location) => location.id === id
                  )
                  setSelectedLocationPath(
                    selectedGewog
                      ? row
                        ? [selectedDzongkhag!, selectedGewog, row]
                        : [selectedDzongkhag!, selectedGewog]
                      : []
                  )
                  update("chiwog", row?.name ?? "")
                }}
              >
                <SelectTrigger id="chiwog" className="w-full bg-card">
                  <SelectValue placeholder="Select Chiwog (optional)" />
                </SelectTrigger>
                <SelectContent searchable>
                  {values.chiwog && !selectedChiwog ? (
                    <SelectItem value={values.chiwog}>
                      {values.chiwog}
                    </SelectItem>
                  ) : null}
                  {(chiwogsQuery.data?.data ?? []).map((location) => (
                    <SelectItem key={location.id} value={location.id}>
                      {location.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}
          <div className="lg:col-span-6">
            {selectField("role", "Assign role", true, "Assign a role")}
          </div>
          {mode === "edit" ? (
            <>
              <div className="space-y-2 lg:col-span-6">
                <Label htmlFor="activationSent">Activation link sent</Label>
                <Input
                  id="activationSent"
                  value={user?.activationSent ?? "Not available"}
                  disabled
                  className="bg-card"
                />
              </div>
              <div className="space-y-2 lg:col-span-6">
                <Label htmlFor="lastLogin">Last login</Label>
                <Input
                  id="lastLogin"
                  value={user?.lastLogin ?? "Not available"}
                  disabled
                  className="bg-card"
                />
              </div>
              {statusControl ? (
                <div className="lg:col-span-12">{statusControl}</div>
              ) : null}
            </>
          ) : null}
          {mode === "edit" ? (
            <div className="space-y-2 lg:col-span-12">
              <Label htmlFor="reasonForJoining">Reason for Joining Y-VIA</Label>
              <Textarea
                id="reasonForJoining"
                value={
                  user?.apiStatus
                    ? user.reasonForJoining || "No reason provided"
                    : values.reasonForJoining
                }
                disabled={Boolean(user?.apiStatus)}
                onChange={(event) =>
                  update("reasonForJoining", event.target.value)
                }
                rows={4}
                className="bg-card"
              />
            </div>
          ) : null}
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
              loading={createMutation.isPending || updateMutation.isPending}
              disabled={createMutation.isPending || updateMutation.isPending}
              className="gap-2 bg-primary-button text-primary-button-foreground hover:bg-primary-button-hover"
            >
              {mode === "create" ? (
                "Send Invitation"
              ) : (
                <>
                  <Save className="size-4" /> Save Changes
                </>
              )}
            </Button>
          </div>
        ) : null}
      </form>
    </div>
  )
}
