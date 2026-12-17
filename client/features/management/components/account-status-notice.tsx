import { WorkflowStatus } from "./workflow-ui"

/** Directories call out accounts that need attention; active accounts stay quiet. */
export function AccountStatusNotice({ status }: { status?: string | null }) {
  return !status || status === "ACTIVE" ? null : (
    <>
      <span className="sr-only">Account status: </span>
      <WorkflowStatus status={status} />
    </>
  )
}
