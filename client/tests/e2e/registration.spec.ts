import { createHmac } from "node:crypto"
import { expect, test } from "@playwright/test"

import { apiResponse, dataFrom, fillPassword, runId } from "./support"

test("a new volunteer account verifies its email and opens the profile", async ({
  page,
}, info) => {
  const signingKey = process.env.VMIS_E2E_SIGNING_KEY
  if (!signingKey) throw new Error("Missing the synthetic verification key.")
  await page.goto("/signup")
  await page.getByLabel(/First name/i).fill("Synthetic")
  await page
    .getByLabel(/Email address/i)
    .fill(`e2e-${runId()}-${info.project.name}-new@example.com`)
  await fillPassword(page, /^Password(?:\s*\*)?$/)
  await fillPassword(page, /^Confirm password(?:\s*\*)?$/)
  await page.getByRole("checkbox", { name: /I agree/ }).check()
  const [created, session] = await Promise.all([
    apiResponse(page, "POST", "/auth/register"),
    apiResponse(page, "POST", "/auth/email-verification/session"),
    page.getByRole("button", { name: "Create account", exact: true }).click(),
  ])
  expect(created.status()).toBe(201)
  // Signing in straight after registration returns the first challenge.
  const {
    challenge: { verification_id: id },
  } = await dataFrom<{ challenge: { verification_id: string } }>(session)

  // Recover the code with the disposable signing key instead of sending email.
  const digest = createHmac("sha256", signingKey)
    .update(`vmis-email-otp-generation:v1:${id}`)
    .digest("hex")
  const code = String(BigInt(`0x${digest}`) % BigInt(1_000_000)).padStart(
    6,
    "0"
  )
  const input = page.getByRole("textbox", { name: "Verification code" })
  const confirm = page.getByRole("button", {
    name: "Verify email",
    exact: true,
  })
  await input.fill(code === "000000" ? "000001" : "000000")
  const [denied] = await Promise.all([
    apiResponse(page, "POST", "/auth/email-verification/confirm"),
    confirm.click(),
  ])
  expect(denied.status()).toBe(400)

  await input.fill(code)
  const [verified] = await Promise.all([
    apiResponse(page, "POST", "/auth/email-verification/confirm"),
    confirm.click(),
  ])
  expect(verified.status()).toBe(200)
  await expect(page).toHaveURL(/\/dashboard\/profile$/)
})
