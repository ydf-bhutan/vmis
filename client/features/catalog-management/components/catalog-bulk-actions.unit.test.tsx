import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { useState } from "react"
import { describe, expect, it, vi } from "vitest"
import { ApiError } from "@/lib/api/http"
import {
  CatalogBulkProvider,
  CatalogBulkActions,
  BulkSelectAll,
  BulkSelectRow,
  type BulkAction,
} from "./catalog-bulk-actions"

vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "account-1" } }),
}))
vi.mock("sonner", () => ({ toast: { success: vi.fn(), error: vi.fn() } }))

const records = [
  { id: "a", name: "Alpha", is_active: true },
  { id: "b", name: "Beta", is_active: true },
  { id: "c", name: "Gamma", is_active: false },
]
const refresh = async () => {}
function Fixture({
  scope = "page-1",
  rows = records,
  onDelete,
  onDeactivate,
  onReactivate,
  onComplete = refresh,
  operations,
}: {
  scope?: string
  rows?: typeof records
  onDelete?: (id: string) => Promise<unknown>
  onDeactivate?: (id: string) => Promise<unknown>
  onReactivate?: (id: string) => Promise<unknown>
  onComplete?: () => Promise<unknown>
  operations?: BulkAction[]
}) {
  return (
    <CatalogBulkProvider
      scope={scope}
      records={rows}
      onDelete={onDelete}
      onDeactivate={onDeactivate}
      onReactivate={onReactivate}
      onComplete={onComplete}
      operations={operations}
    >
      <CatalogBulkActions />
      <BulkSelectAll />
      {rows.map((row) => (
        <BulkSelectRow key={row.id} id={row.id} name={row.name}>
          {row.name}
        </BulkSelectRow>
      ))}
    </CatalogBulkProvider>
  )
}
async function choose(
  action: "Delete" | "Deactivate" | "Reactivate",
  user: ReturnType<typeof userEvent.setup>
) {
  await user.click(screen.getByRole("button", { name: /Bulk actions/ }))
  await user.click(
    await screen.findByRole("menuitem", { name: `${action} selected` })
  )
  return within(await screen.findByRole("alertdialog"))
}

