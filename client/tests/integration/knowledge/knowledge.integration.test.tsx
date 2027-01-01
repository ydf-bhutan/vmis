import { screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { http, HttpResponse } from "msw/http"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { setAccessToken } from "@/features/auth/lib/access-token"
import { KnowledgeDocumentPage } from "@/features/knowledge/pages/knowledge-document-page"
import {
  KnowledgeCreatePage,
  KnowledgeEditPage,
} from "@/features/knowledge/pages/knowledge-form-page"
import { KnowledgeListPage } from "@/features/knowledge/pages/knowledge-list-page"
import { KnowledgeTextPage } from "@/features/knowledge/pages/knowledge-text-page"
import { TryQuestionPage } from "@/features/knowledge/pages/try-question-page"
import { renderWithProviders } from "@/tests/render"
import { server } from "@/tests/mocks/server"

const navigation = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }))
vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
  usePathname: () => "/dashboard/knowledge-base",
}))

const documents = "https://api.vmis.test/api/v1/knowledge/documents"
const manage = ["knowledge.read", "knowledge.manage", "files.upload"]

const version = (number: number, changes = {}) => ({
  id: `version-${number}`,
  number,
  status: "READY",
  error_code: null,
  warnings: [],
  corrected: false,
  page_count: null,
  file_name: "handbook.docx",
  file_size: 2048,
  created_by_name: "Demo Admin",
  created_at: "2026-12-20T04:00:00Z",
  processed_at: "2026-12-20T04:00:20Z",
  ...changes,
})

function record(changes: Record<string, unknown> = {}) {
  const versions = (changes.versions as ReturnType<typeof version>[]) ?? [
    version(1),
  ]
  return {
    id: "document-1",
    title: "Volunteer handbook",
    category: "PROCEDURES",
    kind: "FILE",
    status: "READY_TO_REVIEW",
    access_all: true,
    roles: [],
    review_date: null,
    published_version_id: null,
    published_at: null,
    latest_version: versions[0],
    updated_at: "2026-12-28T04:00:00Z",
    created_by_name: "Demo Admin",
    created_at: "2026-12-20T04:00:00Z",
    ...changes,
    versions,
  }
}

const meta = (total_items: number) => ({
  page: 1,
  page_size: 10,
  total_items,
  total_pages: total_items ? 1 : 0,
  has_next: false,
  has_previous: false,
})

function signIn(permissions: string[]) {
  server.use(
    http.get("https://api.vmis.test/api/v1/auth/me", () =>
      HttpResponse.json({ data: { id: "user-1", permissions } })
    )
  )
}

function serve(row: ReturnType<typeof record>) {
  server.use(
    http.get(`${documents}/document-1`, () => HttpResponse.json({ data: row }))
  )
}

beforeEach(() => {
  setAccessToken("synthetic-access")
  navigation.push.mockReset()
  navigation.replace.mockReset()
  signIn(manage)
  server.use(
    http.get(`${documents}/summary`, () =>
      HttpResponse.json({
        data: {
          NEEDS_ATTENTION: 0,
          READY_TO_REVIEW: 0,
          REVIEW_DUE: 0,
          PUBLISHED: 0,
        },
      })
    ),
    http.get(`${documents}/options`, () =>
      HttpResponse.json({
        data: {
          categories: [
            { value: "POLICIES", label: "Policies" },
            { value: "PROCEDURES", label: "Procedures and guidelines" },
          ],
          roles: [{ id: "role-1", name: "Cluster Coordinator" }],
          upload: {
            purpose: "KNOWLEDGE_DOCUMENT",
            max_size_bytes: 20971520,
            mime_types: ["application/pdf", "text/markdown"],
          },
        },
      })
    ),
    http.get(
      `${documents}/document-1/versions/:version/sections`,
      ({ params }) =>
        HttpResponse.json({
          data: [
            {
              id: `section-${params.version}`,
              position: 0,
              headings: ["Allowances"],
              content: `| Activity | Nu. |\n| --- | --- |\n| Planting (${params.version}) | 250 |`,
              page_start: 3,
              page_end: 4,
            },
          ],
          meta: meta(1),
        })
    )
  )
})

