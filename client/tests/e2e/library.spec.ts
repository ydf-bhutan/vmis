import { expect, test } from "@playwright/test"

import { api, apiResponse, dataFrom, scenarioName, signIn } from "./support"

test("staff publish a public resource and guests can open it", async ({
  page,
  browser,
}, info) => {
  const name = scenarioName("Community preparation guide", info)
  await signIn(page, info, "staff")
  await page.goto("/dashboard/resources/new")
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
  const { id } = await dataFrom<{ id: string }>(published, 201)

  const guest = await browser.newContext({ baseURL: info.project.use.baseURL })
  try {
    expect((await guest.request.get(api(`/resources/${id}`))).status()).toBe(
      401
    )
    const publicPage = await guest.newPage()
    await publicPage.route("https://www.youtube-nocookie.com/**", (route) =>
      route.abort()
    )
    await publicPage.goto(`/resources/${id}`)
    await expect(
      publicPage.getByRole("heading", { name, exact: true })
    ).toBeVisible()
  } finally {
    await guest.close()
  }
})
