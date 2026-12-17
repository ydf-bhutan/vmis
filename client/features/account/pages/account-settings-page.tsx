"use client"
import Link from "next/link"
import { usePathname, useRouter } from "next/navigation"
import { AtSign, Palette, Settings2, ShieldCheck } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import { managementError } from "@/features/management/lib/workflow"
import { AppearanceSettings } from "@/features/appearance/components/appearance-settings"
import { useAccountSettings } from "../hooks/use-account"
import { ProfileEditForm } from "../components/profile-edit-form"
import { AuthenticatorSettings } from "../components/authenticator-settings"
import { SecurityPanel } from "../components/security-panel"
export function AccountSettingsPage() {
  const router = useRouter(),
    pathname = usePathname(),
    query = useAccountSettings()
  const close = () => router.push("/dashboard/settings")
  const tab = pathname.endsWith("/security")
    ? "security"
    : pathname.endsWith("/appearance")
      ? "appearance"
      : "account"
  const data = query.data
  return (
    <main
      className={`mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8 ${pathname.endsWith("/edit") ? "max-w-[900px]" : "max-w-[1050px]"}`}
    >
      {pathname.endsWith("/edit") ? null : (
        <header className="mb-6 flex max-w-[1050px] flex-wrap items-start justify-between gap-4">
          <div>
            <PageTitle icon={Settings2}>Account settings</PageTitle>
            <p className="mt-1 text-sm text-muted-foreground">
              Manage your sign-in details, security and appearance.
            </p>
          </div>
          {data?.account.permissions.includes("profile.read") && (
            <Button
              variant="outline"
              nativeButton={false}
              role="link"
              render={<Link href="/dashboard/profile" />}
            >
              My profile
            </Button>
          )}
        </header>
      )}
      {query.isPending ? (
        <Skeleton
          className="h-72 w-full"
          aria-label="Loading account settings"
        />
      ) : query.isError ? (
        <div role="alert" className="space-y-4">
          <p>{managementError(query.error)}</p>
          <Button variant="outline" onClick={() => void query.refetch()}>
            Try again
          </Button>
        </div>
      ) : (
        data && (
          <div className="max-w-[1050px]">
            {pathname.endsWith("/edit") ? (
              <div className="max-w-[900px]">
                <ProfileEditForm data={data} onClose={close} />
              </div>
            ) : (
              <Tabs
                value={tab}
                onValueChange={(value) =>
                  router.replace(
                    value === "account"
                      ? "/dashboard/settings"
                      : `/dashboard/settings/${value}`,
                    { scroll: false }
                  )
                }
                className="gap-6"
              >
                <TabsList aria-label="Account settings">
                  <TabsTrigger value="account">
                    <AtSign />
                    Sign-in details
                  </TabsTrigger>
                  <TabsTrigger value="security">
                    <ShieldCheck />
                    Security
                  </TabsTrigger>
                  <TabsTrigger value="appearance">
                    <Palette />
                    Appearance
                  </TabsTrigger>
                </TabsList>
                <TabsContent value="account">
                  <Card>
                    <CardHeader>
                      <CardTitle>
                        <h2>Sign-in details</h2>
                      </CardTitle>
                      <CardDescription>
                        Your account identifiers and verification status.
                      </CardDescription>
                      {data.account.permissions.includes("profile.update") && (
                        <CardAction>
                          <Button
                            variant="ghost"
                            size="sm"
                            nativeButton={false}
                            role="link"
                            render={<Link href="/dashboard/settings/edit" />}
                          >
                            Change username
                          </Button>
                        </CardAction>
                      )}
                    </CardHeader>
                    <CardContent className="space-y-6">
                      <dl className="grid gap-5 sm:grid-cols-2">
                        {Object.entries({
                          "Email address": data.account.email,
                          Username: data.account.username,
                          "Email verification": data.email_verified_at
                            ? "Verified"
                            : "Awaiting verification",
                          "Account status":
                            data.account.status.charAt(0) +
                            data.account.status.slice(1).toLowerCase(),
                        }).map(([label, value]) => (
                          <div key={label} className="min-w-0">
                            <dt className="text-sm text-muted-foreground">
                              {label}
                            </dt>
                            <dd className="mt-1 text-sm [overflow-wrap:anywhere]">
                              {value}
                            </dd>
                          </div>
                        ))}
                      </dl>
                      <p className="text-sm leading-6 text-muted-foreground">
                        Contact an administrator if you need to change your
                        sign-in email address.
                      </p>
                    </CardContent>
                  </Card>
                </TabsContent>
                <TabsContent value="security" className="space-y-6">
                  {tab === "security" && <AuthenticatorSettings />}
                  <SecurityPanel data={data} />
                </TabsContent>
                <TabsContent value="appearance">
                  <AppearanceSettings />
                </TabsContent>
              </Tabs>
            )}
          </div>
        )
      )}
    </main>
  )
}
