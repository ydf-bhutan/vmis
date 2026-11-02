import { z } from "zod"

const optionalText = (max: number) =>
  z
    .string()
    .trim()
    .max(max)
    .transform((v) => v || null)
export const submissionSchema = z
  .object({
    kind: z.enum(["SKILL", "ACHIEVEMENT"]),
    skill_id: z.string(),
    category_id: z.string(),
    title: z.string().trim().min(1, "Enter a title.").max(255),
    issuer: optionalText(200),
    description: optionalText(2000),
    achieved_on: z.string(),
  })
  .superRefine((v, ctx) => {
    if (v.kind === "SKILL" && !z.uuid().safeParse(v.skill_id).success)
      ctx.addIssue({
        code: "custom",
        path: ["skill_id"],
        message: "Choose a skill from the catalog.",
      })
    if (v.kind === "ACHIEVEMENT") {
      if (!z.uuid().safeParse(v.category_id).success)
        ctx.addIssue({
          code: "custom",
          path: ["category_id"],
          message: "Choose an achievement category.",
        })
      if (!v.issuer)
        ctx.addIssue({
          code: "custom",
          path: ["issuer"],
          message: "Enter the awarding Organization / Institution or issuer.",
        })
    }
    if (v.kind === "ACHIEVEMENT" || v.achieved_on) {
      const today = new Intl.DateTimeFormat("en-CA", {
        timeZone: "Asia/Thimphu",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
      }).format(new Date())
      if (
        !z.iso.date().safeParse(v.achieved_on).success ||
        v.achieved_on > today
      )
        ctx.addIssue({
          code: "custom",
          path: ["achieved_on"],
          message: "Enter a valid achievement date on or before today.",
        })
    }
  })
export const categorySchema = z.object({
  name: z.string().trim().min(1, "Enter a category name.").max(100),
  description: optionalText(1000),
  entry_limit: z.number().int().min(1).max(20),
  is_active: z.boolean(),
})
