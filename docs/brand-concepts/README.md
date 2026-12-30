# Clinical ARM logo directions

Clinical Automated Research Mining is a local protocol-extraction and evidence review workbench. These original abstract vector options are intended to distinguish the product from generic medical iconography. The marks are sized to work in the sidebar and as a browser favicon.

- Armature: abstract structural A.
- Meridian: two offset arcs around a shared core.
- Facet: modular three-part geometry.
- Index: rhythmic forward-leaning forms.

These are proposals only. The existing UI, favicon, README branding, inference, and review workflow are unchanged pending selection.

## Selected direction

Meridian is selected for the frontend refinement. Its revised palette is academic navy `#26467C`, mineral blue `#6488CA` and frost `#F0F4FD`. The sidebar and favicon use this original geometry; model and research workflow are unchanged.

## Frontend refinement geometry

The sidebar and protocol dropper use restrained, border-led surfaces. Rounded
corners remain the fallback. Supporting browsers opt into `corner-shape:
squircle` with the compensated convex radius multiplier `1.840896415`. Hover
scale is reserved for enabled, pointer-interactive navigation actions:
`scale(1.01)`, `300ms cubic-bezier(0, 0, .5, 1)`. Touch and reduced-motion
users do not receive decorative scaling. The passive dropper card and its
component-local drop surface are not scaled; progress reflects real local file
reads, not a simulated upload.

## Workspace avatar

The default illustration is a locally generated Notionists avatar by Zoish via
DiceBear (@dicebear/core and @dicebear/notionists 9.4.3), licensed under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Its ink is adapted
to the Meridian palette. [Source style](https://www.dicebear.com/styles/notionists/).
One bundled SVG is shared by the workspace and author rows; the app never sends
user names or document information to an avatar service. This is a default
illustration, not a real identity or profile photograph.

## Typography

The workbench uses Atkinson Hyperlegible Next for controls, protocol metadata,
evidence text and data tables, and Atkinson Hyperlegible Mono for code, keyboard
shortcuts and monospaced values. The Braille Institute's font family emphasizes
distinct letterforms and numerals. Both are pinned to Fontsource 6.0.0 and bundled
by Vite, including common Latin extensions and mathematical symbols, without a
remote font service. The original PDF's own typography is not changed.
[Font family](https://www.brailleinstitute.org/freefont/) •
[Next source](https://github.com/googlefonts/atkinson-hyperlegible-next) •
[Mono source](https://github.com/googlefonts/atkinson-hyperlegible-next-mono).
The SIL Open Font License texts are included in `web/public/licenses/`.

The shared type tokens distinguish page titles (34px/600; 27px on narrow
screens), modal headings (22px/600), section headings (17px/600),
record names and values (16px/550 or 400), controls (15px/500),
secondary metadata (14px), captions (12px) and section eyebrows (11px).
Source text and result values use generous line spacing; numbers in
structured rows use tabular numerals. This hierarchy preserves the compact
layout and reference dropper sizes rather than scaling all text indiscriminately.

## Dashboard layout refinement

The dashboard uses a shared content gutter across its local-workspace breadcrumb,
page heading, protocol intake and pipeline list. Visual grouping and spacing
follow the supplied before/after dashboard reference: clear section hierarchy,
compact control rows, restrained separators, and meaningful icon usage. Model
status reflects the local health response, and unopened sample documents are
not counted as imported files. The file dropper retains its measured card and
drop-surface dimensions and component-scoped behavior. The dashboard is a local
research workbench, so it does not invent traffic, performance or trend data.

## Model identity marks

Clinical ARM v3 uses a standalone folded-apex glyph, a new abstract A-shaped model identity in indigo and mineral blue. It is distinct from the Studio’s Meridian logo and is used only to identify the fine-tuned adapter. The original Qwen model uses the unmodified official Qwen mark bundled locally from [QwenLM/Qwen-MM-Plugins](https://github.com/QwenLM/Qwen-MM-Plugins/blob/c7f2c01b77dffe99368eb521deb932624186d9aa/src/capabilities/video-edit/skill/assets/images/qwen-icon.svg). Upstream repository license: Apache 2.0 (included in `web/public/licenses/qwen-Apache-2.0.txt`); Qwen branding remains the property of its owner. Use is solely for identification of the base model, not an affiliation or endorsement. Compare both displays the two marks, not a third invented model. Model identifiers, weights, API payloads and exported results remain unchanged.
