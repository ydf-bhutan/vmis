"use client"
import { useTransition } from "react"
import { usePathname, useRouter, useSearchParams } from "next/navigation"
import { MapPinned } from "lucide-react"
import { PageTitle } from "@/components/page-title"
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs"
import { PermissionGate } from "@/features/permissions/components/permission-gate"
import { LocationTypesTab } from "@/features/locations/components/location-types-tab"
import { ParentRulesTab } from "@/features/locations/components/parent-rules-tab"
import { LocationsTab } from "@/features/locations/components/locations-tab"

const tabs = [
  { value: "locations", label: "Locations" },
  { value: "types", label: "Location Types" },
  { value: "rules", label: "Parent Rules" },
]
function Management() {
  const [navigating, startNavigation] = useTransition()
  const params = useSearchParams(),
    router = useRouter(),
    pathname = usePathname()
  const tab = tabs.some((item) => item.value === params.get("tab"))
    ? params.get("tab")!
    : "locations"
  function openTab(value: string) {
    startNavigation(() =>
      router.replace(`${pathname}?tab=${value}`, { scroll: false })
    )
  }
  return (
    <main className="mx-auto w-full max-w-[1500px] min-w-0 p-5 sm:p-7 lg:p-8">
      <div className="mb-6">
        <PageTitle icon={MapPinned}>Location Management</PageTitle>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage the Dzongkhags, Gewogs, Chiwogs, Thromdes and Demkhongs used
          across VMIS.
        </p>
      </div>
      <Tabs value={tab} onValueChange={(value) => openTab(String(value))}>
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
        <TabsContent value="locations">
          <LocationsTab />
        </TabsContent>
        <TabsContent value="types">
          <LocationTypesTab />
        </TabsContent>
        <TabsContent value="rules">
          <ParentRulesTab onConfigure={() => openTab("types")} />
        </TabsContent>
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