describe("Knowledge Base list", () => {
  it("invites a manager to add the first document", async () => {
    server.use(
      http.get(documents, () => HttpResponse.json({ data: [], meta: meta(0) }))
    )
    renderWithProviders(<KnowledgeListPage />)
    expect(
      await screen.findByText("Vimo has no documents yet")
    ).toBeInTheDocument()
    expect(
      screen.getAllByRole("button", { name: "Add document" })
    ).toHaveLength(1)
  })

  it("shows progress, and what waits behind a published document", async () => {
    signIn(["knowledge.read"])
    const first = record({
      status: "PUBLISHED",
      published_version_id: "version-1",
      versions: [version(2, { status: "FAILED", error_code: "NO_TEXT" })],
      review_date: "2026-01-01",
    })
    const second = record({
      id: "document-2",
      title: "New policy",
      status: "PROCESSING",
      access_all: false,
      roles: [{ id: "role-1", name: "Cluster Coordinator" }],
      versions: [version(1, { status: "PROCESSING", processed_at: null })],
    })
    let calls = 0
    server.use(
      http.get(documents, () => {
        calls += 1
        return HttpResponse.json({ data: [first, second], meta: meta(2) })
      })
    )
    renderWithProviders(<KnowledgeListPage />)
    const published = (
      await screen.findByRole("link", { name: "Volunteer handbook" })
    ).closest("tr")!
    expect(within(published).getByText("Published")).toBeInTheDocument()
    expect(
      within(published).getByText("Newer version needs attention")
    ).toBeInTheDocument()
    expect(within(published).getByText("Review is due")).toBeInTheDocument()
    const reading = screen
      .getByRole("link", { name: "New policy" })
      .closest("tr")!
    expect(within(reading).getByText("Reading")).toBeInTheDocument()
    expect(within(reading).getByText("Cluster Coordinator")).toBeInTheDocument()
    expect(screen.queryByText("Add document")).not.toBeInTheDocument()
    // The list looks again by itself while something is being read.
    await waitFor(() => expect(calls).toBeGreaterThan(1), { timeout: 4500 })
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /^Actions for/ })
    ).not.toBeInTheDocument()
  }, 10_000)

  it("filters by a number card, and counts again after a document was read", async () => {
    let reading = true
    const lists: URLSearchParams[] = []
    server.use(
      http.get(`${documents}/summary`, () =>
        HttpResponse.json({
          data: {
            NEEDS_ATTENTION: 1,
            READY_TO_REVIEW: reading ? 2 : 3,
            REVIEW_DUE: 4,
            PUBLISHED: 12,
          },
        })
      ),
      http.get(documents, ({ request }) => {
        lists.push(new URL(request.url).searchParams)
        return HttpResponse.json({
          data: [
            record(
              reading
                ? {
                    status: "PROCESSING",
                    versions: [version(1, { status: "PROCESSING" })],
                  }
                : {}
            ),
          ],
          meta: meta(1),
        })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<KnowledgeListPage />)
    const cards = within(
      await screen.findByRole("group", { name: "Documents by status" })
    ).getAllByRole("button")
    await waitFor(() => expect(cards[3]).toHaveTextContent("12"))
    expect(cards.map((card) => card.textContent)).toEqual([
      "Needs attention1",
      "Ready to check2",
      "Review due4",
      "Published12",
    ])
    await user.click(cards[2])
    await waitFor(() => expect(lists.at(-1)?.get("status")).toBe("REVIEW_DUE"))
    expect(cards[2]).toHaveAttribute("aria-pressed", "true")
    // The card, and the menu that now names the same choice.
    expect(screen.getAllByRole("button", { name: /Review due/ })).toHaveLength(
      2
    )
    await user.click(cards[2])
    await waitFor(() => expect(lists.at(-1)?.has("status")).toBe(false))

    reading = false
    await waitFor(() => expect(cards[1]).toHaveTextContent("Ready to check3"), {
      timeout: 4500,
    })
  }, 10_000)

  describe("for a manager", () => {
    const changes: string[] = []
    beforeEach(() => {
      changes.length = 0
      const rows = [
        record({ status: "PUBLISHED", published_version_id: "version-1" }),
        record({ id: "document-2", title: "Old policy", status: "ARCHIVED" }),
        record({ id: "document-3", title: "New guide" }),
      ]
      server.use(
        http.get(documents, () =>
          HttpResponse.json({
            data: rows.filter(({ id }) => !changes.includes(`delete ${id}`)),
            meta: meta(3),
          })
        ),
        http.post(`${documents}/:id/:action`, ({ params }) => {
          changes.push(`${params.action} ${params.id}`)
          return HttpResponse.json({ data: rows[0] })
        }),
        http.delete(`${documents}/:id`, ({ params }) => {
          changes.push(`delete ${params.id}`)
          return new HttpResponse(null, { status: 204 })
        })
      )
    })
    const openMenu = async (
      user: ReturnType<typeof userEvent.setup>,
      title: string
    ) => {
      await user.click(
        await screen.findByRole("button", { name: `Actions for ${title}` })
      )
      await screen.findByRole("menu")
      return screen
        .getAllByRole("menuitem")
        .map((item) => item.textContent?.trim())
    }

    it("offers what fits the state of each document", async () => {
      const user = userEvent.setup()
      renderWithProviders(<KnowledgeListPage />)
      expect(await openMenu(user, "Volunteer handbook")).toEqual([
        "View",
        "Edit",
        "Edit text",
        "Download original",
        "Archive",
        "Delete",
      ])
      await user.click(screen.getByRole("menuitem", { name: "Archive" }))
      await waitFor(() => expect(changes).toEqual(["archive document-1"]))
      expect(await openMenu(user, "Old policy")).toEqual([
        "View",
        "Download original",
        "Restore",
        "Delete",
      ])
      await user.keyboard("{Escape}")
      expect(await openMenu(user, "New guide")).toContain("Check and publish")
      await user.click(screen.getByRole("menuitem", { name: "Delete" }))
      expect(changes).toHaveLength(1)
      await user.click(
        await screen.findByRole("button", { name: "Delete document" })
      )
      await waitFor(() => expect(changes).toContain("delete document-3"))
      await waitFor(() =>
        expect(screen.queryByText("New guide")).not.toBeInTheDocument()
      )
    })

    it("archives only the selected documents that are in use", async () => {
      const user = userEvent.setup()
      renderWithProviders(<KnowledgeListPage />)
      await user.click(
        await screen.findByRole("checkbox", {
          name: "Select all records on this page",
        })
      )
      await user.click(screen.getByRole("button", { name: /Bulk actions/ }))
      await user.click(
        await screen.findByRole("menuitem", { name: "Archive selected" })
      )
      expect(changes).toEqual([])
      await user.click(
        await screen.findByRole("button", { name: "Archive selected" })
      )
      await waitFor(() =>
        expect(changes).toEqual(["archive document-1", "archive document-3"])
      )
    })
  })
})

