# AffectUI integration

The following free components are vendored unmodified from the MIT-licensed [affectUI repository](https://github.com/flohoeller/affectui), commit `a4e167e722a339204e4df293816d6df5c47effdc`.

- Empty State (clean): empty result, review and session views
- Code Block (clean): real original model JSON and local API commands
- Thinking Loader (clean): actual extraction progress supplied as a controlled phase
- Resizable (clean): document and analysis panes
- Segmented Control (clean): view and review filters where applicable

The components are themed with their documented CSS variables and receive actual application state. No generated agent trees, tool calls, synthetic timelines, confidence scores, or unrelated finance metrics are displayed. The license is included in `web/public/licenses/affectui-MIT.txt`.

## Complementary primitives

The workbench uses the actual Radix Dropdown Menu, Tooltip, Dialog and Popover packages
(pinned in `web/package.json`) for keyboard-accessible popups, portal positioning,
focus management and modal semantics. They are styled locally without adding a
competing theme library. [Radix Primitives](https://www.radix-ui.com/primitives)
is MIT licensed; see `web/public/licenses/radix-primitives-MIT.txt`.

The protocol workbench uses the same 64px header, Atkinson typography and
Meridian palette as the dashboard. Document preview and analysis are resizable
with keyboard or pointer controls; narrow screens switch between the two panes.
Document search uses PDF.js text from the selected local file only. Matches are
reported per page rather than conflated with cited clinical evidence, and
image-only pages may have no searchable text. The original PDF is unchanged.
The generated FastAPI Swagger reference remains available as its own standard
documentation surface; the workbench Code tab provides a polished copyable
command for the real local endpoint.
