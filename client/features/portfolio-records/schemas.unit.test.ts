import { describe, expect, it } from "vitest"
import { submissionSchema } from "./schemas"

describe("portfolio submission", () => {
  const base = {
    kind: "ACHIEVEMENT" as const,
    skill_id: "",
    category_id: "11111111-1111-4111-8111-111111111111",
    title: "Award",
    issuer: "",
    achieved_on: "",
    description: "",
  }
  it("accepts an achievement without an issuer or date", () => {
    expect(submissionSchema.safeParse(base).success).toBe(true)
  })
  it("still rejects a future date when provided", () => {
    expect(
      submissionSchema.safeParse({ ...base, achieved_on: "2999-01-01" }).success
    ).toBe(false)
  })
})
