import { Copy } from "lucide-react"
import { expect, it } from "vitest"
import { matchCommands } from "./commands"

const commands = ["clear", "compact", "new"].map((name) => ({
  name,
  description: name,
  icon: Copy,
}))
const names = (text: string) =>
  matchCommands(commands, text).map((command) => command.name)

it("matches a slash and the start of a name, and leaves other text alone", () => {
  expect(names("/")).toEqual(["clear", "compact", "new"])
  expect(names("/CO")).toEqual(["compact"])
  for (const text of ["", "clear", "/clear now", "/dashboard/events", "a /new"])
    expect(names(text)).toEqual([])
})
