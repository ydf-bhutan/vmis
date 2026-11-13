"use client"

import { useState } from "react"
import Image from "next/image"
import { useRouter } from "next/navigation"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Settings2 } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Switch } from "@/components/ui/switch"
import { CatalogEditorSection } from "@/features/catalog-management/components/catalog-editor-section"
import { QueryState } from "@/features/locations/components/management-controls"
import { managementError } from "@/features/management/lib/workflow"
import { usePermissions } from "@/features/permissions/hooks/use-permissions"
import { useCurrentUser } from "@/features/users/hooks/use-current-user"
import { authenticatedApiRequest } from "@/lib/api/authenticated-request"
import type { ApiResponse } from "@/lib/api/types"

const endpoint = "/api/v1/admin/assistant-settings"
const providers = [
  { value: "openai", label: "OpenAI" },
  { value: "anthropic", label: "Anthropic" },
  { value: "gemini", label: "Google Gemini" },
  { value: "ollama", label: "Ollama" },
  { value: "openrouter", label: "OpenRouter" },
  { value: "groq", label: "Groq" },
  { value: "compatible", label: "OpenAI-compatible" },
] as const
type Provider = (typeof providers)[number]["value"]
type Settings = {
  version: number
  provider: Provider
  model: string
  enabled: boolean
  configured: boolean
  api_key_configured: boolean
  api_key_saved: boolean
  updated_at: string | null
  providers: {
    provider: Provider
    model: string | null
    api_key_configured: boolean
    api_key_saved: boolean
  }[]
}

export function AssistantSettingsPage() {
  const router = useRouter()
  const user = useCurrentUser()
  const query = useQuery({
    queryKey: ["assistant-settings", user.data?.id],
    enabled: Boolean(user.data?.id),
    queryFn: async ({ signal }) =>
      (
        await authenticatedApiRequest<ApiResponse<Settings>>(endpoint, {
          signal,
        })
      ).data,
    retry: false,
    refetchOnWindowFocus: false,
  })
  return (
    <main className="mx-auto w-full max-w-[900px] min-w-0 p-5 sm:p-7 lg:p-8">
      <CatalogEditorSection
        title="Vimo settings"
        icon={Settings2}
        description="Choose the provider and model used for Vimo conversations."
        onClose={() => router.push("/dashboard")}
      >
        <QueryState
          loading={query.isPending}
          error={query.error}
          retry={() => void query.refetch()}
        >
          {query.data && (
            <SettingsEditor
              key={`${query.data.version}-${user.data?.id}`}
              initial={query.data}
            />
          )}
        </QueryState>
      </CatalogEditorSection>
    </main>
  )
}

