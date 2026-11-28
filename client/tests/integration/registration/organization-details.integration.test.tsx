import { useState } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"
import { CoordinatorScope } from "@/features/registration/components/coordinator-scope"
import { RegistrationField } from "@/features/registration/components/registration-field"
import { initialDraft } from "@/features/registration/data/registration-options"

vi.mock(
  "@/features/registration/components/registration-location-fields",
  () => ({
    RegistrationLocationFields: () => (
      <div data-testid="organization-address-fields" />
    ),
  })
)
vi.mock("@/features/registration/components/organization-picker", () => ({
  OrganizationPicker: ({ unfiltered }: { unfiltered?: boolean }) => (
    <div
      data-testid="organization-picker"
      data-unfiltered={String(unfiltered)}
    />
  ),
}))

function ExistingScope({ kind }: { kind: "cluster" | "dzongkhag" }) {
  return (
    <CoordinatorScope
      kind={kind}
      draft={initialDraft}
      errors={{}}
      requestOrganization={false}
      onRequestChange={() => {}}
      onSelectOrganization={() => {}}
      supportingFile={null}
      onSupportingChange={() => {}}
      field={() => null}
      countries={[]}
      districts={[{ id: "district", name: "Thimphu" }]}
      organizationTypes={[]}
      onLocationChange={() => {}}
    />
  )
}

function RequestFields() {
  const [draft, setDraft] = useState(initialDraft)
  const [file, setFile] = useState<File | null>(null)
  return (
    <CoordinatorScope
      kind="cluster"
      draft={draft}
      errors={{}}
      requestOrganization
      onRequestChange={() => undefined}
      onSelectOrganization={() => undefined}
      supportingFile={file}
      onSupportingChange={setFile}
      field={(name, label, props) => (
        <RegistrationField
          {...props}
          name={name}
          label={label}
          value={draft[name]}
          onChange={(key, value) =>
            setDraft((current) => ({ ...current, [key]: value }))
          }
        />
      )}
      countries={[]}
      districts={[]}
      organizationTypes={[]}
      onLocationChange={() => undefined}
    />
  )
}

describe("Organization / Institution request fields", () => {
  it("does not ask for personal address when selecting an existing organization", () => {
    render(<ExistingScope kind="cluster" />)
    expect(
      screen.queryByTestId("organization-address-fields")
    ).not.toBeInTheDocument()
    expect(screen.getByTestId("organization-picker")).toHaveAttribute(
      "data-unfiltered",
      "true"
    )
  })
  it("asks only for the target Dzongkhag for a Dzongkhag application", () => {
    render(<ExistingScope kind="dzongkhag" />)
    expect(
      screen.getByRole("combobox", { name: /Dzongkhag to coordinate/ })
    ).toBeVisible()
    expect(
      screen.queryByTestId("organization-address-fields")
    ).not.toBeInTheDocument()
  })
  it("shows a certificate only for Registered and an explanation for an exemption", async () => {
    const user = userEvent.setup()
    render(<RequestFields />)
    expect(screen.getByLabelText(/Year of establishment/)).toBeVisible()
    expect(
      screen.getByLabelText(/Organization \/ Institution acronym/)
    ).toBeVisible()
    expect(screen.getByLabelText(/Vision/)).toBeVisible()
    expect(screen.getByLabelText(/Mission/)).toBeVisible()
    expect(
      screen.queryByLabelText(/Registration certificate/)
    ).not.toBeInTheDocument()
    await user.click(
      screen.getByRole("combobox", { name: /Registration status/ })
    )
    await user.click(await screen.findByRole("option", { name: "Registered" }))
    expect(screen.getByLabelText(/Registration certificate/)).toHaveAttribute(
      "type",
      "file"
    )
    await user.click(
      screen.getByRole("combobox", { name: /Registration status/ })
    )
    await user.click(
      await screen.findByRole("option", { name: "Registration not required" })
    )
    expect(
      screen.queryByLabelText(/Registration certificate/)
    ).not.toBeInTheDocument()
    expect(
      screen.getByLabelText(/Why is registration not required/)
    ).toBeRequired()
    await user.click(
      screen.getByRole("combobox", { name: /Registration status/ })
    )
    await user.click(
      await screen.findByRole("option", { name: "Not registered" })
    )
    expect(
      screen.queryByLabelText(/Registration certificate/)
    ).not.toBeInTheDocument()
    expect(
      screen.queryByLabelText(/Why is registration not required/)
    ).not.toBeInTheDocument()
  })
  it("validates optional fields on blur and clears their errors after correction", async () => {
    const user = userEvent.setup()
    render(<RequestFields />)
    const website = screen.getByLabelText(/Website link/)
    expect(website).not.toBeRequired()
    expect(screen.getByText("Website link").textContent).toContain("optional")
    expect(
      screen.getByLabelText(/Organization \/ Institution name/)
    ).toBeRequired()
    expect(website).toHaveAttribute("aria-invalid", "false")
    await user.type(website, "javascript:alert(1)")
    await user.tab()
    expect(website).toHaveAttribute("aria-invalid", "true")
    expect(screen.getByText(/Enter a full http/)).toBeVisible()
    await user.clear(website)
    await user.type(website, "https://example.org")
    expect(website).toHaveAttribute("aria-invalid", "false")
    expect(screen.queryByText(/Enter a full http/)).not.toBeInTheDocument()
    const year = screen.getByLabelText(/Year of establishment/)
    await user.type(year, String(new Date().getUTCFullYear() + 1))
    await user.tab()
    expect(year).toHaveAttribute("aria-invalid", "true")
    await user.clear(year)
    expect(year).toHaveAttribute("aria-invalid", "false")
  })
})
