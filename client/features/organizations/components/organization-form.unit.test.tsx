import { describe, expect, it, vi } from "vitest"
import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { OrganizationForm } from "./organization-form"
import type { Organization } from "../types/organization"

const { save } = vi.hoisted(() => ({ save: vi.fn() }))
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock("@/features/users/hooks/use-current-user", () => ({
  useCurrentUser: () => ({ data: { id: "user-id" } }),
}))
vi.mock("@/features/permissions/hooks/use-permissions", () => ({
  usePermissions: () => ({ can: () => false }),
}))
vi.mock("@/features/locations/hooks/use-public-locations", () => ({
  useLocationPath: () => ({ data: undefined, error: null, refetch: vi.fn() }),
}))
vi.mock("../hooks/use-organizations", () => ({
  useSaveOrganization: () => ({ isPending: false, mutateAsync: save }),
}))
vi.mock("@/features/management/components/management-selectors", () => ({
  OrganizationTypeChoice: ({ value }: { value: string }) => (
    <input aria-label="Organization type" value={value} readOnly />
  ),
  AdminTypeChoice: () => null,
}))
vi.mock(
  "@/features/locations/components/selectors/location-cascade-select",
  () => ({
    LocationCascadeSelect: ({
      onCountryChange,
      onValueChange,
    }: {
      onCountryChange: (value: string) => void
      onValueChange: (id: string, path: { id: string }[]) => void
    }) => (
      <button
        type="button"
        onClick={() => {
          onCountryChange("40000000-0000-4000-8000-000000000004")
          onValueChange("50000000-0000-4000-8000-000000000005", [
            { id: "50000000-0000-4000-8000-000000000005" },
          ])
        }}
      >
        Select location
      </button>
    ),
  })
)
vi.mock("./organization-logo", () => ({
  OrganizationLogoUpload: ({ value }: { value: string }) => (
    <div>Logo: {value}</div>
  ),
}))

const organization = {
  id: "org-id",
  name: "Existing institution",
  organization_type_id: "10000000-0000-4000-8000-000000000001",
  email: "contact@example.org",
  phone: null,
  registration_status: "REGISTERED",
  registration_certificate_file_id: "20000000-0000-4000-8000-000000000002",
  logo_file_id: "30000000-0000-4000-8000-000000000003",
} as unknown as Organization

describe("OrganizationForm editing", () => {
  it("validates earlier steps when selecting a later step and allows returning", async () => {
    const user = userEvent.setup()
    render(<OrganizationForm organization={organization} onClose={vi.fn()} />)
    const name = screen.getByRole("textbox", {
      name: /Organization \/ Institution name/i,
    })
    await user.clear(name)
    await user.click(screen.getByRole("button", { name: "Address and logo" }))
    expect(
      await screen.findByText("Enter an Organization / Institution name.")
    ).toBeVisible()
    await user.type(name, "Updated institution")
    await user.click(screen.getByRole("button", { name: "Registration" }))
    expect(
      screen.getByRole("button", { name: "Registration" })
    ).toHaveAttribute("aria-current", "step")
    await user.click(screen.getByRole("button", { name: "Details" }))
    expect(name).toHaveValue("Updated institution")
  })
  it("keeps an invalid edit on the current step", async () => {
    const user = userEvent.setup()
    render(<OrganizationForm organization={organization} onClose={vi.fn()} />)

    await user.clear(
      screen.getByRole("textbox", { name: /Organization \/ Institution name/i })
    )
    await user.click(screen.getByRole("button", { name: "Next" }))

    expect(
      await screen.findByText("Enter an Organization / Institution name.")
    ).toBeVisible()
    expect(screen.getByRole("button", { name: "Next" })).toBeVisible()
    expect(
      screen.queryByText("Saved registration certificate")
    ).not.toBeVisible()
  })

  it("keeps changes and existing evidence while navigating and saving the edit steps", async () => {
    save.mockReset().mockResolvedValue({})
    const onClose = vi.fn()
    const user = userEvent.setup()
    render(<OrganizationForm organization={organization} onClose={onClose} />)

    const name = screen.getByRole("textbox", {
      name: /Organization \/ Institution name/i,
    })
    await user.clear(name)
    await user.type(name, "Updated institution")
    await user.click(screen.getByRole("button", { name: "Next" }))
    expect(screen.getByText("Saved registration certificate")).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Previous" }))
    expect(name).toHaveValue("Updated institution")
    await user.click(screen.getByRole("button", { name: "Next" }))
    await user.click(screen.getByRole("button", { name: "Next" }))
    expect(screen.getByText(`Logo: ${organization.logo_file_id}`)).toBeVisible()
    await user.click(screen.getByRole("button", { name: "Select location" }))
    await user.click(
      screen.getByRole("button", { name: "Save Organization / Institution" })
    )
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce())
    expect(save).toHaveBeenCalledWith(
      expect.objectContaining({
        id: organization.id,
        input: expect.objectContaining({
          name: "Updated institution",
          registration_certificate_file_id:
            organization.registration_certificate_file_id,
          logo_file_id: organization.logo_file_id,
          country_id: "40000000-0000-4000-8000-000000000004",
          location_id: "50000000-0000-4000-8000-000000000005",
        }),
      })
    )
  })
})
