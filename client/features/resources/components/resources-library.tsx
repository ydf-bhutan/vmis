"use client"

import { ListToolbar } from "@/components/list-toolbar"
import { SearchField } from "@/components/search-field"
import { useEffect, useRef, useState } from "react"
import Image from "next/image"
import Link from "next/link"
import {
  ArrowUpRight,
  FileText,
  Globe,
  LibraryBig,
  Play,
  RotateCcw,
} from "lucide-react"
import type { PDFDocumentLoadingTask, RenderTask } from "pdfjs-dist"
import { ListEmptyState } from "@/components/empty-state"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useDebouncedValue } from "@/features/locations/hooks/use-debounced-value"
import type {
  listPublicResources,
  PublicResourceFilters,
} from "../api/public-resources-api"
import {
  usePublicResource,
  usePublicResourcePreview,
  usePublicResources,
} from "../hooks/use-public-resources"
import type { PublicResourceSummary } from "../types/resource"
import { PublicResourceCategoryFilter } from "./resource-category-filter"

const sortItems = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title A–Z" },
]

function ResourceCard({ resource }: { resource: PublicResourceSummary }) {
  const video = resource.youtube_video_id
  const platform = resource.learning_platform_url
  const cardRef = useRef<HTMLLIElement>(null)
  const previewCanvasRef = useRef<HTMLCanvasElement>(null)
  const [previewNearViewport, setPreviewNearViewport] = useState(false)
  const [paintedUrl, setPaintedUrl] = useState<string>()
  const canPreview = !video && !platform && resource.attachment_count > 0
  useEffect(() => {
    if (
      !canPreview ||
      !cardRef.current ||
      typeof IntersectionObserver === "undefined"
    )
      return
    const target = cardRef.current
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setPreviewNearViewport(true)
          observer.disconnect()
        }
      },
      { rootMargin: "300px" }
    )
    observer.observe(target)
    return () => observer.disconnect()
  }, [canPreview])
  const detail = usePublicResource(
    resource.id,
    previewNearViewport && canPreview
  )
  const firstPdf = detail.data?.attachments.find(
    (attachment) => attachment.mime_type === "application/pdf"
  )
  const preview = usePublicResourcePreview(
    resource.id,
    firstPdf?.id ?? "",
    previewNearViewport && canPreview
  )
  const previewUrl = canPreview ? preview.data?.download_url : undefined
  useEffect(() => {
    if (!previewUrl || !previewCanvasRef.current) return
    let cancelled = false
    let loadingTask: PDFDocumentLoadingTask | undefined
    let renderTask: RenderTask | undefined

    async function renderFirstPage() {
      try {
        const pdfjs = await import("pdfjs-dist")
        if (cancelled) return
        pdfjs.GlobalWorkerOptions.workerSrc = new URL(
          "pdfjs-dist/build/pdf.worker.min.mjs",
          import.meta.url
        ).toString()
        loadingTask = pdfjs.getDocument({ url: previewUrl })
        const document = await loadingTask.promise
        const page = await document.getPage(1)
        const canvas = previewCanvasRef.current
        const container = canvas?.parentElement
        const context = canvas?.getContext("2d")
        if (!canvas || !container || !context || cancelled) return

        const bounds = container.getBoundingClientRect()
        if (bounds.width <= 24 || bounds.height <= 24) return
        const pageSize = page.getViewport({ scale: 1 })
        const scale = Math.min(
          (bounds.width - 24) / pageSize.width,
          (bounds.height - 24) / pageSize.height
        )
        const viewport = page.getViewport({ scale })
        const outputScale = Math.min(window.devicePixelRatio || 1, 2)
        canvas.width = Math.floor(viewport.width * outputScale)
        canvas.height = Math.floor(viewport.height * outputScale)
        canvas.style.width = `${viewport.width}px`
        canvas.style.height = `${viewport.height}px`
        context.fillStyle = "#fff"
        context.fillRect(0, 0, canvas.width, canvas.height)
        renderTask = page.render({
          canvas,
          canvasContext: context,
          viewport,
          transform:
            outputScale === 1
              ? undefined
              : [outputScale, 0, 0, outputScale, 0, 0],
        })
        await renderTask.promise
        if (!cancelled) setPaintedUrl(previewUrl)
      } catch {
        // Keep the document icon when the thumbnail cannot be rendered.
      }
    }

    void renderFirstPage()
    return () => {
      cancelled = true
      renderTask?.cancel()
      void loadingTask?.destroy().catch(() => undefined)
    }
  }, [previewUrl])
  return (
    <li ref={cardRef} className="min-w-0">
      <Card className="h-full gap-0 py-0 shadow-none">
        {video ? (
          <Link
            href={`/resources/${resource.id}`}
            aria-label={`Watch ${resource.name}`}
            className="group relative block aspect-video overflow-hidden bg-muted focus-visible:outline-2 focus-visible:outline-primary"
          >
            <Image
              src={`https://i.ytimg.com/vi/${video}/hqdefault.jpg`}
              alt=""
              width={480}
              height={360}
              unoptimized
              className="size-full object-cover"
            />
            <span className="absolute inset-0 grid place-items-center bg-black/10 group-hover:bg-black/20">
              <span className="grid size-12 place-items-center rounded-full bg-white text-foreground shadow-sm">
                <Play className="size-5" aria-hidden="true" />
              </span>
            </span>
          </Link>
        ) : (
          <Link
            href={`/resources/${resource.id}`}
            aria-label={`View ${resource.name}`}
            className="relative grid aspect-video place-items-center overflow-hidden bg-muted/40 text-muted-foreground focus-visible:outline-2 focus-visible:outline-primary"
          >
            {platform ? (
              <Globe className="size-12 stroke-1" aria-hidden="true" />
            ) : (
              (!previewUrl || paintedUrl !== previewUrl) && (
                <FileText className="size-12 stroke-1" aria-hidden="true" />
              )
            )}
            {previewUrl && (
              <canvas
                ref={previewCanvasRef}
                aria-hidden="true"
                className={`absolute inset-0 m-auto max-h-full max-w-full object-contain ${paintedUrl === previewUrl ? "" : "invisible"}`}
              />
            )}
          </Link>
        )}
        <CardContent className="flex flex-1 flex-col gap-4 p-5 sm:p-6">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className="max-w-full whitespace-normal">
              {resource.category.name}
            </Badge>
            <span className="text-xs text-muted-foreground">
              {video
                ? "Video"
                : platform
                  ? "Learning platform"
                  : resource.attachment_count
                    ? `${resource.attachment_count} document${resource.attachment_count === 1 ? "" : "s"}`
                    : "Resource"}
            </span>
          </div>
          <h3 className="text-lg leading-snug font-semibold break-words">
            <Link
              className="hover:text-primary focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-primary"
              href={`/resources/${resource.id}`}
            >
              {resource.name}
            </Link>
          </h3>
          <p className="text-sm text-muted-foreground">
            <time dateTime={resource.resource_date}>
              {new Date(
                `${resource.resource_date}T00:00:00`
              ).toLocaleDateString("en-GB", {
                day: "numeric",
                month: "short",
                year: "numeric",
              })}
            </time>
          </p>
          <div className="mt-auto pt-2">
            <Button
              variant="outline"
              size="sm"
              nativeButton={false}
              role="link"
              render={<Link href={`/resources/${resource.id}`} />}
            >
              {video
                ? "Watch video"
                : platform
                  ? "View platform"
                  : "View resource"}{" "}
              <ArrowUpRight aria-hidden="true" />
            </Button>
          </div>
        </CardContent>
      </Card>
    </li>
  )
}