describe("Knowledge Base document", () => {
  it("shows the text with its table and publishes that version", async () => {
    serve(record())
    let body: unknown
    server.use(
      http.post(`${documents}/document-1/publish`, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ data: record({ status: "PUBLISHED" }) })
      })
    )
    renderWithProviders(<KnowledgeDocumentPage documentId="document-1" />)
    expect(
      await screen.findByText("Check the text, then publish")
    ).toBeInTheDocument()
    const table = await screen.findByRole("table")
    expect(within(table).getByText("Planting (version-1)")).toBeInTheDocument()
    expect(screen.getByText("Pages 3 to 4")).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Publish" }))
    await waitFor(() => expect(body).toEqual({ version_id: "version-1" }))
  })

  it("explains a failed reading, and offers another try only when it can help", async () => {
    serve(
      record({
        status: "NEEDS_ATTENTION",
        versions: [version(1, { status: "FAILED", error_code: "NO_TEXT" })],
      })
    )
    const first = renderWithProviders(
      <KnowledgeDocumentPage documentId="document-1" />
    )
    expect(
      await screen.findByText("No text was found in this file")
    ).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Try again" })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: "Publish" })
    ).not.toBeInTheDocument()
    first.unmount()

    serve(
      record({
        status: "PUBLISHED",
        published_version_id: "version-1",
        versions: [
          version(2, { status: "FAILED", error_code: "STORAGE_UNAVAILABLE" }),
          version(1),
        ],
      })
    )
    renderWithProviders(<KnowledgeDocumentPage documentId="document-1" />)
    expect(
      await screen.findByText(/Vimo still answers from version 1/)
    ).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Try again" })).toBeEnabled()
  })

  it("lets a reader look but not change anything", async () => {
    signIn(["knowledge.read"])
    serve(record())
    renderWithProviders(<KnowledgeDocumentPage documentId="document-1" />)
    expect(
      await screen.findByRole("button", { name: "Download original" })
    ).toBeInTheDocument()
    for (const name of ["Publish", "Edit", "Other actions"])
      expect(screen.queryByRole("button", { name })).not.toBeInTheDocument()
  })

  it("deletes only after confirmation", async () => {
    serve(record())
    const removed = vi.fn()
    server.use(
      http.delete(`${documents}/document-1`, () => {
        removed()
        return new HttpResponse(null, { status: 204 })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<KnowledgeDocumentPage documentId="document-1" />)
    await user.click(
      await screen.findByRole("button", { name: "Other actions" })
    )
    await user.click(await screen.findByRole("menuitem", { name: "Delete" }))
    expect(removed).not.toHaveBeenCalled()
    await user.click(
      await screen.findByRole("button", { name: "Delete document" })
    )
    await waitFor(() =>
      expect(navigation.replace).toHaveBeenCalledWith(
        "/dashboard/knowledge-base"
      )
    )
    expect(removed).toHaveBeenCalledOnce()
  })
})

