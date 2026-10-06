export type OrganizationType = {
  code: string
  active: boolean
  id: string
  number: number
  name: string
  description: string
  descriptionHtml: string
}

export type OrganizationTypeInput = Pick<
  OrganizationType,
  "name" | "description" | "descriptionHtml"
>
