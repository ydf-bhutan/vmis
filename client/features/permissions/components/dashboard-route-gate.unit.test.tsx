import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"
import { DashboardRouteGate } from "./dashboard-route-gate"

const state = vi.hoisted(() => ({
  path: "/dashboard/users",
  permissions: ["users.read"],
  loading: false,
  failed: false,
}))
vi.mock("next/navigation", () => ({ usePathname: () => state.path }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({
    data: { permissions: state.permissions },
    isPending: state.loading,
    isError: state.failed,
    error: new Error("Access unavailable"),
    refetch: vi.fn(),
  }),
}))

describe("dashboard page mounting", () => {
  it("never mounts a denied child's hooks or private requests", () => {
    state.permissions = []
    const mounted = vi.fn()
    function Child() {
      mounted()
      return <p>Private page</p>
    }
    render(
      <DashboardRouteGate>
        <Child />
      </DashboardRouteGate>
    )
    expect(mounted).not.toHaveBeenCalled()
    expect(screen.getByRole("alert")).toHaveTextContent("You don't have access")
  })

  it("fails closed when revalidation errors even if old grants are cached", () => {
    state.permissions = ["users.read"]
    state.failed = true
    render(
      <DashboardRouteGate>
        <p>Private page</p>
      </DashboardRouteGate>
    )
    expect(screen.queryByText("Private page")).not.toBeInTheDocument()
    expect(screen.getByRole("alert")).toHaveTextContent("Access unavailable")
    state.failed = false
  })

  it("renders authorized pages", () => {
    state.permissions = ["users.read"]
    render(
      <DashboardRouteGate>
        <p>Private page</p>
      </DashboardRouteGate>
    )
    expect(screen.getByText("Private page")).toBeVisible()
  })

  it("mounts an owned feedback detail route without a management permission", () => {
    state.path = "/dashboard/feedback/owned-submission"
    state.permissions = []
    render(
      <DashboardRouteGate>
        <p>Owned feedback</p>
      </DashboardRouteGate>
    )
    expect(screen.getByText("Owned feedback")).toBeVisible()
    state.path = "/dashboard/users"
  })

  it("uses dedicated reporting grants for submissions and routing", () => {
    state.path = "/dashboard/reports/documents"
    state.permissions = ["reports.receive_district"]
    const { rerender } = render(
      <DashboardRouteGate>
        <p>Reporting tool</p>
      </DashboardRouteGate>
    )
    expect(screen.getByText("Reporting tool")).toBeVisible()

    state.path = "/dashboard/report-routing"
    rerender(
      <DashboardRouteGate>
        <p>Reporting tool</p>
      </DashboardRouteGate>
    )
    expect(screen.queryByText("Reporting tool")).not.toBeInTheDocument()
    state.permissions = ["reports.configure_routing"]
    rerender(
      <DashboardRouteGate>
        <p>Reporting tool</p>
      </DashboardRouteGate>
    )
    expect(screen.getByText("Reporting tool")).toBeVisible()
    state.path = "/dashboard/users"
  })
})
