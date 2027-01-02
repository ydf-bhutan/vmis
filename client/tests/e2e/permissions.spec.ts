import { expect, test, type Page, type TestInfo } from "@playwright/test"

import {
  accountEmail,
  apiResponse,
  dataFrom,
  requestAs,
  scenarioName,
  signIn,
  type Actor,
} from "./support"

const everyone = ["Dashboard", "Notifications"]
const reading = ["Announcements", "Resource Library"]
const personal = [
  "My Organizations / Institutions",
  "My coordinator applications",
  "My Skills & Achievements",
]
const joining = ["Discover Events", "My Participation"]
const lists = [
  "SDGs",
  "GNH Pillars",
  "Focus Areas",
  "Skills",
  "Qualifications",
  "Occupations",
  "Event Types",
  "Badge & Milestone Rules",
  "Locations",
  "Resource Categories",
  "View all",
]
const coordinating = [
  ...everyone,
  "Vimo Assistant",
  ...personal,
  "Service Progress",
  "Volunteers",
  "Organizations / Institutions",
  ...joining,
  "Manage Events",
  "Event Calendar",
  ...lists,
  "Skills & Achievements",
  "Consent Verification",
  "Membership Requests",
  ...reading,
  "My public coordinator profile",
  "My Testimonials",
  "Feedback",
  "Programme reports",
  "Event reports",
  "Report submissions",
]

/** Pages each role must not open, including ones a menu never links to. */
const roles: { actor: Actor; menu: string[]; blocked: string[] }[] = [
  {
    actor: "viewer",
    menu: [
      ...everyone,
      "Vimo Assistant",
      ...personal,
      ...joining,
      ...reading,
      "Feedback",
    ],
    blocked: ["/users", "/events", "/volunteers", "/volunteer-progress"],
  },
  {
    actor: "volunteer",
    menu: [
      ...everyone,
      "Vimo Assistant",
      ...personal,
      "Service Progress",
      ...joining,
      ...reading,
      "My Testimonials",
      "Feedback",
    ],
    blocked: ["/events", "/volunteers", "/reports", "/resources/new"],
  },
  {
    actor: "coordinator",
    menu: coordinating,
    blocked: [
      "/users",
      "/coordinators",
      "/reports/clusters",
      "/audit-logs",
      "/skills/new",
    ],
  },
  {
    actor: "dzongkhag",
    menu: [
      ...coordinating,
      "Coordinators",
      "User Accounts",
      "Roles & Permissions",
    ],
    // Area review of Organization / Institution requests is off by default.
    blocked: [
      "/organization-requests",
      "/reports/dzongkhags",
      "/roles-permissions/new",
      "/coordinator-applications",
    ],
  },
  {
    actor: "staff",
    menu: [
      ...coordinating.filter(
        (label) =>
          ![
            ...personal,
            "My Testimonials",
            "My public coordinator profile",
          ].includes(label)
      ),
      "Knowledge Base",
      "Testimonials",
      "Coordinators",
      "Certificate Requests",
      "Achievement Categories",
      "Organization / Institution Types",
      "Organization / Institution Requests",
      "Coordinator Applications",
      "Volunteer Applications",
      "User Accounts",
      "Roles & Permissions",
      "Audit Logs",
      "Certificate Templates",
      "Issued Certificates",
      "Audit Log Settings",
      "Email Settings",
      "Vimo Settings",
      "Onboarding Settings",
      "Event Settings",
      "Report routing",
      "Skills & Achievement Verification",
    ],
    // An Administrator has no report of their own to prepare.
    blocked: ["/reports/mine"],
  },
]

/** Requests the server refused. A page a person may open must cause none. */
function watchRefusals(page: Page) {
  const refused: string[] = []
  page.on("response", (response) => {
    if (response.status() === 403)
      refused.push(
        `${response.request().method()} ${new URL(response.url()).pathname}`
      )
  })
  return refused
}

async function openMenu(page: Page) {
  const menu = page.getByRole("list", { name: "Workspace navigation" })
  const toggle = page.getByRole("button", { name: "Toggle Sidebar" }).first()
  await toggle.waitFor()
  if ((page.viewportSize()?.width ?? 1280) < 768) await toggle.click()
  await menu.waitFor()
  const closed = menu.locator('button[aria-expanded="false"]')
  while (await closed.count()) await closed.first().click()
  return page.locator('[data-sidebar="content"]')
}

async function expectMenu(page: Page, labels: string[]) {
  const menu = await openMenu(page)
  await expect(async () => {
    const shown = await menu.getByRole("link").allInnerTexts()
    expect(shown.map((label) => label.trim()).sort()).toEqual(
      [...labels].sort()
    )
  }).toPass({ timeout: 15_000 })
}

function refusal(page: Page) {
  return page.getByRole("heading", {
    name: "You don't have access to this page",
  })
}

