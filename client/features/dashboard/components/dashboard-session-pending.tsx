import { ClipboardList, HeartHandshake, LayoutDashboard } from "lucide-react"
import { ListToolbar } from "@/components/list-toolbar"
import { PageTitle } from "@/components/page-title"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { AssistantPending } from "@/features/assistant/components/assistant-pending"
import { RecordsTable } from "@/features/management/components/management-layout"
import { cn } from "@/lib/utils"

function MetricsPending() {
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
      {[0, 1, 2].map((metric) => (
        <Card key={metric}>
          <CardContent className="space-y-2">
            <Skeleton className="h-5 w-32 max-w-full" />
            <Skeleton className="h-7 w-12" />
          </CardContent>
        </Card>
      ))}
    </div>
  )
}

function ListPending({ volunteers }: { volunteers: boolean }) {
  return (
    <>
      {volunteers && (
        <div className="mb-6 inline-flex gap-1 rounded-lg bg-muted p-[3px]">
          <Skeleton className="h-[26px] w-20 bg-background" />
          <Skeleton className="h-[26px] w-20" />
        </div>
      )}
      <ListToolbar
        aria-hidden="true"
        className="mb-4"
        primaryControl={
          <div className="flex h-8 items-center gap-2 rounded-lg border border-border bg-card px-3">
            <Skeleton className="size-4 shrink-0 rounded-full" />
            <Skeleton className="h-3.5 w-28" />
          </div>
        }
        actions={<Skeleton className="h-8 w-28" />}
      />
      <RecordsTable
        loading
        headers={
          volunteers
            ? ["Volunteer", "Organization / Institution", "Location", "Actions"]
            : ["Name", "Details", "Status", "Actions"]
        }
      >
        {null}
      </RecordsTable>
    </>
  )
}

function FieldsPending() {
  return (
    <div className="space-y-6 border-t pt-6">
      <Skeleton className="h-5 w-40" />
      <div className="grid gap-5 sm:grid-cols-2">
        {[0, 1, 2, 3].map((field) => (
          <div key={field} className="space-y-2">
            <Skeleton className="h-4 w-24" />
            <Skeleton className="h-8 w-full border border-border bg-card" />
          </div>
        ))}
      </div>
      <div className="space-y-2">
        <Skeleton className="h-4 w-28" />
        <Skeleton className="h-24 w-full border border-border bg-card" />
      </div>
    </div>
  )
}

export function DashboardSessionPending({
  pathname,
  title,
}: {
  pathname: string
  title: string
}) {
  const [, , section, subpage] = pathname.split("/")
  if (section === "assistant") return <AssistantPending />
  const home = !section
  const volunteers = pathname === "/dashboard/volunteers"
  const report = section === "reports"
  const calendar = section === "event-calendar"
  const cards = section === "volunteer-events" && !subpage
  const details = Boolean(subpage && !report)
  const editor = /\/(new|edit)$/.test(pathname)

  return (
    <div
      data-slot="dashboard-session-pending"
      aria-busy="true"
      className={cn(
        "mx-auto w-full min-w-0 p-5 sm:p-7 lg:p-8",
        details ? "max-w-[900px]" : "max-w-[1500px]"
      )}
    >
      <span role="status" className="sr-only">
        Checking your session…
      </span>
      {details && (
        <Skeleton className="mb-6 h-8 w-20 border border-border bg-card" />
      )}
      <div className={cn("mb-6", home && "border-b pb-5")}>
        <PageTitle
          icon={
            home ? LayoutDashboard : volunteers ? HeartHandshake : ClipboardList
          }
        >
          {title}
        </PageTitle>
        {volunteers ? (
          <p className="mt-1 text-sm text-muted-foreground">
            Browse volunteer profiles and manage your saved shortlists.
          </p>
        ) : (
          <Skeleton className="mt-1 h-5 w-96 max-w-full" />
        )}
      </div>
      {home ? null : report ? (
        <div className="space-y-5">
          <MetricsPending />
          <div className="grid gap-5 lg:grid-cols-[3fr_2fr]">
            {[0, 1].map((panel) => (
              <Card key={panel}>
                <CardHeader>
                  <Skeleton className="h-5 w-40 max-w-full" />
                </CardHeader>
                <CardContent className="space-y-3">
                  <Skeleton className="h-4 w-4/5" />
                  <Skeleton className="h-4 w-3/5" />
                  <Skeleton className="h-4 w-2/3" />
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      ) : details ||
        editor ||
        section === "settings" ||
        section === "assistant-settings" ||
        section === "profile" ? (
        <FieldsPending />
      ) : calendar ? (
        <Card className="gap-0 py-0">
          <CardHeader className="border-b py-3">
            <Skeleton className="h-8 w-52 max-w-full" />
          </CardHeader>
          <CardContent className="grid grid-cols-7 gap-px bg-border p-0">
            {Array.from({ length: 35 }, (_, cell) => (
              <div key={cell} className="min-w-0 bg-card p-2">
                <Skeleton className="mb-10 h-4 w-5 max-w-full" />
              </div>
            ))}
          </CardContent>
        </Card>
      ) : cards ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {[0, 1, 2, 3].map((card) => (
            <Card key={card} className="gap-0 py-0">
              <Skeleton className="h-36 rounded-none" />
              <CardContent className="space-y-3 p-4">
                <Skeleton className="h-5 w-24" />
                <Skeleton className="h-6 w-4/5" />
                <Skeleton className="h-4 w-3/5" />
                <Skeleton className="h-8 w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <ListPending volunteers={volunteers} />
      )}
    </div>
  )
}
