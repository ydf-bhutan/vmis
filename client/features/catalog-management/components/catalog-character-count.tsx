import { catalogCharacterCount } from "../lib/catalog-limits"

export function CatalogCharacterCount({
  value,
  maxLength,
  plainText = false,
  id,
}: {
  value: string
  maxLength: number
  plainText?: boolean
  id?: string
}) {
  return (
    <p
      id={id}
      data-slot="catalog-character-count"
      className="text-right text-xs text-muted-foreground"
    >
      {plainText ? "Plain text · " : ""}
      {catalogCharacterCount(value).toLocaleString("en-US")}/
      {maxLength.toLocaleString("en-US")} characters
    </p>
  )
}
