// UI fixtures only: no live account, model, uploads, or event database.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require(
  path.resolve(
    __dirname,
    "../../server/tmp/registration-browser/node_modules/playwright"
  )
)
const web = process.env.ASSISTANT_TEST_WEB || "http://localhost:3000"
const output = path.resolve(__dirname, "../../server/tmp/assistant-browser")
const envelope = (data) => ({ success: true, message: "OK", data })

async function main() {
  fs.mkdirSync(output, { recursive: true })
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  })
  const errors = []
  const requests = []
  let checks = 0
  let grantedPermissions = []
  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 1000 },
      reducedMotion: "reduce",
      permissions: ["clipboard-read", "clipboard-write"],
    })
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request()
      const endpoint = new URL(request.url()).pathname
      requests.push({ endpoint, method: request.method() })
      let data = []
      if (endpoint.endsWith("/auth/refresh"))
        data = { access_token: "assistant-fixture-token", token_type: "bearer" }
      else if (endpoint.endsWith("/auth/me"))
        data = {
          id: "00000000-0000-4000-8000-000000000001",
          username: "preview-user",
          email: "preview@example.test",
          first_name: "Preview",
          status: "ACTIVE",
          permissions: grantedPermissions,
        }
      else if (endpoint.endsWith("/notifications/unread-count"))
        data = { count: 0 }
      else if (endpoint.endsWith("/onboarding/options"))
        data = { membership_requires_verification: false }
      else if (endpoint.endsWith("/notifications/stream"))
        return route.fulfill({
          status: 404,
          contentType: "application/json",
          body: JSON.stringify({ detail: "Stream disabled in fixture" }),
        })
      const meta = {
        page: 1,
        page_size: 20,
        total_items: 0,
        total_pages: 1,
        has_next: false,
        has_previous: false,
        next_cursor: null,
        has_more: false,
        limit: 20,
      }
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ ...envelope(data), meta }),
      })
    })
    const page = await context.newPage()
    page.setDefaultTimeout(20000)
    page.on("pageerror", (error) => errors.push(error.message))
    page.on("console", (message) => {
      if (
        message.type() === "error" &&
        !message.text().includes("Failed to load resource")
      )
        errors.push(message.text())
    })
    const heading = page.getByRole("heading", {
      name: "Vimo",
      exact: true,
    })
    const prompt = page.getByRole("textbox", {
      name: "Your message",
      exact: true,
    })
    const responses = page.getByRole("article", { name: "Assistant response" })
    async function noOverflow() {
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1
        ),
        "Page has horizontal overflow"
      )
      checks++
    }
    async function send(text) {
      const count = await responses.count()
      await prompt.fill(text)
      await page.getByRole("button", { name: "Send", exact: true }).click()
      await responses.nth(count).waitFor({ timeout: 15000 })
      assert(
        await page
          .getByRole("button", { name: "Send", exact: true })
          .isDisabled()
      )
      checks++
    }

    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({
        width,
        height: width === 320 ? 740 : width === 768 ? 1024 : 900,
      })
      await page.goto(`${web}/dashboard/assistant`, {
        waitUntil: "domcontentloaded",
        timeout: 120000,
      })
      await heading.waitFor({ timeout: 120000 })
      await page
        .getByRole("heading", { name: /How can I help today/ })
        .waitFor()
      await page.screenshot({
        path: path.join(output, `welcome-${width}.png`),
        fullPage: true,
      })
      assert(
        await page
          .getByRole("button", { name: "Send", exact: true })
          .isDisabled()
      )
      {
        await page.getByRole("button", { name: "Context", exact: true }).click()
        await page
          .getByRole("combobox", { name: "Selected event" })
          .last()
          .waitFor()
        await noOverflow()
        await page.screenshot({
          path: path.join(output, `context-${width}.png`),
          fullPage: true,
        })
        await page.getByRole("button", { name: "Close", exact: true }).click()
      }
      await page
        .getByRole("button", { name: /Prepare an event report/ })
        .click()
      assert((await prompt.inputValue()).includes("completion report"))
      await noOverflow()
      await page.evaluate(() => window.scrollTo(0, 0))
      await page.screenshot({
        path: path.join(output, `initial-${width}.png`),
        fullPage: true,
      })
      checks++
    }

    await send("Prepare a sample report.")
    assert(
      (await responses.first().innerText()).includes(
        "4 attendance records are pending"
      )
    )
    await responses
      .first()
      .getByRole("button", { name: /View sources/ })
      .click()
    await page.getByRole("heading", { name: "Example sources" }).waitFor()
    assert(
      await page
        .getByText("Sample attendance summary", { exact: true })
        .isVisible()
    )
    await page.getByRole("button", { name: "Close", exact: true }).click()
    checks++

    await responses
      .first()
      .getByRole("button", { name: "Review draft" })
      .click()
    const draft = page.getByRole("textbox", {
      name: "Report draft",
      exact: true,
    })
    const edited = `${await draft.inputValue()}\nReviewed in the frontend test.`
    await draft.fill(edited)
    await page.getByRole("button", { name: "Keep draft in session" }).click()
    await responses
      .first()
      .getByRole("button", { name: "Review draft" })
      .click()
    assert.equal(await draft.inputValue(), edited)
    const downloadPromise = page.waitForEvent("download")
    await page.getByRole("button", { name: "Download demo draft" }).click()
    const download = await downloadPromise
    assert.equal(download.suggestedFilename(), "vmis-demo-report.txt")
    await download.saveAs(path.join(output, "vmis-demo-report.txt"))
    assert(
      fs
        .readFileSync(path.join(output, "vmis-demo-report.txt"), "utf8")
        .startsWith("VMIS FRONTEND DEMO")
    )
    await page.getByRole("button", { name: "Close", exact: true }).click()
    checks += 2

    await responses
      .first()
      .getByRole("button", { name: "Copy assistant response" })
      .click()
    assert(
      (await page.evaluate(() => navigator.clipboard.readText())).startsWith(
        "DEMO RESPONSE"
      )
    )
    checks++

    await page.getByRole("button", { name: "Context", exact: true }).click()
    await page
      .getByRole("combobox", { name: "Selected event", exact: true })
      .click()
    await page
      .getByRole("option", { name: "School reading day", exact: true })
      .click()
    await page.getByRole("button", { name: "Close", exact: true }).click()
    await send("Prepare another report.")
    assert((await responses.nth(1).innerText()).includes("School reading day"))
    assert((await responses.first().innerText()).includes("Community clean-up"))
    checks++

    const files = page.locator('input[aria-label="Attach sample files"]')
    await files.setInputFiles({
      name: "invalid.svg",
      mimeType: "image/svg+xml",
      buffer: Buffer.from("<svg/>"),
    })
    await page
      .getByRole("alert")
      .filter({ hasText: "Choose non-empty PDF" })
      .waitFor()
    await files.setInputFiles({
      name: "sample.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.4 demo"),
    })
    await page.getByRole("button", { name: "Remove sample.pdf" }).waitFor()
    await page.getByRole("button", { name: "Remove sample.pdf" }).click()
    assert.equal(
      await page.getByRole("button", { name: "Remove sample.pdf" }).count(),
      0
    )
    checks += 2

    await prompt.fill("Stop this response.")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await page.getByRole("button", { name: "Stop", exact: true }).click()
    await page.getByText(/Response stopped/).waitFor()
    await page.waitForTimeout(1900)
    assert.equal(await responses.count(), 2)
    checks++

    await page.getByRole("combobox", { name: "Assistant task" }).click()
    await page
      .getByRole("option", { name: "Understand onboarding", exact: true })
      .click()
    await send(
      '<img src=x onerror="window.previewInjected=true"> Explain onboarding.'
    )
    assert.equal(await page.evaluate(() => window.previewInjected), undefined)
    assert.equal(await page.getByRole("log").locator('img[src="x"]').count(), 0)
    assert(
      (await responses.last().innerText()).includes(
        "not a check of your account"
      )
    )
    checks++

    await page
      .getByRole("button", { name: "New conversation", exact: true })
      .click()
    await page
      .getByRole("button", { name: "Keep conversation", exact: true })
      .click()
    assert.equal(await responses.count(), 3)
    await page.screenshot({
      path: path.join(output, "conversation-1440.png"),
      fullPage: true,
    })
    await page.evaluate(() => document.documentElement.classList.add("dark"))
    await page.screenshot({
      path: path.join(output, "conversation-dark-1440.png"),
      fullPage: true,
    })
    await page.evaluate(() => document.documentElement.classList.remove("dark"))
    await page.setViewportSize({ width: 320, height: 1000 })
    await noOverflow()
    await responses
      .last()
      .getByRole("button", { name: /View sources/ })
      .click()
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "sources-320.png"),
      fullPage: true,
    })
    await page.getByRole("button", { name: "Close", exact: true }).click()
    await page
      .getByRole("button", { name: "New conversation", exact: true })
      .click()
    await page
      .getByRole("button", { name: "Start new conversation", exact: true })
      .click()
    assert.equal(await responses.count(), 0)
    assert.equal(await prompt.inputValue(), "")
    checks += 2

    const pet = page.getByRole("img", {
      name: "Vimo, your orange VMIS companion",
    })
    assert((await pet.getAttribute("src")).endsWith(".svg"))
    await page.emulateMedia({ reducedMotion: "no-preference" })
    await page.getByRole("button", { name: "Say hello to Vimo" }).click()
    await page.waitForFunction(() =>
      document
        .querySelector('img[alt="Vimo, your orange VMIS companion"]')
        ?.getAttribute("src")
        ?.endsWith(".gif")
    )
    assert((await pet.getAttribute("src")).includes("vimo-greeting"))
    await page.waitForFunction(() => {
      const image = document.querySelector(
        'img[alt="Vimo, your orange VMIS companion"]'
      )
      return image?.complete && image.naturalWidth > 0
    })
    await page.waitForTimeout(4200)
    assert((await pet.getAttribute("src")).includes("vimo-idle."))
    await page.mouse.move(0, 0)
    await page.getByRole("button", { name: "Say hello to Vimo" }).hover()
    assert((await pet.getAttribute("src")).includes("vimo-idle."))
    checks++
    await page.getByRole("button", { name: "Say hello to Vimo" }).click()
    await page.waitForFunction(() =>
      document
        .querySelector('img[alt="Vimo, your orange VMIS companion"]')
        ?.getAttribute("src")
        ?.endsWith(".gif")
    )
    await page
      .getByRole("button", { name: "Pause companion animation" })
      .click()
    assert((await pet.getAttribute("src")).endsWith(".svg"))
    await page.getByRole("button", { name: "Say hello to Vimo" }).click()
    assert((await pet.getAttribute("src")).endsWith(".svg"))
    await page
      .getByRole("button", { name: "Enable companion animation" })
      .click()
    await page.emulateMedia({ reducedMotion: "reduce" })
    await page.waitForFunction(
      () =>
        document.querySelector('button[aria-label="Pause companion animation"]')
          ?.disabled
    )
    assert(
      await page
        .getByRole("button", { name: "Pause companion animation" })
        .isDisabled()
    )
    assert((await pet.getAttribute("src")).endsWith(".svg"))
    checks += 5

    // Distinct assets are tied to actual local UI states, not inferred from message text.
    await page.emulateMedia({ reducedMotion: "no-preference" })
    await page.waitForFunction(
      () =>
        !document.querySelector(
          'button[aria-label="Pause companion animation"]'
        )?.disabled
    )
    await prompt.fill("Show the working animation.")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await page.waitForFunction(() =>
      document
        .querySelector('[data-companion-state="working"] img')
        ?.getAttribute("src")
        ?.includes("vimo-working")
    )
    await page.getByRole("button", { name: "Stop", exact: true }).click()
    await page.waitForFunction(() =>
      document
        .querySelector('[data-companion-state="dismissed"] img')
        ?.getAttribute("src")
        ?.includes("vimo-stopped")
    )
    assert.equal(await responses.count(), 0)
    await send("Show the ready animation.")
    await page.waitForFunction(() =>
      document
        .querySelector('[data-companion-state="complete"] img')
        ?.getAttribute("src")
        ?.includes("vimo-idle.")
    )
    await page
      .getByRole("button", { name: "Pause companion animation" })
      .click()
    assert(
      (
        await page
          .locator('[data-companion-state="complete"] img')
          .getAttribute("src")
      ).endsWith(".svg")
    )
    checks += 4

    // The panel and full page share the same session while navigating the dashboard.
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto(`${web}/dashboard/notifications`, {
      waitUntil: "domcontentloaded",
    })
    const launcher = page.getByRole("button", { name: "Ask Vimo", exact: true })
    await launcher.click()
    const panel = page.getByRole("dialog", {
      name: "Vimo assistant",
      exact: true,
    })
    await panel.waitFor()
    assert(page.url().endsWith("/dashboard/notifications"))
    await prompt.fill("Keep this unsent message while I work.")
    // Desktop remains interactive outside the non-modal panel.
    await page.getByRole("link", { name: "Dashboard", exact: true }).click()
    await page.waitForURL("**/dashboard")
    await panel.waitFor()
    assert.equal(
      await prompt.inputValue(),
      "Keep this unsent message while I work."
    )
    await page.getByRole("button", { name: "Close Vimo", exact: true }).click()
    await panel.waitFor({ state: "hidden" })
    await launcher.click()
    assert.equal(
      await prompt.inputValue(),
      "Keep this unsent message while I work."
    )
    await send("Keep this conversation across pages.")
    await responses
      .first()
      .getByRole("button", { name: /Review draft/ })
      .click()
    await page
      .getByRole("textbox", { name: "Report draft" })
      .fill("Draft written in the Vimo panel.")
    await page.getByRole("button", { name: "Keep draft in session" }).click()

    await page.screenshot({
      path: path.join(output, "panel-1440.png"),
      fullPage: true,
      animations: "disabled",
    })
    await page
      .getByRole("link", { name: "Open full Vimo page", exact: true })
      .click()
    await page.waitForURL("**/dashboard/assistant")
    await heading.waitFor()
    assert.equal(await responses.count(), 1)
    await responses
      .first()
      .getByRole("button", { name: /Review draft/ })
      .click()
    assert.equal(
      await page.getByRole("textbox", { name: "Report draft" }).inputValue(),
      "Draft written in the Vimo panel."
    )
    await page.getByRole("button", { name: "Close", exact: true }).click()
    assert.equal(await launcher.count(), 0)
    await prompt.fill("Draft continues from the full page.")
    await page.getByRole("link", { name: "Dashboard", exact: true }).click()
    await page.waitForURL("**/dashboard")
    await launcher.click()
    await panel.waitFor()
    assert.equal(
      await prompt.inputValue(),
      "Draft continues from the full page."
    )
    assert.equal(await responses.count(), 1)
    await page.keyboard.press("Escape")
    await panel.waitFor({ state: "hidden" })
    await page.waitForFunction(
      () => document.activeElement?.getAttribute("aria-label") === "Ask Vimo"
    )
    checks += 8

    // On small screens the same entry opens a full-width, modal workspace.
    await page.setViewportSize({ width: 320, height: 740 })
    await launcher.click()
    await panel.waitFor()
    await noOverflow()
    const box = await panel.boundingBox()
    assert(box.width <= 320 && box.width >= 318)
    const composerBox = await prompt.boundingBox()
    assert(composerBox.y >= 0 && composerBox.y + composerBox.height <= 740)
    await page.getByRole("button", { name: "Context", exact: true }).click()
    await page.getByRole("heading", { name: "Task context" }).waitFor()
    await page.keyboard.press("Escape")
    await page
      .getByRole("heading", { name: "Task context" })
      .waitFor({ state: "hidden" })
    assert(
      await panel.isVisible(),
      "Closing nested context must keep Vimo open"
    )
    await page.screenshot({
      path: path.join(output, "panel-320.png"),
      fullPage: true,
      animations: "disabled",
    })
    await page.getByRole("button", { name: "Close Vimo", exact: true }).click()
    await panel.waitFor({ state: "hidden" })
    await noOverflow()
    checks += 5
    grantedPermissions = ["gnh_pillars.read"]
    await page.goto(`${web}/dashboard/gnh-pillars`, {
      waitUntil: "domcontentloaded",
    })
    await page
      .getByRole("heading", { name: "GNH Pillars", exact: true })
      .waitFor()
    await launcher.waitFor()
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "header-catalog-320.png"),
      fullPage: true,
      animations: "disabled",
    })
    assert(
      requests.every(
        (request) =>
          request.method === "GET" || request.endpoint.endsWith("/auth/refresh")
      ),
      "Unexpected application mutation"
    )
    assert.equal(errors.length, 0, errors.join("\n"))
    fs.writeFileSync(
      path.join(output, "results.json"),
      JSON.stringify({ checks, errors, requests }, null, 2)
    )
    console.log(
      JSON.stringify({ checks, errors, screenshots: output }, null, 2)
    )
    await context.close()
  } finally {
    await browser.close()
  }
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
