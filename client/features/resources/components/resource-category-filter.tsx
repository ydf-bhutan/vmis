"use client"

import { useState } from "react"
import { Button } from "@/components/ui/button"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { useResourceFilterCategories } from "../hooks/use-resources"
import { usePublicResourceCategories } from "../hooks/use-public-resources"

export function ResourceCategoryFilter({
  value,
  selectedName,
  onChange,
}: {
  value: string
  selectedName: string
  onChange: (value: string, name: string) => void
}) {
  const [open, setOpen] = useState(false)
  const query = useResourceFilterCategories("", open)
  return (
    <ResourceCategorySelect
      value={value}
      selectedName={selectedName}
      onChange={onChange}
      open={open}
      setOpen={setOpen}
      query={query}
    />
  )
}

export function PublicResourceCategoryFilter(props: {
  value: string
  selectedName: string
  onChange: (value: string, name: string) => void
}) {
  const [open, setOpen] = useState(false)
  const query = usePublicResourceCategories(open)
  return (
    <ResourceCategorySelect
      {...props}
      toolbar
      open={open}
      setOpen={setOpen}
      query={query}
    />
  )
}

function ResourceCategorySelect({
  value,
  selectedName,
  onChange,
  open,
  setOpen,
  query,
  toolbar = false,
}: {
  value: string
  selectedName: string
  onChange: (value: string, name: string) => void
  toolbar?: boolean
  open: boolean
  setOpen: (open: boolean) => void
  query: ReturnType<typeof useResourceFilterCategories>
}) {
  const categories = query.data?.pages.flatMap((page) => page.data) ?? []
  const label =
    value === "ALL"
      ? "All categories"
      : categories.find((category) => category.id === value)?.name ||
        selectedName ||
        "Selected category"
  const items = [
    { value: "ALL", label: "All categories" },
    ...categories.map((category) => ({
      value: category.id,
      label: category.name,
    })),
    ...(value !== "ALL" && !categories.some((category) => category.id === value)
      ? [{ value, label }]
      : []),
  ]

  return (
    <Select
      open={open}
      onOpenChange={setOpen}
      value={value}
      items={items}
      onValueChange={(next) => {
        if (typeof next !== "string") return
        onChange(
          next,
          categories.find((category) => category.id === next)?.name ?? ""
        )
      }}
    >
      <SelectTrigger
        id="resource-category-filter"
        className="w-full bg-card"
        aria-label="Filter resources by category"
      >
        <SelectValue>
          {toolbar && value !== "ALL" ? `Category: ${label}` : label}
        </SelectValue>
      </SelectTrigger>
      <SelectContent
        className="max-h-64"
        footer={
          query.isError ? (
            <div role="alert" className="space-y-2 p-2">
              <p className="text-sm text-muted-foreground">
                {query.isFetchNextPageError
                  ? "More categories could not be loaded."
                  : "Categories could not be loaded."}
              </p>
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  void (query.isFetchNextPageError
                    ? query.fetchNextPage()
                    : query.refetch())
                }
              >
                Try again
              </Button>
            </div>
          ) : query.hasNextPage ? (
            <Button
              variant="ghost"
              size="sm"
              className="w-full"
              disabled={query.isFetching}
              onClick={() => void query.fetchNextPage()}
            >
              {query.isFetchingNextPage ? "Loading..." : "Load more categories"}
            </Button>
          ) : undefined
        }
      >
        <SelectItem value="ALL">All categories</SelectItem>
        {categories.map((category) => (
          <SelectItem key={category.id} value={category.id}>
            {category.name}
          </SelectItem>
        ))}
        {query.isPending ? (
          <SelectItem value="__loading" disabled>
            Loading categories...
          </SelectItem>
        ) : !query.isError && !categories.length ? (
          <SelectItem value="__empty" disabled>
            No categories available
          </SelectItem>
        ) : null}
      </SelectContent>
    </Select>
  )
}
