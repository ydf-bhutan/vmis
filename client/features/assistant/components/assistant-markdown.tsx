"use client"

import { ArrowRight } from "lucide-react"
import Link from "next/link"
import { memo } from "react"
import Markdown, { type Components } from "react-markdown"
import remarkGfm from "remark-gfm"
import { Button } from "@/components/ui/button"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { cn } from "cn"

const platformRoute =
  /^\/(?:dashboard(?:\/[\w-]+)*|login|register|coordinators|resources)(?:\?[^\s\\#]*)?(?:#[^\s\\]*)?$/

type MarkdownNode = {
  type: string
  value?: string
  url?: string
  children?: MarkdownNode[]
  data?: { hProperties?: Record<string, string> }
}

function markdownText(node: MarkdownNode): string {
  return node.value ?? node.children?.map(markdownText).join("") ?? ""
}

function remarkResponsiveTables() {
  function visit(node: MarkdownNode) {
    if (node.type !== "table") {
      node.children?.forEach(visit)
      return
    }
    const [header, ...rows] = node.children ?? []
    const labels = header?.children?.map(markdownText) ?? []
    for (const row of rows) {
      row.children?.forEach((cell, index) => {
        cell.data ??= {}
        cell.data.hProperties ??= {}
        if (index === 0) {
          cell.data.hProperties["data-mobile-cell"] = "title"
        } else {
          cell.data.hProperties["data-mobile-label"] = labels[index] ?? ""
        }
      })
    }
  }
  return visit
}

// Older answers can quote a dashboard path as inline code.
function remarkDashboardPaths() {
  function convert(node: MarkdownNode) {
    if (node.type === "link" || node.type === "linkReference") return
    node.children = node.children?.map((child) => {
      if (
        child.type === "inlineCode" &&
        child.value?.startsWith("/dashboard") &&
        platformRoute.test(child.value)
      ) {
        return {
          type: "link",
          url: child.value,
          children: [{ type: "text", value: "Open page" }],
        }
      }
      convert(child)
      return child
    })
  }
  return convert
}

const components: Components = {
  a: ({ href, title, children }) => {
    if (!href) return <span>{children}</span>
    if (platformRoute.test(href)) {
      return (
        <Button
          variant="outline"
          size="sm"
          nativeButton={false}
          render={<Link href={href} prefetch={false} title={title} />}
          className="h-auto min-h-7 max-w-full whitespace-normal"
        >
          {children}
          <ArrowRight aria-hidden="true" data-icon="inline-end" />
        </Button>
      )
    }
    const external = /^(?:https?:)?\/\//i.test(href)
    return (
      <a
        href={href}
        title={title}
        target={external ? "_blank" : undefined}
        rel={external ? "noopener noreferrer" : undefined}
        className="text-primary underline underline-offset-2 hover:no-underline"
      >
        {children}
      </a>
    )
  },
  // Do not load model-supplied remote images, which could track readers.
  img: ({ alt }) => <span>{alt ? `[Image: ${alt}]` : "[Image]"}</span>,
  table: ({ children }) => (
    <Table responsive className="min-w-max">
      {children}
    </Table>
  ),
  thead: ({ children }) => <TableHeader>{children}</TableHeader>,
  tbody: ({ children }) => <TableBody>{children}</TableBody>,
  tr: ({ children }) => <TableRow>{children}</TableRow>,
  th: ({ children, align, style }) => (
    <TableHead
      className={
        (align ?? style?.textAlign) === "center"
          ? "text-center"
          : (align ?? style?.textAlign) === "right"
            ? "text-right"
            : undefined
      }
    >
      {children}
    </TableHead>
  ),
  td: ({ children, align, style, node }) => {
    const label = node?.properties["data-mobile-label"]
    return (
      <TableCell
        mobile={
          node?.properties["data-mobile-cell"] === "title" ? "title" : undefined
        }
        mobileLabel={typeof label === "string" ? label : undefined}
        className={
          (align ?? style?.textAlign) === "center"
            ? "text-center"
            : (align ?? style?.textAlign) === "right"
              ? "text-right"
              : undefined
        }
      >
        {children}
      </TableCell>
    )
  },
}

export const AssistantMarkdown = memo(function AssistantMarkdown({
  content,
  className,
}: {
  content: string
  className?: string
}) {
  return (
    <div
      className={cn(
        "min-w-0 space-y-3 text-sm leading-6 [overflow-wrap:anywhere]",
        "[&_h1]:text-lg [&_h1]:font-semibold [&_h2]:text-base [&_h2]:font-semibold [&_h3]:font-semibold [&_h4]:font-semibold [&_h5]:font-semibold [&_h6]:font-semibold",
        "[&_li+li]:mt-1 [&_li>p]:my-1 [&_ol]:list-decimal [&_ol]:pl-5 [&_ul]:list-disc [&_ul]:pl-5",
        "[&_blockquote]:border-l-2 [&_blockquote]:border-border [&_blockquote]:pl-3 [&_blockquote]:text-muted-foreground",
        "[&_pre]:max-w-full [&_pre]:overflow-x-auto [&_pre]:rounded-md [&_pre]:bg-muted [&_pre]:p-3 [&_pre]:text-xs [&_pre]:leading-5",
        "[&_code]:rounded [&_code]:bg-muted [&_code]:px-1 [&_code]:py-0.5 [&_code]:font-mono [&_code]:text-[0.9em] [&_pre_code]:bg-transparent [&_pre_code]:p-0",
        "[&_hr]:border-border [&_input]:mr-1",
        className
      )}
    >
      <Markdown
        remarkPlugins={[
          remarkGfm,
          remarkDashboardPaths,
          remarkResponsiveTables,
        ]}
        components={components}
        skipHtml
      >
        {content}
      </Markdown>
    </div>
  )
})
