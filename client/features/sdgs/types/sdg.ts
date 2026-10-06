export type Sdg = {
  id: string
  number: number
  name: string
  description: string
  descriptionHtml: string
}

export type SdgInput = Pick<Sdg, "name" | "description" | "descriptionHtml">
