# Headless use and large files

## What "headless" means here
SolidWorks has no true server mode. `SKETCHFORGE_MODE=headless` (or `auto` when nothing is running) starts an **invisible** SolidWorks through COM. It still needs:
- a license (it uses a seat like any session), and
- a logged-in Windows desktop session. It won't run as a Windows service or under a disconnected scheduled task.

Things the server does to keep an invisible instance from hanging:
- Documents open and save with the silent options, so no prompts appear.
- During launch, a watcher presses OK on SolidWorks message boxes, such as *"Toolbar information is inconsistent"* after a crash. Otherwise an invisible instance would wait on them forever. It only does this for an instance the server is launching.
- Every call has a timeout (`SKETCHFORGE_TIMEOUT`). After one, `sw_connect(mode="restart")` kills and restarts the instance, but only if the server launched it.
- When the client disconnects, the server closes an invisible SolidWorks it launched. Its unsaved work is discarded, because nobody could see or save it. It exits cleanly first and kills only as a fallback; a hard kill is what triggers that toolbar notice next time. A *visible* instance it launched stays open for you.
- If a client was killed before the server could clean up, the next run adopts the leftover invisible instance. It recognises one as invisible and not under user control, so restart and shutdown work on it. A SolidWorks you started yourself is never adopted.
- Parallel tool calls queue on the one COM thread. Only a call that has **timed out** makes new calls fail fast with "still busy".
- Point picks are verified. Without a real view, SolidWorks sometimes "selects" the wrong edge or face for a point, so every pick is checked against the point and retried with short rays when it's off.

## Large files
| Need | Do |
|---|---|
| Open a big assembly fast | `doc_open(path, mode="lightweight")` |
| Just look or measure, read-only | `doc_open(path, mode="ldr")` (Large Design Review). Component counts there also include pattern entries. |
| Huge feature trees | `model_info(what=["features"], offset=…, limit=…)` is paged; `asm_components` is paged too |
| Long rebuilds | raise `SKETCHFORGE_TIMEOUT` |
| Many repeated features | pattern them. Geometry patterns are on by default, and patterns, mirrors and component patterns run with graphics and feature-tree updates paused. |
| Many repeated parts | `component_pattern`: instances share one file and need no mates |
| Fewer tokens per turn | `SKETCHFORGE_TOOLS=…` to load only the groups you use |

## Speed notes
- A headless launch sets `CommandInProgress`, which speeds up out-of-process calls noticeably.
- One SolidWorks API call is one cross-process round trip, so the tools batch work inside a single tool call (a whole sketch, every hole of a `holes` call) instead of making many small calls.
