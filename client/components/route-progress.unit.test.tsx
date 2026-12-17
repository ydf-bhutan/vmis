import { act, screen } from "@testing-library/react"
import { useQuery } from "@tanstack/react-query"
import { afterEach, beforeEach, expect, it, vi } from "vitest"
import { RouteProgress } from "@/components/route-progress"
import { endNavigation, startNavigation } from "@/lib/navigation-progress"
import { renderWithProviders } from "@/tests/render"

const route = vi.hoisted(() => ({ pathname: "/a" }))
vi.mock("next/navigation", () => ({
  usePathname: () => route.pathname,
  useSearchParams: () => new URLSearchParams(),
}))

beforeEach(() => {
  route.pathname = "/a"
  vi.useFakeTimers()
})
afterEach(() => {
  act(() => endNavigation())
  vi.useRealTimers()
})

const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))
const bar = () => screen.queryByRole("progressbar", { name: "Loading page" })

it("shows for a slow transition and leaves once the page renders", async () => {
  const view = renderWithProviders(<RouteProgress />)
  act(() => startNavigation("/b"))
  await wait(1000)
  expect(bar()).toBeInTheDocument()
  route.pathname = "/b"
  view.rerender(<RouteProgress />)
  await wait(500)
  expect(bar()).not.toBeInTheDocument()
})

it("ignores hash links and instant transitions", async () => {
  const view = renderWithProviders(<RouteProgress />)
  act(() => startNavigation("/a#section"))
  await wait(1000)
  expect(bar()).not.toBeInTheDocument()
  act(() => startNavigation("/b"))
  route.pathname = "/b"
  view.rerender(<RouteProgress />)
  await wait(100)
  expect(bar()).not.toBeInTheDocument()
  await wait(500)
  expect(bar()).not.toBeInTheDocument()
})

it("stays until the new page's first data arrives", async () => {
  let finish: (value: string) => void = () => {}
  function NewPage({ open }: { open: boolean }) {
    useQuery({
      queryKey: ["page"],
      enabled: open,
      queryFn: () => new Promise<string>((resolve) => (finish = resolve)),
    })
    return <RouteProgress />
  }
  const view = renderWithProviders(<NewPage open={false} />)
  act(() => startNavigation("/b"))
  route.pathname = "/b"
  view.rerender(<NewPage open />)
  await wait(2000)
  expect(bar()).toBeInTheDocument()
  await act(async () => finish("done"))
  await wait(500)
  expect(bar()).not.toBeInTheDocument()
})

it("never stays stuck when a page does not arrive", async () => {
  renderWithProviders(<RouteProgress />)
  act(() => startNavigation("/b"))
  await wait(31_000)
  expect(bar()).not.toBeInTheDocument()
})