export function ResourcesLibrary({
  initialSearch = "",
  initialResources,
}: {
  initialSearch?: string
  initialResources?: Awaited<ReturnType<typeof listPublicResources>>
}) {
  const [search, setSearch] = useState(initialSearch)
  const debouncedSearch = useDebouncedValue(search.trim(), 350)
  const searchTerm = search.trim() ? debouncedSearch : ""
  const [material, setMaterial] =
    useState<PublicResourceFilters["material"]>("ALL")
  const [category, setCategory] = useState("ALL")
  const [categoryName, setCategoryName] = useState("")
  const [sort, setSort] = useState<PublicResourceFilters["sort"]>("newest")
  const query = usePublicResources(
    { search: searchTerm, material, category, sort },
    searchTerm === initialSearch.trim() &&
      material === "ALL" &&
      category === "ALL" &&
      sort === "newest"
      ? initialResources
      : undefined
  )
  const sentinel = useRef<HTMLDivElement>(null)
  const { fetchNextPage, hasNextPage, isFetching, isFetchNextPageError } = query
  useEffect(() => {
    const target = sentinel.current
    if (!target || !hasNextPage || isFetching || isFetchNextPageError) return
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) void fetchNextPage()
      },
      { rootMargin: "200px" }
    )
    observer.observe(target)
    return () => observer.disconnect()
  }, [fetchNextPage, hasNextPage, isFetching, isFetchNextPageError])
  const resources = Array.from(
    new Map(
      query.data?.pages
        .flatMap((page) => page.data)
        .map((item) => [item.id, item]) ?? []
    ).values()
  )
  const filtered = Boolean(
    search.trim() || material !== "ALL" || category !== "ALL"
  )

  return (
    <section
      id="resource-library"
      aria-labelledby="resource-library-title"
      className="scroll-mt-28 bg-[#fffdfa] px-4 py-16 sm:scroll-mt-32 sm:px-6 sm:py-20 lg:px-8 lg:py-24"
    >
      <div className="mx-auto max-w-7xl space-y-8">
        <div className="max-w-2xl space-y-3">
          <h2
            id="resource-library-title"
            className="text-2xl font-semibold tracking-tight sm:text-3xl"
          >
            Explore the library
          </h2>
          <p className="text-muted-foreground">
            Browse guidance, documents, videos and learning platforms shared by
            Y-VIA. These resources are available to everyone.
          </p>
        </div>
        <div className="space-y-4">
          <Tabs
            value={material}
            onValueChange={(value) => {
              if (
                value === "ALL" ||
                value === "DOCUMENTS" ||
                value === "VIDEOS" ||
                value === "PLATFORMS"
              )
                setMaterial(value)
            }}
          >
            <TabsList aria-label="Resource format">
              <TabsTrigger value="ALL">All</TabsTrigger>
              <TabsTrigger value="DOCUMENTS">
                <FileText aria-hidden="true" /> Documents
              </TabsTrigger>
              <TabsTrigger value="VIDEOS">
                <Play aria-hidden="true" /> Videos
              </TabsTrigger>
              <TabsTrigger value="PLATFORMS">
                <Globe aria-hidden="true" /> Learning platforms
              </TabsTrigger>
            </TabsList>
          </Tabs>
          <ListToolbar
            actions={
              <Button
                variant="outline"
                size="icon"
                className="bg-card"
                aria-label="Refresh resources"
                title="Refresh resources"
                aria-busy={query.isFetching}
                disabled={query.isFetching}
                onClick={() => void query.refetch()}
              >
                <RotateCcw
                  aria-hidden="true"
                  className={
                    query.isFetching
                      ? "motion-safe:animate-spin motion-safe:[animation-direction:reverse]"
                      : undefined
                  }
                />
              </Button>
            }
            primaryControl={
              <SearchField
                label="Search resources"
                value={search}
                maxLength={200}
                onChange={(next) => setSearch(next)}
              />
            }
          >
            <div className="min-w-0 flex-1 basis-48 sm:max-w-64">
              <PublicResourceCategoryFilter
                value={category}
                selectedName={categoryName}
                onChange={(value, name) => {
                  setCategory(value)
                  setCategoryName(name)
                }}
              />
            </div>
            <div className="min-w-0 flex-1 basis-40 sm:max-w-44">
              <Select
                value={sort}
                items={sortItems}
                onValueChange={(value) => {
                  if (
                    value === "newest" ||
                    value === "oldest" ||
                    value === "title"
                  )
                    setSort(value)
                }}
              >
                <SelectTrigger
                  className="w-full bg-card"
                  aria-label="Sort resources"
                >
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {sortItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </ListToolbar>
        </div>
        {query.isPending ? (
          <div
            role="status"
            aria-label="Loading resources"
            aria-busy="true"
            className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3"
          >
            {[0, 1, 2].map((item) => (
              <Card
                key={item}
                aria-hidden="true"
                className="gap-0 py-0 shadow-none"
              >
                <Skeleton className="aspect-video rounded-none" />
                <CardContent className="flex flex-1 flex-col gap-4 p-5 sm:p-6">
                  <Skeleton className="h-5 w-28" />
                  <Skeleton className="h-6 w-4/5" />
                  <Skeleton className="h-5 w-24" />
                  <Skeleton className="mt-2 h-7 w-28" />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : query.isError && !query.data ? (
          <div role="alert" className="space-y-3 py-10 text-center">
            <p>Resources could not be loaded. Please try again.</p>
            <Button variant="outline" onClick={() => void query.refetch()}>
              Try again
            </Button>
          </div>
        ) : resources.length ? (
          <ul
            aria-busy={isFetching || search.trim() !== searchTerm}
            className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3"
          >
            {resources.map((resource) => (
              <ResourceCard key={resource.id} resource={resource} />
            ))}
          </ul>
        ) : (
          <ListEmptyState
            icon={LibraryBig}
            title="Resources are on their way"
            description="Public resources will appear here when they are available."
            filtered={filtered}
            onReset={() => {
              setSearch("")
              setMaterial("ALL")
              setCategory("ALL")
              setCategoryName("")
            }}
          />
        )}
        <div ref={sentinel} className="flex justify-center" aria-live="polite">
          {query.hasNextPage && (
            <Button
              variant="outline"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              {query.isFetchingNextPage
                ? "Loading more…"
                : query.isFetchNextPageError
                  ? "Try loading more again"
                  : "Load more resources"}
            </Button>
          )}
        </div>
      </div>
    </section>
  )
}