function SettingsEditor({ initial }: { initial: Settings }) {
  const access = usePermissions()
  const client = useQueryClient()
  const [values, setValues] = useState(initial)
  const [editing, setEditing] = useState<Provider>(initial.provider)
  const [editModel, setEditModel] = useState(initial.model)
  const [apiKey, setApiKey] = useState("")
  const [removeKey, setRemoveKey] = useState(false)
  const [error, setError] = useState("")
  const canEdit = access.can("assistant.settings.update")
  const mutation = useMutation({
    mutationFn: async (activate: boolean) =>
      (
        await authenticatedApiRequest<ApiResponse<Settings>>(endpoint, {
          method: "PUT",
          body: JSON.stringify({
            version: values.version,
            provider: values.provider,
            model: values.model.trim(),
            enabled: values.enabled,
            edit_provider: editing,
            edit_model: editModel.trim(),
            activate,
            ...(apiKey ? { api_key: apiKey } : {}),
            ...(removeKey ? { clear_api_key: true } : {}),
          }),
        })
      ).data,
    onSuccess: async (saved) => {
      setValues(saved)
      setApiKey("")
      setRemoveKey(false)
      toast.success("Vimo settings saved.")
      await client.invalidateQueries({ queryKey: ["assistant-settings"] })
    },
  })
  return (
    <form
      className="space-y-7"
      onSubmit={async (event) => {
        event.preventDefault()
        if (!canEdit || mutation.isPending) return
        setError("")
        if (!/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,119}$/.test(editModel.trim())) {
          setError("Enter a valid model name.")
          return
        }
        try {
          const submitter = (event.nativeEvent as SubmitEvent)
            .submitter as HTMLButtonElement | null
          await mutation.mutateAsync(submitter?.value === "activate")
        } catch (cause) {
          setError(managementError(cause))
        }
      }}
    >
      <fieldset
        disabled={!canEdit || mutation.isPending}
        className="min-w-0 space-y-6 disabled:opacity-60"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <Label htmlFor="assistant-enabled">Enable Vimo chat</Label>
            <p className="mt-1 text-sm text-muted-foreground">
              Allow signed-in users to chat using the selected provider.
            </p>
          </div>
          <Switch
            id="assistant-enabled"
            checked={values.enabled}
            onCheckedChange={(enabled) => setValues({ ...values, enabled })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="assistant-provider">Configure provider</Label>
          <p className="text-sm text-muted-foreground">
            Active provider:{" "}
            {
              providers.find((provider) => provider.value === values.provider)
                ?.label
            }
          </p>
          <div className="min-w-0">
            <Select
              value={editing}
              items={[...providers]}
              onValueChange={(provider) => {
                if (!provider || provider === editing) return
                const next = provider as Provider
                setEditing(next)
                setEditModel(
                  values.providers?.find((item) => item.provider === next)
                    ?.model ?? ""
                )
                setApiKey("")
                setRemoveKey(false)
              }}
            >
              <SelectTrigger id="assistant-provider" className="w-full min-w-0">
                {editing !== "compatible" && (
                  <Image
                    src={`/provider-logos/${editing}.svg`}
                    alt=""
                    width={18}
                    height={18}
                    className="shrink-0"
                    unoptimized
                  />
                )}
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {providers.map((provider) => (
                  <SelectItem key={provider.value} value={provider.value}>
                    <span className="flex items-center gap-2">
                      {provider.value !== "compatible" && (
                        <Image
                          src={`/provider-logos/${provider.value}.svg`}
                          alt=""
                          width={18}
                          height={18}
                          unoptimized
                        />
                      )}
                      {provider.label}
                    </span>
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <div className="space-y-2">
          <Label htmlFor="assistant-model">Model</Label>
          <Input
            id="assistant-model"
            value={editModel}
            maxLength={120}
            required
            onChange={(event) => setEditModel(event.target.value)}
            placeholder="Enter the provider's model name"
          />
          <p className="text-sm text-muted-foreground">
            Enter a model available to your provider account.
          </p>
        </div>
        {editing !== "ollama" && (
          <div className="space-y-2">
            <Label htmlFor="assistant-api-key">API key</Label>
            <Input
              id="assistant-api-key"
              type="password"
              autoComplete="new-password"
              maxLength={2048}
              value={apiKey}
              disabled={removeKey}
              onChange={(event) => setApiKey(event.target.value)}
              placeholder="Enter an API key"
            />
            <p className="text-sm text-muted-foreground">
              {values.providers?.find((item) => item.provider === editing)
                ?.api_key_configured
                ? "A key is configured. Leave this blank to keep it."
                : "Enter a key for this provider. Saved keys are never shown again."}
            </p>
            {values.providers?.find((item) => item.provider === editing)
              ?.api_key_saved && (
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setApiKey("")
                  setRemoveKey(!removeKey)
                }}
              >
                {removeKey ? "Keep saved key" : "Remove saved key"}
              </Button>
            )}
            {removeKey && (
              <p className="text-sm text-muted-foreground">
                The saved key will be removed when you save.
              </p>
            )}
          </div>
        )}
        {editing === "compatible" && (
          <p className="text-sm text-muted-foreground">
            The server operator configures the compatible provider endpoint.
          </p>
        )}
      </fieldset>
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
      {canEdit && (
        <div className="flex flex-wrap gap-2">
          <Button
            type="submit"
            value={editing === values.provider ? "activate" : "save"}
            disabled={mutation.isPending}
          >
            {mutation.isPending ? "Saving…" : "Save settings"}
          </Button>
          {editing !== values.provider && (
            <Button
              type="submit"
              value="activate"
              variant="outline"
              disabled={mutation.isPending}
            >
              Save and use this provider
            </Button>
          )}
        </div>
      )}
    </form>
  )
}
