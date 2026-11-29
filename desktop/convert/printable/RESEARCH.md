# Research: how to bring Claude into this project (and what it can't legally do)

Written before spending any Claude credits. Sources are linked inline.

## 1. "Agent controls the screen and types into Claude" is not allowed

Anthropic's Consumer Terms of Service, section 3, item 7 (<https://www.anthropic.com/legal/consumer-terms>):

> Except when you are accessing our Services via an Anthropic API Key or where we
> otherwise explicitly permit it, to access the Services through automated or
> non-human means, whether through a bot, script, or otherwise.

Driving claude.ai in a browser, or clicking through Claude Desktop with an
automation tool, is automated access to a consumer service. Anthropic tightened
and enforced this in February 2026, and accounts using subscription credentials
through third-party harnesses were suspended
(<https://www.theregister.com/software/2026/02/20/anthropic_clarifies_ban_on_third_party_tool_access_to_claude/>).

**Decision: do not automate claude.ai or Claude Desktop.** The Windows-MCP stays
installed for legitimate desktop automation, but not for this.

## 2. The MSIX Claude Desktop is also the wrong tool technically

Claude Desktop here is the Store/MSIX build
(`...\Packages\Claude_pzs8sxrjxfjjc\...`). Known, open problems:

| issue | effect |
|---|---|
| #25579, #26073 | config is read from the virtualised path; "Edit Config" opens a different file |
| #25600 | local MCP servers silently ignored in the Store build; resolved only by installing the non-Store build |
| #370, #98498 | MSIX spawns plugin/stdio servers from non-virtualised paths, so they fail |
| #46064 | MSIX sandbox excludes user PATH, so `uv`/`uvx` is not found without a full path |

Even with a correct config (which is now written, with the full `uvx.exe` path),
this is a coin flip. Not a foundation to build a workflow on.

## 3. The sanctioned route already exists on this machine: `claude -p`

`claude` CLI **v2.1.76** is installed at `C:\Users\muhri\.local\bin\claude.exe`.
Anthropic documents headless use explicitly
(<https://code.claude.com/docs/en/headless>), including piping and CI, which is
the "otherwise explicitly permit it" case.

What matters for us:

| flag | use here |
|---|---|
| `-p` / `--print` | one-shot run, prints the result, exits non-zero on failure |
| `--mcp-config` | give Claude the Blender MCP so it can act in Blender |
| `--allowedTools` | allow only `mcp__blender__*` (minimal permission set) |
| `--output-format stream-json` | machine-readable events, including `mcp_server_errors` |
| `--max-turns`, `--max-budget-usd` | hard caps on an unattended run |
| `--resume <session>` | continue the same conversation later |

Advantages over screen control: no screenshots (cheap), deterministic, no
GUI to mis-click, transcripts saved to disk, and the account can be swapped by
changing one environment variable.

**Authentication is the one blocker:** it currently prints
`Not logged in · Please run /login`. Two compliant options:

1. **API key** (`ANTHROPIC_API_KEY`, Anthropic Console) — pay per token, covered
   by the Commercial Terms, and explicitly the sanctioned automation path. This
   is the only option that works without a Claude subscription.
2. **Pro/Max subscription** via `claude setup-token` → `CLAUDE_CODE_OAUTH_TOKEN`.
   Cheaper per token, but requires a paid plan; the user has said they do not
   have one.

Note a free claude.ai account is not usable by Claude Code at all, so "switch
accounts when credits run out" only works if each account has API credit.

## 4. Blender MCP: what it actually gives Claude

`mcp-for-blender` is **not** a sculpting tool. Its relevant tools are:

- `execute_blender_code` — run Python in the live Blender
- `look` — viewport / camera / auto-framed multi-view sheet, solid, material,
  rendered, wireframe or x-ray; this is Claude's eyes
- `get_scene_info`, asset search/import, image and video generation

So Claude sculpts by writing `bpy` code and checking it with `look`. That loop is
worth something, but it means the output quality is bounded by code-writing and
visual judgement, not by a brush engine.

## 5. The likeliest biggest win is a nozzle, not a model

The Kobra 4 takes quick-swap nozzles in **0.25 / 0.4 / 0.6 / 0.8 mm** (0.25 mm is
brass, ~$15; no 0.2 mm exists for this hotend)
(<https://store.anycubic.com/products/nozzle>).

Published comparisons of 0.2–0.25 vs 0.4 mm on miniatures: at 0.08–0.10 mm layers
the layer lines essentially disappear, edges and lettering stay crisp, and a
figure "had a face" where the 0.4 mm version had none — at roughly 3–4× the print
time, with more clogs unless the filament is dry.

This matters because of our own measurements: at a 0.5 mm voxel a raised edge
saturates near **0.35 mm**, and the face is ~28 mm wide. A 0.25 mm nozzle prints
a 0.25 mm line, so the head is currently being printed *coarser than the mesh it
came from*. Recommendation:

| part | nozzle | layer |
|---|---|---|
| head, face, hair | **0.25 mm** | 0.08–0.10 mm |
| torso, legs, skirt, base, backdrop | 0.4 mm | 0.16–0.20 mm |

Dry the filament, drop the speed for the 0.25 run, and expect the head to go from
~29 min to a few hours. That is a cheaper and more certain improvement to the
face than another geometry pass.

## 6. What the research changes about the plan

| original plan | verdict |
|---|---|
| agent drives Claude Desktop via Windows-MCP | **dropped** — prohibited (ToS 3.7) and technically fragile (MSIX) |
| Claude Desktop + Blender MCP | works only on the non-Store build; keep as a manual fallback |
| `claude -p` + Blender MCP, orchestrated here | **recommended** — sanctioned, cheap, scriptable, resumable |
| head/hair rebuild by Claude | still the right scope; give it `CLAUDE_BRIEF.md` and the 9 photos |
| "everything needs refinement" | scope to head+hair, pose, Boko, props — the rest already slices and matches |

## 7. Recommended next actions, in order

1. Decide the auth route for `claude -p`: API key (pay per token) or a Pro/Max
   plan. Without one, the fallback is manual prompting.
2. Buy the 0.25 mm nozzle; it changes the print, not the model, and needs no
   modelling work.
3. Run one bounded `claude -p` session on the head+hair only, with
   `--max-budget-usd` set, `--mcp-config` pointed at Blender, and the brief as
   the prompt.
4. Verify every result here by slicing — Claude's "done" does not count.
