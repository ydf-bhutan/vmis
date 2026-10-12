import { BadgeRuleFormPage } from "@/features/badges/pages/badge-rule-form-page"

export default async function Page({
  params,
}: {
  params: Promise<{ ruleId: string }>
}) {
  const { ruleId } = await params
  return <BadgeRuleFormPage ruleId={ruleId} />
}
