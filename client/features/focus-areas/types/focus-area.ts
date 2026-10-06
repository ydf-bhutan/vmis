export type FocusArea = {
  id: string
  number: number
  name: string
  description: string
  descriptionHtml: string
}

export type FocusAreaInput = Pick<
  FocusArea,
  "name" | "description" | "descriptionHtml"
>
