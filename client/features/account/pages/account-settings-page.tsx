"use client"

import { type ReactNode } from "react"
import { usePathname, useRouter } from "next/navigation"
import {
  Building2,
  Mail,
  Phone,
  MapPin,
  UserRound,
  HeartHandshake,
  Pencil,
  ShieldCheck,
  Settings2,
  Camera,
  type LucideIcon,
} from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { UserAvatar } from "@/features/users/components/user-avatar"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import { userDisplayName } from "@/features/users/lib/user-identity"
import {
  managementError,
  workflowLabel,
} from "@/features/management/lib/workflow"
import { useAccountSettings } from "../hooks/use-account"
import { ProfileEditForm } from "../components/profile-edit-form"
import { SecurityPanel, accountDate } from "../components/security-panel"
import { VolunteerTermEditor } from "../components/volunteer-term-editor"
import { AvatarEditor } from "../components/avatar-editor"
import type { AccountSettings } from "../types/account"

function InformationCard({
  title,
  icon: Icon,
  fields,
  action,
}: {
  title: string
  icon: LucideIcon
  fields: [string, ReactNode][]
  action?: ReactNode
}) {
  return (
    <Card className="h-full border border-border py-6 shadow-none ring-0">
      <CardHeader className="flex items-center justify-between gap-3 px-5 sm:px-6">
        <CardTitle className="flex items-center gap-2.5 font-semibold">
          <Icon className="size-5 shrink-0 text-muted-foreground" />
          <h2>{title}</h2>
        </CardTitle>
        {action}
      </CardHeader>
      <CardContent className="px-5 sm:px-6">
        <dl className="space-y-4">
          {fields.map(([label, value]) => (
            <div
              key={label}
              className="grid gap-1 sm:grid-cols-[minmax(0,0.8fr)_minmax(0,1fr)] sm:gap-4"
            >
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="min-w-0 text-sm [overflow-wrap:anywhere]">
                {value || (
                  <span className="text-muted-foreground">Not provided</span>
                )}
              </dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  )
}

function profileLabel(value: string | null | undefined) {
  if (!value) return null
  const label = workflowLabel(value)
  return label.charAt(0).toUpperCase() + label.slice(1)
}

function ProfileOverview({
  data,
  onEdit,
}: {
  data: AccountSettings
  onEdit: () => void
}) {
  const router = useRouter()
  const name = userDisplayName(data.account)
  const profile = data.profile
  const volunteer = data.account.permissions.includes(
    "volunteers.profile.read_own"
  )
  const organization = data.membership?.organization_name
  const locationFields: [string, ReactNode][] = [
    ["Country", data.country?.name],
  ]
  if (data.country?.iso2 === "BT") {
    for (const [code, label] of [
      ["DZONGKHAG", "Dzongkhag"],
      ["GEWOG", "Gewog"],
      ["CHIWOG", "Chiwog"],
    ])
      locationFields.push([
        label,
        data.location_path.find((node) => node.type_code === code)?.name,
      ])
  } else {
    for (const node of data.location_path)
      locationFields.push([node.type_name, node.name])
  }
  locationFields.push(["Permanent address", profile?.address_text])
  return (
    <div className="space-y-5">
      <Card className="border border-border py-6 shadow-none ring-0">
        <CardContent className="flex flex-col gap-5 px-5 sm:flex-row sm:items-center sm:px-6">
          <div className="flex shrink-0 flex-col items-start gap-2 sm:items-center">
            <UserAvatar
              user={data.account}
              className="size-20"
              fallbackClassName="bg-primary/10 text-2xl font-semibold text-primary"
            />
            {data.account.permissions.includes("profile.update") &&
              data.account.permissions.includes("files.upload") && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => router.push("/dashboard/settings/avatar")}
                >
                  <Camera className="size-4" />
                  Change photo
                </Button>
              )}
          </div>
          <div className="min-w-0 flex-1 space-y-3">
            <div className="flex flex-wrap items-center gap-3">
              <h2 className="text-xl font-semibold [overflow-wrap:anywhere]">
                {name}
              </h2>
              <div className="flex flex-wrap gap-2">
                {data.roles.map((role) => (
                  <Badge
                    key={role.id}
                    variant="outline"
                    className="max-w-full font-normal [overflow-wrap:anywhere] whitespace-normal"
                  >
                    {role.name}
                  </Badge>
                ))}
              </div>
            </div>
            {organization && (
              <p className="flex items-start gap-2 text-sm">
                <Building2 className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                <span className="[overflow-wrap:anywhere]">{organization}</span>
                {data.membership?.status === "PENDING" && (
                  <Badge variant="secondary" className="shrink-0 font-normal">
                    Pending verification
                  </Badge>
                )}
              </p>
            )}
            <div className="flex flex-col gap-2 text-sm sm:flex-row sm:flex-wrap sm:gap-x-5">
              <span className="flex min-w-0 items-start gap-2">
                <Mail className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
                <span className="[overflow-wrap:anywhere]">
                  {data.account.email}
                </span>
              </span>
              {profile?.phone && (
                <span className="flex items-center gap-2">
                  <Phone className="size-4 text-muted-foreground" />
                  {profile.phone}
                </span>
              )}
            </div>
          </div>
          <Button
            variant="outline"
            className="self-start sm:self-center"
            onClick={onEdit}
            disabled={
              !data.account.permissions.includes("profile.update") ||
              !data.account.permissions.includes("profile.read")
            }
          >
            <Pencil className="size-4" />
            Edit profile
          </Button>
        </CardContent>
      </Card>
      {!data.account.permissions.includes("profile.read") && (
        <p className="rounded-lg border border-border bg-card p-4 text-sm text-muted-foreground">
          Your account does not have permission to view detailed profile
          information.
        </p>
      )}
      {!profile && data.account.permissions.includes("profile.read") && (
        <p className="rounded-lg border border-border bg-card p-4 text-sm text-muted-foreground">
          Complete your profile to add your personal, contact, and location
          information.
        </p>
      )}
      <div className="grid items-stretch gap-5 md:grid-cols-2">
        <InformationCard
          title="Personal information"
          icon={UserRound}
          fields={[
            ["Full name", name],
            [
              "Date of birth",
              profile?.date_of_birth
                ? accountDate(profile.date_of_birth)
                : null,
            ],
            ["Gender", profileLabel(profile?.gender)],
            ["Marital status", profileLabel(profile?.marital_status)],
            ["Highest qualification", profile?.qualification],
          ]}
        />
        <InformationCard
          title="Contact information"
          icon={Phone}
          fields={[
            ["Email", data.account.email],
            ["Contact number", profile?.phone],
            [
              "Email verification",
              data.email_verified_at ? (
                <Badge
                  variant="outline"
                  className="border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950 dark:text-emerald-300"
                >
                  Verified
                </Badge>
              ) : (
                "Not verified"
              ),
            ],
          ]}
        />
        {volunteer ? (
          <InformationCard
            title="Volunteer information"
            icon={HeartHandshake}
            action={
              profile && (
                <Button
                  variant="ghost"
                  size="icon-sm"
                  aria-label="Edit volunteer preferences"
                  onClick={() => router.push("/dashboard/settings/volunteer")}
                >
                  <Pencil className="size-4" />
                </Button>
              )
            }
            fields={[
              ["Volunteer term", data.volunteer_profile?.volunteer_term],
              ["Organization", organization],
              [
                "Membership status",
                data.membership
                  ? workflowLabel(data.membership.status)
                  : "No current membership",
              ],
              ["Skills", data.volunteer_profile?.skills.join(", ")],
              ["Interests", data.volunteer_profile?.interests.join(", ")],
            ]}
          />
        ) : (
          <InformationCard
            title="Account information"
            icon={Settings2}
            fields={[
              ["Username", data.account.username],
              [
                "Roles",
                data.roles.map((role) => role.name).join(", ") ||
                  "No role assigned",
              ],
              ["Joined", accountDate(data.created_at)],
              ["Account status", workflowLabel(data.account.status)],
            ]}
          />
        )}
        <InformationCard
          title="Location information"
          icon={MapPin}
          fields={locationFields}
        />
      </div>
    </div>
  )
}

export function AccountSettingsPage() {
  const router = useRouter()
  const pathname = usePathname()
  const tab = pathname.endsWith("/security") ? "security" : "profile"
  const query = useAccountSettings()
  const editing = pathname.endsWith("/edit")
  const preferences = pathname.endsWith("/volunteer")
  const photo = pathname.endsWith("/avatar")
  if (editing || preferences || photo) {
    const close = () => router.push("/dashboard/settings")
    const allowed =
      query.data &&
      (photo
        ? query.data.account.permissions.includes("profile.update") &&
          query.data.account.permissions.includes("files.upload")
        : query.data.account.permissions.includes("profile.read") &&
          (editing
            ? query.data.account.permissions.includes("profile.update")
            : query.data.account.permissions.includes(
                "volunteers.profile.read_own"
              ) &&
              query.data.account.permissions.includes(
                "volunteers.profile.update_own"
              ) &&
              Boolean(query.data.profile)))
    return (
      <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
        {query.isPending ? (
          <Skeleton
            className="h-96 w-full"
            aria-label="Loading profile editor"
          />
        ) : query.isError ? (
          <div role="alert" className="space-y-4">
            <PageTitle>Your profile could not be loaded</PageTitle>
            <p>{managementError(query.error)}</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
            <Button variant="ghost" onClick={close}>
              Back to settings
            </Button>
          </div>
        ) : allowed && query.data ? (
          photo ? (
            <AvatarEditor
              key={query.data.account.id}
              data={query.data}
              onClose={close}
            />
          ) : editing ? (
            <ProfileEditForm data={query.data} onClose={close} />
          ) : (
            <VolunteerTermEditor
              profile={query.data.volunteer_profile}
              onClose={close}
            />
          )
        ) : (
          <div className="space-y-4">
            <PageTitle>Profile editing unavailable</PageTitle>
            <p className="text-muted-foreground">
              Your account does not have access to this editor.
            </p>
            <Button variant="outline" onClick={close}>
              Back to settings
            </Button>
          </div>
        )}
      </main>
    )
  }
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <PageTitle icon={Settings2}>Account Settings</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage your profile, personal information, and account security.
        </p>
      </div>
      <Tabs
        value={tab}
        onValueChange={(value) =>
          router.replace(
            value === "security"
              ? "/dashboard/settings/security"
              : "/dashboard/settings",
            { scroll: false }
          )
        }
        className="gap-6"
      >
        <TabsList aria-label="Account settings">
          <TabsTrigger value="profile">
            <UserRound className="size-4" />
            Profile
          </TabsTrigger>
          <TabsTrigger value="security">
            <ShieldCheck className="size-4" />
            Security
          </TabsTrigger>
        </TabsList>
        <TabsContent value="profile">
          {query.isPending ? (
            <div
              role="status"
              aria-label="Loading your profile"
              className="space-y-5"
            >
              <Skeleton className="h-36 w-full rounded-xl" />
              <div className="grid gap-5 md:grid-cols-2">
                {[1, 2, 3, 4].map((value) => (
                  <Skeleton key={value} className="h-60 rounded-xl" />
                ))}
              </div>
            </div>
          ) : query.isError ? (
            <div
              role="alert"
              className="rounded-xl border border-border bg-card p-6"
            >
              <h2 className="font-semibold">
                Your profile could not be loaded
              </h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {managementError(query.error)}
              </p>
              <Button
                variant="outline"
                className="mt-4"
                onClick={() => void query.refetch()}
              >
                Try again
              </Button>
            </div>
          ) : (
            query.data && (
              <ProfileOverview
                data={query.data}
                onEdit={() => router.push("/dashboard/settings/edit")}
              />
            )
          )}
        </TabsContent>
        <TabsContent value="security">
          {query.isError && (
            <p role="alert" className="mb-4 text-sm text-destructive">
              Account details could not be loaded.{" "}
              <Button variant="link" onClick={() => void query.refetch()}>
                Retry
              </Button>
            </p>
          )}
          <SecurityPanel data={query.data} loading={query.isPending} />
        </TabsContent>
      </Tabs>
    </main>
  )
}
