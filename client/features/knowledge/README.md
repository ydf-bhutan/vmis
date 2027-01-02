# Knowledge Base

Staff with `knowledge.read` see the documents and articles Vimo answers from; `knowledge.manage` lets them add, edit, publish, archive and delete. The page lives at `/dashboard/knowledge-base`.

- `pages/knowledge-list-page.tsx`: number cards, search, status, category and review dates. It looks again every three seconds while something is being read. Managers get a menu for each row, and can archive, restore or delete several documents at once. Publishing is not in these menus, because each text must be checked first.
- `pages/knowledge-document-page.tsx`: the state and next step, warnings, details, versions and the exact text Vimo reads.
- `pages/knowledge-form-page.tsx`: one form for adding and editing. A changed file or text becomes a new version; the published version keeps answering until the new one is published.
- `pages/knowledge-text-page.tsx`: corrects what was read from a file. `?section=` opens it at that section. Saving makes a new version.
- `editor/`: the text editor for articles and corrections. `markdown.ts` turns Markdown into the editor's document and back, `parts.ts` cuts long text, and `paste.ts` prepares pasted tables. `isFaithful` opens text as Markdown when the formatted view could lose something.
- `pages/guide-list-page.tsx` and `pages/guide-page.tsx`: the platform guides that ship with VMIS. Staff with `knowledge.manage` change the title and steps, switch a guide off, or go back to the VMIS text. The linked page and who gets a guide cannot be changed here.
- `pages/try-question-page.tsx`: the sections and guides Vimo would find for a question.
- `lib/wording.ts`: plain explanations for every failure and warning code. Add new codes from the server here.

Files go straight to storage through `lib/api/file-upload.ts`. Markdown and text files are named by extension, because browsers often report no type for them. Document text is shown with the assistant's Markdown component, which loads no remote images and ignores HTML.

The server side is `server/app/modules/knowledge`. [How it works](../../../docs/KNOWLEDGE_BASE.md) covers the whole feature.