async function expectBlocked(page: Page, paths: string[]) {
  for (const path of paths) {
    await page.goto(`/dashboard${path}`)
    await expect(refusal(page), path).toBeVisible()
  }
}

for (const { actor, menu, blocked } of roles)
  test(`the ${actor} role sees its own menu and cannot open other pages`, async ({
    page,
  }, info) => {
    const refused = watchRefusals(page)
    await signIn(page, info, actor)
    await page.goto("/dashboard")
    await expectMenu(page, menu)
    await expectBlocked(page, blocked)
    expect(refused).toEqual([])
  })

async function startWith(page: Page, info: TestInfo, actor: Actor) {
  const refused = watchRefusals(page)
  const headers = await signIn(page, info, actor)
  await page.goto("/dashboard")
  return { refused, headers }
}

test("a person who only approves events approves one and changes nothing else", async ({
  page,
}, info) => {
  const { refused } = await startWith(page, info, "event-approver")
  await expectMenu(page, [
    ...everyone,
    "Manage Events",
    "Event Calendar",
    ...reading,
    "Event reports",
  ])
  await expect(page.getByRole("button", { name: "Ask Vimo" })).toHaveCount(0)

  const title = scenarioName("E2E Waiting for approval", info)
  await page.goto("/dashboard/events")
  await page.getByRole("tab", { name: "All events" }).click()
  await expect(page.getByText("Add events", { exact: true })).toHaveCount(0)
  await page.getByRole("button", { name: `Actions for ${title}` }).click()
  // Wait for the menu to open. Until then nothing in it can be missing or closed.
  await expect(
    page.getByRole("menuitem", { name: "Approve event" })
  ).toBeVisible()
  await expect(
    page.getByRole("menuitem", { name: /edit|delete|cancel/i })
  ).toHaveCount(0)
  await expect(async () => {
    await page.keyboard.press("Escape")
    await expect(page.getByRole("menu")).toHaveCount(0, { timeout: 1_000 })
  }).toPass({ timeout: 15_000 })
  await page.getByRole("link", { name: title, exact: true }).click()
  await page.waitForURL(/\/dashboard\/events\/[\da-f-]+$/)
  await expect(page.getByText("Plant trees together.")).toBeVisible()
  await page.getByRole("button", { name: "Approve event" }).click()
  const dialog = page.getByRole("alertdialog").or(page.getByRole("dialog"))
  await dialog.getByLabel("Approval note *").fill("Ready to publish.")
  await dialog.getByRole("button", { name: "Approve event" }).click()
  // It is no longer waiting, so a person who only approves returns to the list.
  await page.waitForURL(/\/dashboard\/events$/)
  await page.getByRole("tab", { name: "All events" }).click()
  await expect(page.getByRole("table")).toBeVisible()
  await expect(
    page.getByRole("link", { name: title, exact: true })
  ).toHaveCount(0)

  await expectBlocked(page, [
    "/events/new",
    "/feedback",
    "/assistant",
    "/my-coordinator-applications",
    "/users",
  ])
  expect(refused).toEqual([])
})

test("a person who only manages feedback reads and exports it", async ({
  page,
}, info) => {
  const { refused } = await startWith(page, info, "feedback-manager")
  await expectMenu(page, [...everyone, ...reading, "Feedback"])
  await page.goto("/dashboard/feedback")
  await expect(
    page.getByRole("heading", { name: "Feedback responses" })
  ).toBeVisible()
  await page.getByRole("tab", { name: "Manage questions" }).click()
  await expect(
    page.getByRole("button", { name: /add question/i })
  ).toBeVisible()
  await page.getByRole("tab", { name: "Summary" }).click()
  await page.getByRole("button", { name: "Export", exact: true }).click()
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("menuitem", { name: /csv/i }).click(),
  ])
  expect(download.suggestedFilename()).toMatch(/\.csv$/)
  await expectBlocked(page, ["/users", "/events", "/resources/new"])
  expect(refused).toEqual([])
})

test("a person who only manages resources publishes one", async ({
  page,
}, info) => {
  const { refused } = await startWith(page, info, "librarian")
  await expectMenu(page, [...everyone, ...reading])
  const name = scenarioName("E2E Librarian guide", info)
  await page.goto("/dashboard/resources")
  await page.getByText("New Resource", { exact: true }).click()
  await page.getByRole("textbox", { name: "Resource name *" }).fill(name)
  await page.getByRole("combobox", { name: "Category" }).click()
  await page.getByRole("option", { name: "E2E Guides" }).click()
  await page.getByRole("radio", { name: "YouTube video" }).click()
  await page
    .getByRole("textbox", { name: "YouTube video link *" })
    .fill("https://www.youtube.com/watch?v=Nj2U6rhnucI")
  await page.getByRole("radio", { name: "Public", exact: true }).click()
  const [published] = await Promise.all([
    apiResponse(page, "POST", "/resources"),
    page.getByRole("button", { name: "Publish resource", exact: true }).click(),
  ])
  await dataFrom(published, 201)
  await expectBlocked(page, [
    "/resource-categories",
    "/announcements/new",
    "/feedback",
  ])
  expect(refused).toEqual([])
})