describe("Knowledge Base form", () => {
  it("saves a written article for chosen roles only", async () => {
    let body: unknown
    server.use(
      http.post(documents, async ({ request }) => {
        body = await request.json()
        return HttpResponse.json({ data: record() }, { status: 201 })
      })
    )
    const user = userEvent.setup()
    renderWithProviders(<KnowledgeCreatePage />)
    await user.click(
      await screen.findByRole("radio", { name: "Write an article" })
    )
    await user.click(screen.getByRole("button", { name: "Save article" }))
    expect(
      screen.getByText("Write at least 20 characters.")
    ).toBeInTheDocument()
    expect(screen.getByText("Choose a category.")).toBeInTheDocument()
    expect(body).toBeUndefined()

    await user.click(screen.getByRole("tab", { name: "Markdown" }))
    await user.type(
      screen.getByRole("textbox", { name: "Text *" }),
      "Projectors can be borrowed for two days."
    )
    await user.type(
      screen.getByRole("textbox", { name: "Title *" }),
      "Equipment loans"
    )
    await user.click(screen.getByRole("combobox", { name: /^Category/ }))
    await user.click(await screen.findByRole("option", { name: "Policies" }))
    await user.click(
      screen.getByRole("switch", { name: "Everyone who can use Vimo" })
    )
    await user.click(screen.getByRole("button", { name: "Save article" }))
    expect(screen.getByText("Choose at least one role.")).toBeInTheDocument()
    await user.click(
      screen.getByRole("checkbox", { name: "Cluster Coordinator" })
    )
    await user.click(screen.getByRole("button", { name: "Save article" }))
    await waitFor(() =>
      expect(body).toEqual({
        title: "Equipment loans",
        category: "POLICIES",
        access_all: false,
        role_ids: ["role-1"],
        review_date: null,
        content: "Projectors can be borrowed for two days.",
      })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/knowledge-base/document-1"
      )
    )
  })

  it("changes details without adding a version, and guards a new version", async () => {
    const article = record({
      kind: "ARTICLE",
      versions: [version(1, { file_name: null, file_size: null })],
    })
    serve(article)
    const updated = vi.fn()
    let added: unknown
    server.use(
      http.get(`${documents}/document-1/versions/version-1/text`, () =>
        HttpResponse.json({
          data: {
            version_id: "version-1",
            content: "Reports are due on the 5th.",
          },
        })
      ),
      http.put(`${documents}/document-1`, () => {
        updated()
        return HttpResponse.json({ data: article })
      }),
      http.post(`${documents}/document-1/versions`, async ({ request }) => {
        added = await request.json()
        return HttpResponse.json(
          { detail: "Someone else has saved a newer version." },
          { status: 409 }
        )
      })
    )
    const user = userEvent.setup()
    const view = renderWithProviders(
      <KnowledgeEditPage documentId="document-1" />
    )
    const title = await screen.findByRole("textbox", { name: "Title *" })
    await user.type(title, " 2027")
    await user.click(screen.getByRole("button", { name: "Save Changes" }))
    await waitFor(() => expect(navigation.push).toHaveBeenCalled())
    expect(updated).toHaveBeenCalledOnce()
    expect(added).toBeUndefined()
    view.unmount()
    navigation.push.mockReset()

    renderWithProviders(<KnowledgeEditPage documentId="document-1" />)
    // The formatted view shows the same text.
    expect(
      await screen.findByText("Reports are due on the 5th.")
    ).toBeInTheDocument()
    await user.click(screen.getByRole("tab", { name: "Markdown" }))
    const text = screen.getByRole("textbox", { name: "Text *" })
    await user.type(text, " Send them by email.")
    await user.click(screen.getByRole("button", { name: "Save Changes" }))
    await waitFor(() =>
      expect(added).toEqual({
        content: "Reports are due on the 5th. Send them by email.",
        expected_version_id: "version-1",
      })
    )
    // What the person wrote stays when saving is refused.
    expect(text).toHaveValue("Reports are due on the 5th. Send them by email.")
    expect(navigation.push).not.toHaveBeenCalled()
  })
})