describe("catalog bulk selection and mutations", () => {
  it("selects only eligible records and confirms the targets for the chosen action", async () => {
    const archive = vi.fn(async (id: string) => id)
    const user = userEvent.setup()
    render(
      <Fixture
        operations={[
          {
            id: "archive",
            label: "Archive",
            completed: "archived",
            description: "Archived records become read-only.",
            eligible: (id) => id === "a",
            run: archive,
          },
          {
            id: "restore",
            label: "Restore",
            completed: "restored",
            description: "Restored records can be edited.",
            eligible: (id) => id === "b",
            run: async () => {},
          },
        ]}
      />
    )
    expect(
      screen.queryByRole("checkbox", { name: "Select Gamma" })
    ).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    await user.click(screen.getByRole("button", { name: "Bulk actions (2)" }))
    await user.click(
      await screen.findByRole("menuitem", { name: "Archive selected" })
    )
    const dialog = within(await screen.findByRole("alertdialog"))
    expect(dialog.getByRole("heading")).toHaveTextContent(
      "Archive 1 selected record"
    )
    expect(dialog.queryByText("Beta")).not.toBeInTheDocument()
    expect(archive).not.toHaveBeenCalled()
    await user.click(dialog.getByRole("button", { name: "Archive selected" }))
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(archive.mock.calls).toEqual([["a"]])
    expect(screen.getByRole("checkbox", { name: "Select Beta" })).toBeChecked()
  })

  it("hides selection and actions without a permitted operation", () => {
    render(<Fixture />)
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /Bulk actions/ })
    ).not.toBeInTheDocument()
  })

  it("tracks partial selection, selects only the page, and clears on scope or membership changes", async () => {
    const user = userEvent.setup(),
      remove = vi.fn(async () => {})
    const view = render(<Fixture onDelete={remove} />)
    const header = screen.getByRole("checkbox", {
      name: "Select all records on this page",
    })
    expect(header).toHaveAttribute("aria-checked", "false")
    expect(header.querySelector("svg")).not.toBeInTheDocument()
    await user.click(screen.getByRole("checkbox", { name: "Select Alpha" }))
    expect(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    ).toHaveAttribute("aria-checked", "mixed")
    expect(header.querySelector(".lucide-minus")).toBeInTheDocument()
    expect(header.querySelector(".lucide-check")).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    expect(
      screen.getByRole("button", { name: "Bulk actions (3)" })
    ).toBeEnabled()
    expect(header).toHaveAttribute("aria-checked", "true")
    expect(header.querySelector(".lucide-check")).toBeInTheDocument()
    expect(header.querySelector(".lucide-minus")).not.toBeInTheDocument()
    await user.click(screen.getByRole("checkbox", { name: "Select Beta" }))
    expect(header).toHaveAttribute("aria-checked", "mixed")
    expect(header.querySelector(".lucide-check")).not.toBeInTheDocument()
    await user.click(header)
    expect(header).toHaveAttribute("aria-checked", "true")
    await user.click(header)
    expect(header).toHaveAttribute("aria-checked", "false")
    expect(header.querySelector("svg")).not.toBeInTheDocument()
    view.rerender(<Fixture scope="page-2" onDelete={remove} />)
    expect(screen.getByRole("button", { name: "Bulk actions" })).toBeDisabled()
    await user.click(screen.getByRole("checkbox", { name: "Select Alpha" }))
    view.rerender(
      <Fixture scope="page-2" rows={records.slice(1)} onDelete={remove} />
    )
    view.rerender(<Fixture scope="page-2" onDelete={remove} />)
    expect(
      screen.getByRole("checkbox", { name: "Select Alpha" })
    ).not.toBeChecked()
    expect(remove).not.toHaveBeenCalled()
  })

  it("preserves input focus while filter changes reset selection", async () => {
    function SearchFixture() {
      const [search, setSearch] = useState("")
      return (
        <CatalogBulkProvider
          records={records}
          scope={search}
          onDelete={async () => {}}
          onComplete={refresh}
        >
          <input
            aria-label="Search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <BulkSelectAll />
          <CatalogBulkActions />
        </CatalogBulkProvider>
      )
    }
    const user = userEvent.setup()
    render(<SearchFixture />)
    await user.click(screen.getByRole("checkbox"))
    const search = screen.getByRole("textbox", { name: "Search" })
    await user.type(search, "Alpha")
    expect(search).toHaveValue("Alpha")
    expect(search).toHaveFocus()
    expect(screen.getByRole("button", { name: "Bulk actions" })).toBeDisabled()
  })

  it("requires confirmation and retries only failed records after partial deletion", async () => {
    let fail = true
    const remove = vi.fn(async (id: string) => {
      if (id === "b" && fail) throw new Error("Record is referenced")
    })
    const complete = vi.fn(refresh),
      user = userEvent.setup()
    render(<Fixture onDelete={remove} onComplete={complete} />)
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    const dialog = await choose("Delete", user)
    expect(remove).not.toHaveBeenCalled()
    await user.click(dialog.getByRole("button", { name: "Delete selected" }))
    expect(await dialog.findByRole("alert")).toHaveTextContent(
      "Beta: Record is referenced"
    )
    expect(remove.mock.calls.map(([id]) => id)).toEqual(["a", "b", "c"])
    expect(complete).toHaveBeenCalledTimes(1)
    fail = false
    await user.click(
      dialog.getByRole("button", { name: "Retry failed records" })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(remove.mock.calls.map(([id]) => id)).toEqual(["a", "b", "c", "b"])
    expect(complete).toHaveBeenCalledTimes(2)
  })

  it("offers only permitted operations and skips inactive records during deactivation", async () => {
    const deactivate = vi.fn(async () => {}),
      user = userEvent.setup()
    render(<Fixture onDeactivate={deactivate} />)
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    const dialog = await choose("Deactivate", user)
    expect(dialog.getByRole("heading")).toHaveTextContent("2 selected records")
    await user.click(
      dialog.getByRole("button", { name: "Deactivate selected" })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(deactivate.mock.calls).toEqual([["a"], ["b"]])
    expect(
      screen.getByRole("checkbox", {
        name: "Gamma is unavailable for bulk actions",
      })
    ).toHaveAttribute("aria-disabled", "true")
  })

  it("reactivates only inactive selections using a separately permitted action", async () => {
    const reactivate = vi.fn(async (id: string) => id),
      user = userEvent.setup()
    render(<Fixture onReactivate={reactivate} />)
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    await user.click(screen.getByRole("button", { name: /Bulk actions/ }))
    expect(
      screen.queryByRole("menuitem", { name: "Delete selected" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("menuitem", { name: "Deactivate selected" })
    ).not.toBeInTheDocument()
    await user.click(
      await screen.findByRole("menuitem", { name: "Reactivate selected" })
    )
    const dialog = within(await screen.findByRole("alertdialog"))
    expect(dialog.getByRole("heading")).toHaveTextContent(
      "Reactivate 1 selected record"
    )
    expect(reactivate).not.toHaveBeenCalled()
    await user.click(
      dialog.getByRole("button", { name: "Reactivate selected" })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(reactivate.mock.calls).toEqual([["c"]])
  })

  it("hides bulk controls on a page with no eligible records", () => {
    render(<Fixture rows={records.slice(2)} onDeactivate={async () => {}} />)
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /Bulk actions/ })
    ).not.toBeInTheDocument()
  })

  it("does not add newly eligible records to a confirmation after refresh", async () => {
    const user = userEvent.setup()
    const deactivate = vi.fn(async (id: string) => id)
    const reactivate = vi.fn(async (id: string) => id)
    const view = render(
      <Fixture onDeactivate={deactivate} onReactivate={reactivate} />
    )
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    const dialog = await choose("Deactivate", user)
    view.rerender(
      <Fixture
        rows={records.map((row) => ({ ...row, is_active: true }))}
        onDeactivate={deactivate}
        onReactivate={reactivate}
      />
    )
    expect(dialog.getByRole("heading")).toHaveTextContent(
      "Deactivate 2 selected records"
    )
    expect(dialog.queryByText("Gamma")).not.toBeInTheDocument()
    await user.click(
      dialog.getByRole("button", { name: "Deactivate selected" })
    )
    await waitFor(() =>
      expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument()
    )
    expect(deactivate.mock.calls).toEqual([["a"], ["b"]])
    expect(screen.getByRole("checkbox", { name: "Select Gamma" })).toBeChecked()
  })

  it("stops subsequent writes on an authorization failure", async () => {
    const remove = vi.fn(async () => {
        throw new ApiError("Permission revoked", 403)
      }),
      user = userEvent.setup()
    render(<Fixture onDelete={remove} />)
    await user.click(
      screen.getByRole("checkbox", { name: "Select all records on this page" })
    )
    const dialog = await choose("Delete", user)
    await user.click(dialog.getByRole("button", { name: "Delete selected" }))
    expect(await dialog.findByRole("alert")).toHaveTextContent(
      "Remaining records were not processed"
    )
    expect(remove).toHaveBeenCalledTimes(1)
  })

  it.each(["unmount", "filter change", "permission revocation"])(
    "locks confirmation and stops further writes after %s",
    async (change) => {
      let resolve!: () => void
      const remove = vi.fn(
          () =>
            new Promise<void>((done) => {
              resolve = done
            })
        ),
        user = userEvent.setup()
      const complete = vi.fn(refresh)
      const view = render(<Fixture onDelete={remove} onComplete={complete} />)
      await user.click(
        screen.getByRole("checkbox", {
          name: "Select all records on this page",
        })
      )
      const dialog = await choose("Delete", user)
      await user.dblClick(
        dialog.getByRole("button", { name: "Delete selected" })
      )
      expect(remove).toHaveBeenCalledTimes(1)
      expect(dialog.getByRole("button", { name: "Cancel" })).toBeDisabled()
      if (change === "unmount") view.unmount()
      else
        view.rerender(
          <Fixture
            onComplete={complete}
            scope={change === "filter change" ? "page-2" : "page-1"}
            onDelete={change === "permission revocation" ? undefined : remove}
          />
        )
      resolve()
      await waitFor(() => expect(complete).toHaveBeenCalledTimes(1))
      expect(remove).toHaveBeenCalledTimes(1)
    }
  )
})
