import { LayoutDashboard } from "lucide-react"
import { PageTitle } from "@/components/page-title"

export default function Page() {
  return (
    <main className="mx-auto w-full max-w-7xl p-6 md:p-10">
      <PageTitle icon={LayoutDashboard}>Dashboard</PageTitle>
      <p className="mt-1 text-sm text-muted-foreground">
        Your VMIS workspace overview will appear here.
      </p>
    </main>
  )
}
