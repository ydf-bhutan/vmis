// Run server/.venv/Scripts/python -m scripts.preview_emails from server/ first.
// Browser rendering checks only; this does not emulate Gmail/Outlook sanitization.
const fs = require("node:fs")
const path = require("node:path")
const assert = require("node:assert/strict")
const { chromium } = require("@playwright/test")
const directory = path.resolve(__dirname, "../../server/tmp/email-previews")
const manifest = JSON.parse(
  fs.readFileSync(path.join(directory, "manifest.json"), "utf8")
)
const screenshots = new Set([
  "verification-code",
  "account-invitation",
  "password-reset",
  "coordinator-application-revision-requested",
  "coordinator-application-review-required",
  "event-notification",
  "event-attendance-scan-reminder",
  "event-cancelled",
  "certificate-ready",
  "system-notification",
])

async function main() {
  const browser = await chromium.launch({ channel: "chrome", headless: true })
  let checks = 0
  try {
    for (const width of [320, 768, 1440]) {
      const context = await browser.newContext({
        viewport: { width, height: 900 },
        reducedMotion: "reduce",
      })
      await context.route("**/*", (route) => route.abort())
      const page = await context.newPage()
      for (const item of manifest) {
        await page.setContent(
          fs.readFileSync(path.join(directory, `${item.name}.html`), "utf8")
        )
        assert.equal(
          await page.getByRole("heading", { level: 1 }).textContent(),
          item.title
        )
        const geometry = await page.evaluate(() => ({
          overflow: document.documentElement.scrollWidth > innerWidth,
          badUrls: Array.from(document.querySelectorAll("a")).some(
            (link) =>
              !["https:", "http:", "mailto:", "tel:"].includes(link.protocol)
          ),
          active: document.querySelectorAll("script,form,input,button,iframe")
            .length,
          badImages: Array.from(document.images).some(
            (image) =>
              !image.src.startsWith("data:image/png") ||
              !image.alt ||
              !image.naturalWidth
          ),
          recordId: /[0-9a-f]{8}-[0-9a-f]{4}-/.test(document.body.innerText),
          cardWidth: document
            .querySelector("table table")
            .getBoundingClientRect().width,
        }))
        assert(!geometry.overflow, `${item.name} overflowed at ${width}px`)
        assert(
          !geometry.badUrls && geometry.active === 0,
          `${item.name} has unsupported/active content`
        )
        assert(
          !geometry.badImages,
          `${item.name} has a missing, remote or unlabelled image`
        )
        assert(!geometry.recordId, `${item.name} shows a record ID`)
        assert(
          geometry.cardWidth <= 682,
          `${item.name} is wider than the shared email shell`
        )
        if (item.name === "verification-code") {
          const code = page.locator('span[dir="ltr"]')
          assert.equal(await code.textContent(), "001234")
          await code.evaluate((element) => {
            const range = document.createRange()
            range.selectNodeContents(element)
            const selection = window.getSelection()
            selection.removeAllRanges()
            selection.addRange(range)
          })
          assert.equal(
            await page.evaluate(() => window.getSelection().toString()),
            "001234"
          )
          await page.evaluate(() => window.getSelection().removeAllRanges())
        }
        if (screenshots.has(item.name))
          await page.screenshot({
            path: path.join(directory, `${item.name}-${width}.png`),
            fullPage: true,
          })
        checks++
      }
      // Inline-only fallback approximates clients that strip style blocks.
      await page.setContent(
        fs
          .readFileSync(path.join(directory, "verification-code.html"), "utf8")
          .replace(/<style>[\s\S]*?<\/style>/, "")
      )
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth
        ),
        "Inline OTP layout overflowed"
      )
      checks++
      await context.close()
    }
  } finally {
    await browser.close()
  }
  console.log(
    `${checks} synthetic email rendering checks passed at 320, 768 and 1440px.`
  )
}
main().catch((error) => {
  console.error(error)
  process.exitCode = 1
})
