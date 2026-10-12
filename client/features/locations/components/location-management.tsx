"use client"
import { useTransition } from "react"
import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { MapPinned } from "lucide-react"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useAdminCountryOptions } from "@/features/locations/hooks/use-admin-locations"
import {
  Choice,
  QueryState,
} from "@/features/locations/components/management-controls"
import { CountriesTab } from "@/features/locations/components/countries-tab"
import { LocationTypesTab } from "@/features/locations/components/location-types-tab"
import { ParentRulesTab } from "@/features/locations/components/parent-rules-tab"
import { LocationsTab } from "@/features/locations/components/locations-tab"

const tabs = [
  { value: "locations", label: "Locations" },
  { value: "countries", label: "Countries" },
  { value: "types", label: "Location Types" },
  { value: "rules", label: "Parent Rules" },
]
function Management() {
  const [navigating, startNavigation] = useTransition()
  const access = usePermissions(),
    query = useAdminCountryOptions(access.can("locations.read_inactive")),
    params = useSearchParams(),
    router = useRouter(),
    pathname = usePathname()
  const countries = query.data ?? [],
    requested = params.get("country"),
    country =
      countries.find((row) => row.id === requested) ??
      countries.find((row) => row.iso2 === "BT" && row.is_active) ??
      countries.find(
        (row) => row.structured_locations_enabled && row.is_active
      ) ??
      countries[0]
  const tab = tabs.some((item) => item.value === params.get("tab"))
    ? params.get("tab")!
    : "locations"
  function navigate(value: string, kind: "tab" | "country") {
    const next = new URLSearchParams(params.toString())
    next.set(kind, value)
    if (kind === "country") {
      next.delete("search")
      next.delete("type")
      next.delete("page")
    }
    if (!next.has("country") && country) next.set("country", country.id)
    startNavigation(() =>
      router.replace(`${pathname}?${next}`, { scroll: false })
    )
  }
  const countryControl = (
    <Choice
      label="Country"
      value={country?.id ?? ""}
      disabled={navigating || query.isPending || query.isError}
      onChange={(id) => navigate(id, "country")}
      placeholder={query.isPending ? "Loading countries…" : "Select a country"}
      searchable
      options={countries.map((row) => ({
        value: row.id,
        label: row.is_active ? row.name : `${row.name} (inactive)`,
      }))}
    />
  )
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight sm:text-2xl">
          <MapPinned className="size-5" />
          Location Management
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage countries, location structures, and geographic areas used
          across VMIS.
        </p>
      </div>
      <Tabs
        value={tab}
        onValueChange={(value) => navigate(String(value), "tab")}
      >
        <div className="mb-4 min-w-0 overflow-x-auto overflow-y-hidden pb-1">
          <TabsList aria-label="Location management sections">
            {tabs.map((item) => (
              <TabsTrigger
                key={item.value}
                value={item.value}
                disabled={navigating}
              >
                {item.label}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
        <TabsContent value="countries">
          <CountriesTab />
        </TabsContent>
        {tab !== "countries" && (
          <QueryState
            loading={query.isPending}
            error={query.error}
            retry={() => void query.refetch()}
            empty={!country}
            emptyMessage="No countries available. Add a country in the Countries tab."
          >
            {country && (
              <>
                <TabsContent value="locations">
                  <LocationsTab
                    key={country.id}
                    country={country}
                    countryControl={countryControl}
                    onConfigure={() => navigate("types", "tab")}
                  />
                </TabsContent>
                <TabsContent value="types">
                  <LocationTypesTab
                    key={country.id}
                    country={country}
                    countryControl={countryControl}
                  />
                </TabsContent>
                <TabsContent value="rules">
                  <ParentRulesTab
                    key={country.id}
                    country={country}
                    countryControl={countryControl}
                  />
                </TabsContent>
              </>
            )}
          </QueryState>
        )}
      </Tabs>
    </main>
  )
}
export function LocationManagement() {
  return (
    <PermissionGate permissions="locations.read">
      <Management />
    </PermissionGate>
  )
}
