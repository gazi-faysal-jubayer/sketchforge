# Headless use and large files

## What "headless" means here
SolidWorks has no true server mode. `SWMCP_MODE=headless` (or `auto` when nothing is running) starts an **invisible** SolidWorks through COM. It still needs:
- a license (it uses a seat like any session), and
- a logged-in Windows desktop session. It won't run as a Windows service or under a disconnected scheduled task.

Things the server does to keep an invisible instance from hanging:
- Documents open and save with the silent options, so no prompts appear.
- During launch, a watcher presses OK on SolidWorks message boxes, such as *"Toolbar information is inconsistent"* after a crash. Otherwise an invisible instance would wait on them forever. It only does this for an instance the server is launching.
- Every call has a timeout (`SWMCP_TIMEOUT`). After one, `sw_connect(mode="restart")` kills and restarts the instance, but only if the server launched it.
- On exit it shuts SolidWorks down cleanly first, and kills it only as a fallback. A hard kill is what triggers that toolbar notice next time.
- Point picks are verified. Without a real view, SolidWorks sometimes "selects" the wrong edge or face for a point, so every pick is checked against the point and retried with short rays when it's off.

## Large files
| Need | Do |
|---|---|
| Open a big assembly fast | `doc_open(path, mode="lightweight")` |
| Just look or measure, read-only | `doc_open(path, mode="ldr")` (Large Design Review) or `mode="viewonly"` |
| Huge feature trees | `model_info(what=["features"], offset=…, limit=…)` is paged; `asm_components` is paged too |
| Long rebuilds | raise `SWMCP_TIMEOUT` |
| Many repeated features | pattern them. Geometry patterns are on by default, and patterns, mirrors and component patterns run with graphics and feature-tree updates paused. |
| Many repeated parts | `component_pattern`: instances share one file and need no mates |
| Fewer tokens per turn | `SWMCP_TOOLS=…` to load only the groups you use |

## Speed notes
- A headless launch sets `CommandInProgress`, which speeds up out-of-process calls noticeably.
- One SolidWorks API call is one cross-process round trip, so the tools batch work inside a single tool call (a whole sketch, every hole of a `holes` call) instead of making many small calls.
