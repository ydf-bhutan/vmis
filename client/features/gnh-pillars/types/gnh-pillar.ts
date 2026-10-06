export type GnhPillar = {
  id: string
  number: number
  name: string
  description: string
  descriptionHtml: string
}

export type GnhPillarInput = Pick<
  GnhPillar,
  "name" | "description" | "descriptionHtml"
>