test("a person who only views accounts can open one but not change it", async ({
  page,
}, info) => {
  const { refused, headers } = await startWith(page, info, "account-viewer")
  await expectMenu(page, [...everyone, ...reading, "User Accounts"])
  const email = accountEmail(info, "trainee")
  await page.goto("/dashboard/users")
  await page.getByLabel("Search users").fill(email)
  const row = page.getByRole("row").filter({ hasText: email })
  await expect(row).toBeVisible()
  await expect(page.getByText("Invite user", { exact: true })).toHaveCount(0)
  await row.getByRole("button", { name: /^Actions for/ }).click()
  await expect(page.getByRole("menuitem")).toHaveText(["View details"])
  await page.getByRole("menuitem", { name: "View details" }).click()
  await page.waitForURL(/\/dashboard\/users\/[\da-f-]+$/)
  await expect(page.getByText(email).first()).toBeVisible()
  await expect(
    page.getByRole("button", { name: /edit|delete|deactivate|suspend/i })
  ).toHaveCount(0)
  const id = new URL(page.url()).pathname.split("/").at(-1)
  expect(refused).toEqual([])
  expect(
    (await requestAs(page.request, "DELETE", `/users/${id}`, headers)).status()
  ).toBe(403)
  await expectBlocked(page, ["/users/new", "/roles-permissions", "/volunteers"])
})

test("removing a permission from a role takes the feature away", async ({
  page,
  browser,
}, info) => {
  const name = scenarioName("E2E Trainee helper", info)
  await signIn(page, info, "staff")
  await page.goto("/dashboard/roles-permissions/new")
  await page.getByRole("textbox", { name: "Role Name" }).fill(name)
  const search = page.getByRole("textbox", { name: "Search permissions" })
  for (const permission of ["View user accounts", "Manage feedback"]) {
    await search.fill(permission)
    await page.getByRole("checkbox", { name: permission, exact: true }).click()
  }
  const [created] = await Promise.all([
    apiResponse(page, "POST", "/roles"),
    page.getByRole("button", { name: "Create Role", exact: true }).click(),
  ])
  const { id } = await dataFrom<{ id: string }>(created, 201)

  const email = accountEmail(info, "trainee")
  await page.goto("/dashboard/users")
  await page.getByLabel("Search users").fill(email)
  await page
    .getByRole("row")
    .filter({ hasText: email })
    .getByRole("button", { name: /^Actions for/ })
    .click()
  await page.getByRole("menuitem", { name: "Edit details" }).click()
  await page.getByRole("combobox", { name: "Assigned role" }).click()
  await page.getByRole("option", { name, exact: true }).click()
  await page.getByRole("button", { name: /^Save/ }).click()
  await expect(page.getByText(name).first()).toBeVisible()

  const other = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    const trainee = await other.newPage()
    await signIn(trainee, info, "trainee")
    await trainee.goto("/dashboard/users")
    await expect(
      trainee.getByRole("heading", { name: "User Accounts" })
    ).toBeVisible()

    await page.goto(`/dashboard/roles-permissions/${id}/edit`)
    await search.fill("View user accounts")
    await page
      .getByRole("checkbox", { name: "View user accounts", exact: true })
      .click()
    await page.getByRole("button", { name: /^Save/ }).click()
    await page.waitForURL(/\/dashboard\/roles-permissions$/)

    // Same sign-in: the next page load no longer offers or opens it.
    await trainee.reload()
    await expect(refusal(trainee)).toBeVisible()
    await expectMenu(trainee, [...everyone, ...reading, "Feedback"])
  } finally {
    await other.close()
  }
})

test("a person who only views lists gets no buttons to change them", async ({
  page,
}, info) => {
  const controls = () =>
    page
      .getByRole("main")
      .last()
      .getByRole("checkbox", { disabled: false })
      .or(
        page.getByRole("main").last().getByRole("switch", { disabled: false })
      )
      .or(page.getByRole("button", { name: /^(Add|New|Actions for|Edit) / }))
  const open = async (list: string) => {
    await page.goto(`/dashboard/${list}`)
    await expect(page.getByRole("row").nth(1)).toBeVisible()
  }
  await signIn(page, info, "staff")
  await open("skills")
  // The Administrator has these controls, so finding none below means something.
  await expect(controls().first()).toBeVisible()
  await page.context().clearCookies()
  await signIn(page, info, "coordinator")
  for (const list of ["skills", "event-types", "resource-categories"]) {
    await open(list)
    await expect(controls(), list).toHaveCount(0)
  }
})
