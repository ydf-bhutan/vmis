# Site images

Static photography served from `/images/...`. Reference images through
`lib/site-images.ts` (`siteImages`, `authImages`) rather than hard-coding paths.

| Folder         | Contents                                        |
| -------------- | ----------------------------------------------- |
| `brand/`       | Logo and YDF emblem                             |
| `hero/`        | Landing and About hero photographs              |
| `programmes/`  | Nurture A Tree, Walk the Talk and UPSHIFT cards |
| `about/`       | Landing "About Y-VIA" photographs               |
| `people/`      | Royal guidance portraits                        |
| `backgrounds/` | Decorative artwork (page hero, event banner)    |
| `auth/`        | Login / signup slider photographs               |

Add a new image to the matching folder, then register it in `lib/site-images.ts`
with its pixel size. Keep file names lowercase, hyphenated and descriptive.
