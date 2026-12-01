// Browser fixture: synthetic authentication, settings and model responses only.
const assert = require("node:assert/strict")
const fs = require("node:fs")
const path = require("node:path")
const { chromium } = require("@playwright/test")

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
  const chatRequests = []
  const shortlistId = "2d5b8dc3-c85c-4217-a3a9-28af41be045a"
  const run = {
    id: "6b5d7c9e-71e6-4c89-9192-48fa7ed8039e",
    method: "draw",
    eligible_count: 3,
    selected_count: 2,
    capacity: 2,
    applied_at: "2026-11-29T09:00:00Z",
  }
  let selectionSaved = false
  const shortlistPrompt = "Pick two volunteers with 20 verified hours."
  const conversations = new Map()
  function saveShortlistStep(ref, prompt, answer, details, hidePrompt = false) {
    assert(ref)
    const conversation = conversations.get(ref.conversation_id)
    assert(conversation)
    conversation.turns.push({
      id: ref.turn_id, prompt, answer, status: "complete",
      capability: "volunteer_shortlisting",
      shortlist: { id: shortlistId, ...details },
      hide_prompt: hidePrompt,
    })
  }
  let checks = 0
  let failNext = false
  const markdownAnswer =
    "Hello **from Vimo**\n\n| Item | Details |\n| --- | --- |\n| A | " +
    "verylongvalue".repeat(25) +
    " |\n\n```text\n" +
    "long-code-line".repeat(25) +
    "\n```"
  let permissions = ["assistant.settings.read", "assistant.settings.update"]
  let settings = {
    version: 0,
    provider: "openai",
    model: "gpt-4.1-mini",
    enabled: false,
    configured: true,
    api_key_configured: false,
    api_key_saved: false,
    updated_at: null,
    providers: [
      {
        provider: "openai",
        model: "gpt-4.1-mini",
        api_key_saved: false,
        api_key_configured: false,
      },
    ],
  }
  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: "reduce",
    })
    await context.route("**/api/v1/**", async (route) => {
      const request = route.request()
      const endpoint = new URL(request.url()).pathname
      const headers = {
        "access-control-allow-origin": web,
        "access-control-allow-credentials": "true",
        "access-control-allow-headers": "authorization,content-type",
        "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
      }
      if (request.method() === "OPTIONS")
        return route.fulfill({ status: 204, headers })
      if (endpoint.endsWith("/assistant/chat/stream")) {
        const input = request.postDataJSON()
        chatRequests.push(input)
        const conversation = conversations.get(input.conversation_id) ?? {
          id: input.conversation_id,
          title: input.content,
          turns: [],
        }
        conversation.turns.push({
          id: input.turn_id,
          prompt: input.content,
          answer: failNext ? null : markdownAnswer,
          status: failNext ? "interrupted" : "complete",
          capability:
            input.content === shortlistPrompt ? "volunteer_shortlisting" : null,
        })
        conversations.set(conversation.id, conversation)
        const frames = failNext
          ? 'event: start\ndata: {}\n\nevent: delta\ndata: {"text":"Partial"}\n\nevent: error\ndata: {"message":"Provider unavailable"}\n\n'
          : `event: start\ndata: {}\n\nevent: thinking\ndata: {"text":"Considering the request"}\n\nevent: delta\ndata: ${JSON.stringify({ text: markdownAnswer.slice(0, 12) })}\n\nevent: delta\ndata: ${JSON.stringify({ text: markdownAnswer.slice(12) })}\n\n${input.content === shortlistPrompt ? `event: capability\ndata: {"name":"volunteer_shortlisting"}\n\n` : ""}event: done\ndata: {}\n\n`
        failNext = false
        return route.fulfill({
          status: 200,
          headers,
          contentType: "text/event-stream",
          body: frames,
        })
      }
      let data = []
      const savedChat = endpoint.match(
        /\/assistant\/conversations\/([^/]+)(\/turns)?$/
      )
      if (endpoint.endsWith("/assistant/conversations")) {
        data = {
          items: [...conversations.values()].map(({ id, title }) => ({
            id,
            title,
          })),
          next_cursor: null,
        }
      } else if (savedChat && request.method() === "DELETE") {
        assert(conversations.delete(savedChat[1]))
        return route.fulfill({ status: 204, headers })
      } else if (savedChat) {
        const { turns } = conversations.get(savedChat[1])
        const before = new URL(request.url()).searchParams.get("before")
        const end = before === null ? turns.length : Number(before) - 1
        const begin = Math.max(0, end - 2)
        data = {
          items: turns.slice(begin, end),
          next_before: begin ? begin + 1 : null,
        }
      } else if (endpoint.endsWith("/auth/refresh"))
        data = { access_token: "synthetic-token", token_type: "bearer" }
      else if (endpoint.endsWith("/auth/me"))
        data = {
          id: "00000000-0000-4000-8000-000000000001",
          username: "preview-user",
          email: "preview@example.test",
          first_name: "Preview",
          status: "ACTIVE",
          permissions,
        }
      else if (endpoint.endsWith("/me/service-hours"))
        data = { badges: [], records: [], total_verified_hours: 0 }
      else if (endpoint.endsWith("/volunteer-shortlists")) {
        data = [{ id: shortlistId, name: "Response team" }]
      } else if (endpoint.endsWith(`/volunteer-shortlists/${shortlistId}`)) {
        data = {
          id: shortlistId,
          name: "Response team",
          status: "ACTIVE",
          purpose: "",
          version: selectionSaved ? 2 : 1,
          volunteer_count: selectionSaved ? 2 : 0,
          selection: selectionSaved ? run : null,
        }
      } else if (endpoint.endsWith("/interpret")) {
        const { hours_bound, request: criteriaRequest, conversational, history, reply_text, hide_history_prompt } = request.postDataJSON()
        assert.equal(conversational, true)
        data = criteriaRequest === "Add maximum age limit to 24"
          ? { outcome: "match", min_hours: "20", method: "draw", capacity: 2, additional_criteria: { max_age: "24" } }
          : hours_bound
          ? { outcome: "match", min_hours: "20", method: "draw", capacity: 2 }
          : {
              outcome: "clarify",
              hours_to_clarify: "20",
              question: "How should I apply 20 verified hours?",
            }
        saveShortlistStep(history, reply_text ?? criteriaRequest, data.question ?? "Shortlist criteria updated.", {
          kind: "criteria", intent: data.outcome === "match" ? data : undefined,
        }, hide_history_prompt)
      } else if (endpoint.endsWith("/selection/preview")) {
        assert.equal(request.postDataJSON().criteria.min_hours, "20")
        data = {
          digest: "preview",
          eligible_count: 3,
          selected_count: 2,
          criteria_labels: { min_hours: "20" },
        }
        saveShortlistStep(request.postDataJSON().history, "Preview selection", "3 eligible, 2 selected, 1 waitlisted.", {
          kind: "preview", labels: data.criteria_labels,
        })
      } else if (endpoint.endsWith("/selection/apply")) {
        assert.equal(request.postDataJSON().preview_digest, "preview")
        selectionSaved = true
        data = run
        saveShortlistStep(request.postDataJSON().history, "Run selection", "Selection saved.", { kind: "selection", run })
      } else if (endpoint.endsWith("/selection/results")) {
        data = [
          { position: 1, name: "Synthetic Volunteer", username: "fixture" },
        ]
      } else if (endpoint.endsWith("/selection/report")) {
        return route.fulfill({
          status: 200,
          headers,
          contentType: "application/pdf",
          body: "%PDF-1.4 synthetic report",
        })
      } else if (endpoint.endsWith("/notifications/unread-count"))
        data = { count: 0 }
      else if (endpoint.endsWith("/me/onboarding-status"))
        data = {
          account: { created: true, email_verified: true },
          volunteer: {
            volunteer_role: false,
            blocking_reasons: [],
            consent_status: null,
            organization_membership_status: null,
            eligible_for_participation: false,
          },
        }
      else if (endpoint.endsWith("/admin/assistant-settings")) {
        if (request.method() === "PUT") {
          const { api_key, edit_provider, edit_model, activate, ...changes } =
            request.postDataJSON()
          const previous = settings.providers.find(
            (item) => item.provider === edit_provider
          )
          const item = {
            provider: edit_provider,
            model: edit_model,
            api_key_saved: Boolean(api_key) || Boolean(previous?.api_key_saved),
            api_key_configured:
              Boolean(api_key) || Boolean(previous?.api_key_configured),
          }
          settings = {
            ...settings,
            ...changes,
            ...(activate
              ? {
                  provider: edit_provider,
                  model: edit_model,
                  api_key_saved: item.api_key_saved,
                  api_key_configured: item.api_key_configured,
                }
              : {}),
            providers: [
              ...settings.providers.filter(
                (entry) => entry.provider !== edit_provider
              ),
              item,
            ],
            version: settings.version + 1,
          }
        }
        data = settings
      } else if (endpoint.endsWith("/notifications/stream"))
        return route.fulfill({
          status: 404,
          headers,
          contentType: "application/json",
          body: "{}",
        })
      return route.fulfill({
        status: 200,
        headers,
        contentType: "application/json",
        body: JSON.stringify({
          ...envelope(data),
          meta: {
            page: 1,
            page_size: 20,
            total_items: 0,
            total_pages: 1,
            has_next: false,
            has_previous: false,
            next_cursor: null,
            has_more: false,
            limit: 20,
          },
        }),
      })
    })
    const page = await context.newPage()
    page.setDefaultTimeout(20000)
    page.setDefaultNavigationTimeout(120000)
    page.on("pageerror", (error) => errors.push(error.message))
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
        "horizontal overflow"
      )
      checks++
    }
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: width === 320 ? 740 : 900 })
      await page.goto(`${web}/dashboard/assistant`, {
        waitUntil: "domcontentloaded",
        timeout: 120000,
      })
      await page
        .getByRole("heading", { name: "How can I help today?" })
        .waitFor({ timeout: 30000 })
        .catch(async (error) => {
          await page.screenshot({ path: path.join(output, "chat-failure.png") })
          console.error(
            "Page state:",
            page.url(),
            (await page.locator("body").innerText()).slice(0, 1000),
            errors
          )
          throw error
        })
      assert.equal(
        await page.getByRole("button", { name: "Event context" }).count(),
        0
      )
      assert(
        await page
          .getByRole("button", { name: "Send", exact: true })
          .isDisabled()
      )
      await noOverflow()
      await page.screenshot({
        path: path.join(output, `chat-welcome-${width}.png`),
        fullPage: true,
      })
    }

    await prompt.fill("Hello")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await responses.first().locator("strong").getByText("from Vimo").waitFor()
    assert.equal(await responses.first().getByRole("table").count(), 1)
    await page.setViewportSize({ width: 320, height: 740 })
    await noOverflow()
    await page.getByRole("button", { name: "Conversation history" }).click()
    await page.getByRole("button", { name: "Hello", exact: true }).waitFor()
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "chat-history-320.png"),
      animations: "disabled",
    })
    await page.keyboard.press("Escape")
    await page.screenshot({
      path: path.join(output, "chat-markdown-320.png"),
      fullPage: true,
    })
    await page.setViewportSize({ width: 1440, height: 900 })
    await responses.first().getByRole("button", { name: "Thinking" }).click()
    await responses.first().getByText("Considering the request").waitFor()
    assert.equal(chatRequests[0].content, "Hello")
    assert.equal(chatRequests[0].create, true)
    checks += 2
    failNext = true
    await prompt.fill("Another question")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await page.getByText("Provider unavailable").waitFor()
    await page.getByRole("button", { name: "Retry", exact: true }).click()
    await responses.last().locator("strong").getByText("from Vimo").waitFor()
    assert.equal(chatRequests[2].content, "Another question")
    assert.equal(
      chatRequests[2].conversation_id,
      chatRequests[0].conversation_id
    )
    assert.equal(chatRequests[2].create, false)
    assert.notEqual(chatRequests[2].turn_id, chatRequests[1].turn_id)
    checks += 2
    await page
      .getByRole("button", { name: "New conversation", exact: true })
      .click()
    assert.equal(await responses.count(), 0)
    const workspaceBeforeHistory = await page
      .getByRole("region", { name: "Vimo workspace" })
      .boundingBox()
    await page.getByRole("button", { name: "Conversation history" }).click()
    const workspaceWithHistory = await page
      .getByRole("region", { name: "Vimo workspace", includeHidden: true })
      .boundingBox()
    assert.equal(workspaceWithHistory.x, workspaceBeforeHistory.x)
    assert.equal(workspaceWithHistory.width, workspaceBeforeHistory.width)
    await page
      .getByRole("dialog", { name: "Conversations" })
      .getByRole("button", { name: "Hello", exact: true })
      .click()
    await page.getByRole("button", { name: "Load earlier messages" }).click()
    assert.equal(await responses.count(), 3)
    await prompt.fill("Unsent draft")
    await page
      .getByRole("button", { name: "New conversation", exact: true })
      .click()
    await page
      .getByRole("button", { name: "Keep conversation", exact: true })
      .click()
    assert.equal(await prompt.inputValue(), "Unsent draft")
    await page
      .getByRole("button", { name: "New conversation", exact: true })
      .click()
    await page
      .getByRole("button", { name: "Start new conversation", exact: true })
      .click()
    assert.equal(await responses.count(), 0)
    checks += 2

    await page.goto(`${web}/dashboard/assistant-settings`, {
      waitUntil: "domcontentloaded",
    })
    await page.getByRole("heading", { name: "Vimo settings" }).waitFor()
    await page.getByRole("combobox", { name: "Configure provider" }).click()
    await page.getByRole("option", { name: "Google Gemini" }).click()
    await page.getByRole("textbox", { name: "Model" }).fill("gemini-test-model")
    await page.getByLabel("API key").fill("synthetic-browser-key")
    await page.getByRole("switch", { name: "Enable Vimo chat" }).click()
    await page.getByRole("button", { name: "Save settings" }).click()
    await page.getByText("Vimo settings saved.").waitFor()
    assert.equal(settings.provider, "openai")
    assert.equal(
      settings.providers.find((item) => item.provider === "gemini").model,
      "gemini-test-model"
    )
    await page.getByRole("combobox", { name: "Configure provider" }).click()
    await page.getByRole("option", { name: "Google Gemini" }).click()
    assert.equal(
      await page.getByRole("textbox", { name: "Model" }).inputValue(),
      "gemini-test-model"
    )
    await page
      .getByRole("button", { name: "Save and use this provider" })
      .click()
    await page.waitForFunction(() =>
      document.body.textContent.includes("Active provider: Google Gemini")
    )
    assert.equal(settings.provider, "gemini")
    assert.equal(settings.model, "gemini-test-model")
    assert.equal(settings.enabled, true)
    assert.equal(settings.api_key_saved, true)
    assert.equal(await page.getByLabel("API key").inputValue(), "")
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "settings-1440.png"),
      fullPage: true,
    })
    await page.setViewportSize({ width: 320, height: 740 })
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "settings-320.png"),
      fullPage: true,
    })
    await page.setViewportSize({ width: 1440, height: 900 })
    checks += 3

    await page.goto(`${web}/dashboard/notifications`, {
      waitUntil: "domcontentloaded",
    })
    const launcher = page.getByRole("button", { name: "Ask Vimo", exact: true })
    await launcher.click()
    const panel = page.getByRole("dialog", { name: "Vimo assistant" })
    await panel.waitFor()
    await prompt.fill("Keep this message")
    await page.addStyleTag({ content: "nextjs-portal { pointer-events: none !important; }" })
    await page.getByRole("button", { name: "Close Vimo" }).click()
    await panel.waitFor({ state: "hidden" })
    await launcher.click()
    assert.equal(await prompt.inputValue(), "Keep this message")
    await page.setViewportSize({ width: 320, height: 740 })
    await page.getByRole("button", { name: "Close Vimo" }).click()
    await panel.waitFor({ state: "hidden" })
    await launcher.click()
    await panel.waitFor()
    await page.waitForFunction(
      (element) => {
        const width = element.getBoundingClientRect().width
        return width >= 318 && width <= 320
      },
      await panel.elementHandle()
    )
    await noOverflow()
    const panelWidth = (await panel.boundingBox()).width
    assert(panelWidth <= 321, `Mobile Vimo panel is ${panelWidth}px wide`)
    await panel.getByRole("button", { name: "Conversation history" }).click()
    const historyDialog = page.getByRole("dialog", { name: "Conversations" })
    await historyDialog
      .getByRole("button", { name: "Hello", exact: true })
      .waitFor()
    await historyDialog
      .getByRole("button", { name: "Actions for Hello" })
      .click()
    await page.getByRole("menuitem", { name: "Delete conversation" }).click()
    await page
      .getByRole("alertdialog", { name: "Delete this conversation?" })
      .getByRole("button", { name: "Delete conversation" })
      .click()
    await historyDialog
      .getByText("Your conversations will appear here.")
      .waitFor()
    await historyDialog.getByRole("button", { name: "Close" }).click()
    await historyDialog.waitFor({ state: "hidden" })
    assert.equal(await prompt.inputValue(), "Keep this message")
    await page.screenshot({
      path: path.join(output, "chat-panel-320.png"),
      fullPage: true,
    })
    checks += 2

    permissions = ["assistant.settings.read"]
    await page.goto(`${web}/dashboard/assistant-settings`, {
      waitUntil: "domcontentloaded",
    })
    await page.getByRole("textbox", { name: "Model" }).waitFor()
    assert(await page.getByRole("textbox", { name: "Model" }).isDisabled())
    assert.equal(
      await page.getByRole("button", { name: "Save settings" }).count(),
      0
    )
    permissions = []
    await page.goto(`${web}/dashboard/assistant-settings`, {
      waitUntil: "domcontentloaded",
    })
    await page.waitForTimeout(500)
    assert.equal(await page.getByRole("textbox", { name: "Model" }).count(), 0)
    permissions = ["volunteers.read_all", "hours.read"]
    await page.goto(`${web}/dashboard/assistant`, {
      waitUntil: "domcontentloaded",
    })
    await prompt.fill(shortlistPrompt)
    await page.getByRole("button", { name: "Send", exact: true }).click()
    const capability = page.getByRole("region", {
      name: "Volunteer shortlisting",
    })
    await capability
      .getByRole("button", { name: "Response team", exact: true })
      .click()
    const workflow = capability.getByRole("region", {
      name: "Vimo shortlist search",
    })
    assert.equal(await page.getByRole("textbox", { name: "Your message" }).count(), 1)
    assert.equal(await workflow.getByRole("textbox", { name: "Shortlist criteria" }).count(), 0)
    await workflow.getByRole("button", { name: "At least 20 hours" }).waitFor().catch(async (error) => {
      console.error("Shortlisting state:", await capability.innerText())
      throw error
    })
    await prompt.fill("At least 20 hours")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await workflow.getByRole("button", { name: "Review selection" }).click()
    await workflow.getByRole("button", { name: "Preview selection" }).click()
    assert.equal(selectionSaved, false)
    await workflow.getByRole("button", { name: "Run selection" }).click()
    await workflow.getByText("Synthetic Volunteer").waitFor()
    const download = page.waitForEvent("download")
    await workflow
      .getByRole("button", { name: "Download selection PDF" })
      .click()
    assert.equal(
      (await download).suggestedFilename(),
      `volunteer-selection-${run.id}.pdf`
    )
    await prompt.fill("Add maximum age limit to 24")
    await page.getByRole("button", { name: "Send", exact: true }).click()
    await workflow.getByText("Maximum age", { exact: true }).waitFor()
    const header = capability.getByRole("heading", { name: "Response team" })
    const message = workflow.getByText("Add maximum age limit to 24")
    assert.equal(await header.evaluate((element) => element.parentElement.contains(element.closest("section").querySelector('[role="log"]'))), false)
    assert(await message.isVisible())
    assert(page.url().endsWith("/dashboard/assistant"))
    await noOverflow()
    await page.screenshot({
      path: path.join(output, "chat-shortlisting-320.png"),
      animations: "disabled",
    })
    await page.reload({ waitUntil: "domcontentloaded" })
    await page.getByRole("button", { name: /conversation history/i }).click()
    await page.getByText(shortlistPrompt, { exact: true }).click()
    await page.getByText("Add maximum age limit to 24", { exact: true }).waitFor()
    await page.getByText("Maximum age", { exact: true }).waitFor()
    await page.getByRole("button", { name: "Download selection PDF" }).waitFor()
    checks++
    assert.equal(errors.length, 0, errors.join("\n"))
    checks++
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
