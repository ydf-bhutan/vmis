import { screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { renderWithProviders } from "@/tests/render"
import { DeleteResourceDialog } from "./delete-resource-dialog"

const { deleteResource } = vi.hoisted(() => ({ deleteResource: vi.fn() }))
vi.mock("../api/resources-api", () => ({ deleteResource }))

beforeEach(() => {
  deleteResource.mockReset().mockResolvedValue(undefined)
})

describe("resource deletion", () => {
  it("deletes only after confirmation and reports success", async () => {
    const onDeleted = vi.fn()
    renderWithProviders(
      <DeleteResourceDialog
        resource={{ id: "one", name: "Handbook" }}
        onClose={vi.fn()}
        onDeleted={onDeleted}
      />
    )
    expect(screen.getByText(/Handbook/)).toBeInTheDocument()
    expect(deleteResource).not.toHaveBeenCalled()
    await userEvent.click(
      screen.getByRole("button", { name: "Delete resource" })
    )
    await waitFor(() => expect(onDeleted).toHaveBeenCalledOnce())
    expect(deleteResource).toHaveBeenCalledWith("one")
  })

  it("keeps the confirmation open when deletion fails", async () => {
    deleteResource.mockRejectedValue(new Error("Could not delete"))
    const onClose = vi.fn()
    const onDeleted = vi.fn()
    renderWithProviders(
      <DeleteResourceDialog
        resource={{ id: "one", name: "Handbook" }}
        onClose={onClose}
        onDeleted={onDeleted}
      />
    )
    await userEvent.click(
      screen.getByRole("button", { name: "Delete resource" })
    )
    await waitFor(() => expect(deleteResource).toHaveBeenCalledOnce())
    expect(onClose).not.toHaveBeenCalled()
    expect(onDeleted).not.toHaveBeenCalled()
    expect(screen.getByRole("alertdialog")).toBeInTheDocument()
  })
})