describe("Correcting the text of a file", () => {
  const content =
    "<!-- pages 3-4 -->\n\n# Allowances\n\n| Activity | Nu. |\n| --- | --- |\n| Planting | 250 |"

  function serveText(text = content) {
    server.use(
      http.get(`${documents}/document-1/versions/version-1/text`, () =>
        HttpResponse.json({ data: { version_id: "version-1", content: text } })
      )
    )
  }

  it("opens from a section, and only for those who may change it", async () => {
    serve(record())
    const view = renderWithProviders(
      <KnowledgeDocumentPage documentId="document-1" />
    )
    expect(
      await screen.findByRole("button", { name: "Edit Allowances" })
    ).toHaveAttribute(
      "href",
      "/dashboard/knowledge-base/document-1/text?version=version-1&section=0"
    )
    expect(screen.getByRole("button", { name: "Edit text" })).toHaveAttribute(
      "href",
      "/dashboard/knowledge-base/document-1/text?version=version-1"
    )
    view.unmount()

    signIn(["knowledge.read"])
    renderWithProviders(<KnowledgeDocumentPage documentId="document-1" />)
    expect(await screen.findByText("Pages 3 to 4")).toBeInTheDocument()
    expect(
      screen.queryByRole("button", { name: /^Edit/ })
    ).not.toBeInTheDocument()
  })

  it("saves a new version, and keeps the text when saving is refused", async () => {
    serve(record())
    serveText()
    const sent: unknown[] = []
    server.use(
      http.post(
        `${documents}/document-1/versions/version-1/text`,
        async ({ request }) => {
          sent.push(await request.json())
          return sent.length === 1
            ? HttpResponse.json(
                { detail: "Someone else has saved a newer version." },
                { status: 409 }
              )
            : HttpResponse.json(
                {
                  data: record({
                    versions: [version(2, { corrected: true }), version(1)],
                  }),
                },
                { status: 201 }
              )
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(
      <KnowledgeTextPage documentId="document-1" section={0} />
    )
    // The table and the pages are shown as they are, and nothing counts as changed.
    const table = await screen.findByRole("table")
    expect(within(table).getByText("Planting")).toBeInTheDocument()
    expect(screen.getByText("Pages 3 to 4")).toBeInTheDocument()
    expect(
      screen.getByRole("button", { name: "Save as new version" })
    ).toBeDisabled()

    await user.click(screen.getByRole("tab", { name: "Markdown" }))
    const text = screen.getByRole("textbox", { name: "Text *" })
    expect(text).toHaveValue(content)
    await user.type(text, "{Enter}| Weeding | 200 |")
    const changed = `${content}\n| Weeding | 200 |`
    await user.click(
      screen.getByRole("button", { name: "Save as new version" })
    )
    await waitFor(() => expect(sent).toHaveLength(1))
    expect(text).toHaveValue(changed)
    expect(navigation.push).not.toHaveBeenCalled()

    await user.click(screen.getByRole("tab", { name: "Formatted" }))
    expect(await screen.findByText("Weeding")).toBeInTheDocument()
    await user.click(
      screen.getByRole("button", { name: "Save as new version" })
    )
    await waitFor(() =>
      expect(navigation.push).toHaveBeenCalledWith(
        "/dashboard/knowledge-base/document-1"
      )
    )
    expect(sent).toEqual(
      Array(2).fill({ content: changed, expected_version_id: "version-1" })
    )
  })

  it("adds a table row with the toolbar", async () => {
    serve(record())
    serveText()
    const user = userEvent.setup()
    renderWithProviders(
      <KnowledgeTextPage documentId="document-1" section={0} />
    )
    await user.click(
      await screen.findByRole("button", { name: "Insert table" })
    )
    expect(await screen.findAllByRole("table")).toHaveLength(2)
    await user.click(screen.getByRole("button", { name: "Discard" }))
    await waitFor(() => expect(screen.getAllByRole("table")).toHaveLength(1))
  })

  it("edits as Markdown what the formatted view would lose", async () => {
    serve(record())
    serveText("# Notes\n\nVisible. <!-- a private note -->")
    renderWithProviders(<KnowledgeTextPage documentId="document-1" />)
    expect(
      await screen.findByText(/the formatted view cannot keep/)
    ).toBeInTheDocument()
    expect(screen.getByRole("textbox", { name: "Text *" })).toHaveValue(
      "# Notes\n\nVisible. <!-- a private note -->"
    )
  })

  it("explains when there is nothing to correct here", async () => {
    signIn(["knowledge.read"])
    serve(record())
    renderWithProviders(<KnowledgeTextPage documentId="document-1" />)
    expect(
      await screen.findByText(
        "You do not have permission to change this document."
      )
    ).toBeInTheDocument()
  })

  it("says that a new file does not keep the corrections", async () => {
    serve(record({ versions: [version(2, { corrected: true }), version(1)] }))
    const view = renderWithProviders(
      <KnowledgeDocumentPage documentId="document-1" />
    )
    expect(await screen.findByText("Version 2 corrected")).toBeInTheDocument()
    expect(screen.getByRole("combobox", { name: "Version" })).toHaveTextContent(
      "Version 2, corrected"
    )
    view.unmount()
    renderWithProviders(<KnowledgeEditPage documentId="document-1" />)
    expect(
      await screen.findByText(/Corrections to the text are not carried over/)
    ).toBeInTheDocument()
  })
})

describe("Try a question", () => {
  it("lists what was found and says when search was limited", async () => {
    server.use(
      http.post(
        "https://api.vmis.test/api/v1/knowledge/search",
        async ({ request }) => {
          const { question } = (await request.json()) as { question: string }
          return HttpResponse.json({
            data: {
              by_meaning: false,
              guides: question.includes("report")
                ? [
                    {
                      id: "reports.overview",
                      title: "Read reports",
                      content: "Open Reports and choose a period.",
                    },
                  ]
                : [],
              sections: question.includes("report")
                ? [
                    {
                      id: "section-1",
                      document_id: "document-1",
                      title: "Volunteer handbook",
                      headings: ["Reports"],
                      content: "Reports are due on the 5th.",
                      page_start: 4,
                      page_end: 4,
                    },
                  ]
                : [],
            },
          })
        }
      )
    )
    const user = userEvent.setup()
    renderWithProviders(<TryQuestionPage />)
    const input = screen.getByRole("textbox", { name: "Question" })
    await user.type(input, "When are reports due?{Enter}")
    expect(
      await screen.findByText("Reports are due on the 5th.")
    ).toBeInTheDocument()
    expect(screen.getByText("Volunteer handbook · Page 4")).toBeInTheDocument()
    expect(screen.getByText(/Only matching words/)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: /Read reports/ }))
    expect(
      await screen.findByText("Open Reports and choose a period.")
    ).toBeInTheDocument()

    await user.clear(input)
    await user.type(input, "Who won the match?{Enter}")
    expect(await screen.findByText("Nothing found")).toBeInTheDocument()
  })
})
