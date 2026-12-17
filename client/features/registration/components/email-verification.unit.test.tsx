import { act, render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { StrictMode } from "react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { EmailVerification } from "./email-verification"

const request = vi.hoisted(() => vi.fn())
vi.mock("@/lib/api/http", () => ({ apiRequest: request }))

async function readyCodeInput() {
  const input = await screen.findByLabelText("Verification code")
  await waitFor(() => expect(input).toBeEnabled())
  return input
}

beforeEach(() => {
  request.mockReset().mockResolvedValue({
    data: {
      verification_id: "challenge-1",
      email_verified: false,
      expires_at: new Date(Date.now() + 600_000).toISOString(),
      resend_available_at: new Date(Date.now() + 60_000).toISOString(),
    },
  })
})

describe("numeric email verification", () => {
  it("opens ready to type when the first code was already sent", async () => {
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        initialChallenge={{
          verification_id: "challenge-0",
          email_verified: false,
          delivery_status: "QUEUED",
          expires_at: new Date(Date.now() + 600_000).toISOString(),
          resend_available_at: new Date(Date.now() + 60_000).toISOString(),
        }}
        onVerified={vi.fn()}
      />
    )
    const input = screen.getByLabelText("Verification code")
    expect(input).toBeEnabled()
    expect(
      screen.getByText("Check your inbox or spam folder for the latest code.")
    ).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Verify email" })).toBeDisabled()
    expect(screen.queryByText(/Sending/)).not.toBeInTheDocument()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect(request).not.toHaveBeenCalled()
  })

  it("preserves leading zeroes and sends exactly six digits with a verification-only credential", async () => {
    const user = userEvent.setup()
    const verified = vi.fn()
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited-credential"
        onVerified={verified}
      />
    )
    const input = await readyCodeInput()
    expect(request).toHaveBeenCalledOnce()
    expect(input).toHaveAttribute("inputmode", "numeric")
    expect(input).toHaveAttribute("autocomplete", "one-time-code")
    await user.type(input, "00a123")
    expect(input).toHaveValue("00123")
    expect(screen.getByRole("button", { name: "Verify email" })).toBeDisabled()
    await user.type(input, "4")
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    expect(request).toHaveBeenLastCalledWith(
      "/api/v1/auth/email-verification/confirm",
      expect.objectContaining({
        headers: { Authorization: "Bearer limited-credential" },
        body: JSON.stringify({
          verification_id: "challenge-1",
          code: "001234",
        }),
      })
    )
    expect(verified).toHaveBeenCalledOnce()
  })

  it("enforces resend cooldown and expiry in the UI", async () => {
    vi.useFakeTimers()
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        onVerified={vi.fn()}
      />
    )
    await act(async () => {
      vi.advanceTimersByTime(0)
    })
    expect(
      screen.getByRole("button", { name: "Resend code in 60s" })
    ).toBeDisabled()
    await act(async () => {
      vi.advanceTimersByTime(60_000)
    })
    expect(screen.getByRole("button", { name: "Resend code" })).toBeEnabled()
    await act(async () => {
      vi.advanceTimersByTime(540_000)
    })
    expect(screen.getByLabelText("Verification code")).toBeDisabled()
    expect(screen.getByText(/This code has expired/)).toBeVisible()
  })

  it("offers continuation without replaying a consumed OTP after sign-in fails", async () => {
    const user = userEvent.setup()
    const verified = vi
      .fn()
      .mockRejectedValueOnce(new Error("Sign-in connection failed"))
      .mockResolvedValue(undefined)
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        onVerified={verified}
      />
    )
    await user.type(await readyCodeInput(), "123456")
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Sign-in connection failed"
    )
    expect(request).toHaveBeenCalledTimes(2)
    await user.click(screen.getByRole("button", { name: "Continue" }))
    expect(verified).toHaveBeenCalledTimes(2)
    expect(request).toHaveBeenCalledTimes(2)
  })

  it("accepts a formatted paste with leading zeroes and verifies using Enter", async () => {
    const user = userEvent.setup()
    const verified = vi.fn()
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        onVerified={verified}
      />
    )
    const input = await readyCodeInput()
    await user.click(input)
    await user.paste("00 12-34")
    expect(input).toHaveValue("001234")
    await user.keyboard("{Enter}")
    expect(request).toHaveBeenLastCalledWith(
      "/api/v1/auth/email-verification/confirm",
      expect.objectContaining({
        body: JSON.stringify({
          verification_id: "challenge-1",
          code: "001234",
        }),
      })
    )
    expect(verified).toHaveBeenCalledOnce()
  })

  it("keeps a rejected code available to correct and retry", async () => {
    const user = userEvent.setup()
    const verified = vi.fn()
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        onVerified={verified}
      />
    )
    const input = await readyCodeInput()
    await user.type(input, "123456")
    request.mockRejectedValueOnce(new Error("Incorrect verification code"))
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Incorrect verification code"
    )
    expect(input).toHaveValue("123456")
    expect(input).toHaveAttribute("aria-invalid", "true")
    expect(verified).not.toHaveBeenCalled()
    await user.clear(input)
    await user.type(input, "001234")
    await user.click(screen.getByRole("button", { name: "Verify email" }))
    expect(verified).toHaveBeenCalledOnce()
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it("requests automatically only once through Strict Mode and parent rerenders", async () => {
    const { rerender } = render(
      <StrictMode>
        <EmailVerification
          email="volunteer@example.com"
          verificationToken="limited"
          onVerified={vi.fn()}
        />
      </StrictMode>
    )
    await readyCodeInput()
    rerender(
      <StrictMode>
        <EmailVerification
          email="volunteer@example.com"
          verificationToken="limited"
          onVerified={vi.fn()}
        />
      </StrictMode>
    )
    expect(request).toHaveBeenCalledOnce()
    expect(request).toHaveBeenCalledWith(
      "/api/v1/auth/email-verification/request",
      expect.objectContaining({
        method: "POST",
        headers: { Authorization: "Bearer limited" },
      })
    )
  })

  it("offers a manual retry when automatic sending fails", async () => {
    request.mockRejectedValueOnce(new Error("Unable to queue the email"))
    const user = userEvent.setup()
    render(
      <EmailVerification
        email="volunteer@example.com"
        verificationToken="limited"
        onVerified={vi.fn()}
      />
    )
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Unable to queue the email"
    )
    expect(request).toHaveBeenCalledOnce()
    await user.click(screen.getByRole("button", { name: "Retry sending code" }))
    await readyCodeInput()
    expect(request).toHaveBeenCalledTimes(2)
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })
})
