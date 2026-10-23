import { describe, expect, it } from "vitest"
import { ApiError } from "@/lib/api/http"
import {
  canReview,
  listQuery,
  managementError,
  reviewCommentSchema,
  validateDownloadUrl,
  workflowLabel,
} from "./workflow"

describe("management workflow rules", () => {
  it("allows review only while a record is pending", () => {
    expect(canReview("PENDING")).toBe(true)
    expect(canReview("APPROVED")).toBe(false)
    expect(canReview("REVISION_REQUIRED")).toBe(false)
  })

  it("requires a meaningful review reason within the limit", () => {
    expect(reviewCommentSchema.safeParse("  ").success).toBe(false)
    expect(reviewCommentSchema.parse("  Needs correction  ")).toBe(
      "Needs correction"
    )
    expect(reviewCommentSchema.safeParse("x".repeat(2001)).success).toBe(false)
  })

  it("rejects document links with credentials or insecure transport", () => {
    expect(validateDownloadUrl("https://files.example.test/document")).toBe(
      "https://files.example.test/document"
    )
    expect(() =>
      validateDownloadUrl("https://user:secret@files.example.test/document")
    ).toThrow("unsafe address")
    expect(() =>
      validateDownloadUrl("http://files.example.test/document")
    ).toThrow("unsafe address")
  })

  it("keeps access errors distinct from generic failures", () => {
    expect(managementError(new ApiError("Denied", 403))).toContain(
      "no longer have access"
    )
    expect(managementError(new ApiError("Missing", 404))).toContain(
      "record is unavailable"
    )
    expect(managementError(new Error("Offline"))).toBe("Offline")
  })

  it("shows workflow labels and keeps false or zero query values", () => {
    expect(workflowLabel("REVISION_REQUIRED")).toBe("Changes Requested")
    expect(
      listQuery({ page: 0, active: false, search: "", missing: undefined })
    ).toBe("?page=0&active=false")
  })
})
