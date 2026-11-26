# MtBridge (doorstop-direct)

Loopback control link into **MateEngine X** — restores the TCP bridge the
desktop companion (`desktop/mate_bridge.py`) expects: expression / mouth
driving, model loading, scene probing.

This build replaces the lost mod-loader version with a **doorstop-direct**
one. The engine's bundled Mono is a heavily stripped profile, which rules
out every conventional modding route:

| Missing in this Mono | Killed |
| --- | --- |
| `Module.GetPEKind` | BepInEx 5/6 preloaders |
| two-arg `AmbiguousMatchException` | HarmonyX |
| `RuntimeHelpers.PrepareMethod` | MonoMod.RuntimeDetour |
| `Socket.TcpListener` | reader-thread loopback servers |
| `Socket.Receive(byte[])`, `Socket.Available` | convenience socket code |
| `Application.logMessageReceived` (public event) | event-based main-thread dispatch |

Two non-obvious runtime facts drive the design:

1. **Mono resolves method references at JIT time.** A single missing
   overload makes the *whole containing method* unJITtable — the failure
   looks like a thread that never starts or a socket that never answers.
   Use only the overloads under [Runtime constraints](#runtime-constraints).
2. **Threads created after startup are unreliable** (spawned threads fail
   to JIT; `Socket.Poll(timeout)` never returns). All I/O therefore runs
   on the Unity main thread, non-blocking, pumped from `Update`.

## Files

| File | Role |
| --- | --- |
| `MtBridgePlugin.cs` | All bridge logic: doorstop entry, main-thread arming, TCP pump, command dispatch, expression driving. Compiled against the engine's own `Assembly-CSharp.dll` (typed `VRMLoader` / `UniversalBlendshapes`). |
| `MtBridgeBootstrap.cs` | Tiny mscorlib-only assembly that is the doorstop target. Records the main thread id, then loads and starts `MtBridge.dll`. |
| `build.ps1` | Compiles both with the in-box .NET Framework `csc` (C# 5 only — no `?.`, no string interpolation), stages DLLs into `D:\Apps\MateEngine\MtBridge\`, retargets `doorstop_config.ini`. |

## Install

```powershell
# from the repo root
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\engine_patch\build.ps1
```

`build.ps1` expects the engine at `D:\Apps\MateEngine` (edit `$game` at the
top to change) and the doorstop files already present. It writes:

```
D:\Apps\MateEngine\MtBridge\MtBridge.dll
D:\Apps\MateEngine\MtBridge\MtBridgeBootstrap.dll
```

and sets in `D:\Apps\MateEngine\doorstop_config.ini`:

```ini
enabled=true
target_assembly=MtBridge\MtBridgeBootstrap.dll
```

Then start `MateEngineX.exe`. The bridge listens on `127.0.0.1:8495`
(override with the `MT_BRIDGE_PORT` environment variable).

## Runtime flow

1. Doorstop loads `MtBridgeBootstrap.dll` on the engine's main thread.
   `Entrypoint.Start` records `Thread.CurrentThread.ManagedThreadId` into
   `MtBridgeComponent.MainThreadId`, loads `MtBridge.dll`, and starts its
   `Entrypoint.Start`, which spawns a worker thread.
2. The worker polls the `AppDomain` (no Unity API off the main thread!)
   until `Assembly-CSharp` appears.
3. It subscribes to `Application.focusChanged` — a public static event this
   build still ships. Unity dispatches it **on the main thread**; starting
   the engine normally raises it immediately (window gains focus).
4. On that callback the worker-safe path creates `MtBridgeHost` with
   `MtBridgeComponent`, giving it proper per-frame `Update`.
   If no focus event arrives within 90 s, a watchdog falls back to
   off-thread creation (listener binds; `Update` delivery not guaranteed).
5. `Awake` binds the listener non-blocking. `Update` pumps accepts and
   client reads/writes; commands execute inline on the main thread
   (≤ 66 ms latency at the engine's 15 FPS).

## Protocol

Byte-compatible with `desktop/mate_bridge.py` (which needs no changes):
newline-terminated UTF-8 lines over TCP; every input line gets one or more
reply lines.

```
ping                     -> pong
sys                      -> sys datapath <Application.dataPath>
probe / probeall         -> renderer + blendshape inventory
avinfo                   -> avinfo isLoading=.. currentModel=.. mainModel=..
preset|mouth <shape> <w> -> applied <shape> <w> hits=<n>
exp <preset> <0..1>      -> exp done <key> <w> hits=1   (aa/ih/ou/ee/oh/...)
lock <0|1>               -> overlay lock state
ereset / equery          -> clear / query sticky expression overlay
reset                    -> zero every active overlay key
load <abs path>          -> load queued path=..
show / roots / tree <n>  -> scene introspection
```

`exp` drives the engine's own pathway — `UniversalBlendshapes.UpdateState`
(private, via reflection) → `VRMBlendShapeProxy` `SetValues`/`Apply`. Mouth
keys never overlap blink keys, so natural blinking keeps running during
lip-sync.

## Runtime constraints (important for maintenance)

- **Never call Unity API from non-main threads.** Off-thread
  `FindObjectOfType` access-violates in `UnityPlayer.dll`.
- **Socket overloads that exist here:** `Receive(byte[], int, int,
  SocketFlags)`, `Send(byte[], int, int, SocketFlags)`, `Accept()`,
  `Poll(int, SelectMode)` (avoid — timeouts hang). Do **not** use
  `Receive(byte[])` or `Available`: they are trimmed away.
- **C# 5 only in the bootstrap** (in-box `csc`): no null-conditional
  operator, no string interpolation, no `nameof`.
- `MEModLoader` is a content-folder loader only — the engine loads no
  external assemblies; doorstop is the only entry point.
- Private engine members used via reflection: `VRMLoader.currentModel`,
  `VRMLoader.isLoading`, `UniversalBlendshapes.UpdateState`.

## Troubleshooting

`D:\Apps\MateEngine\MtBridge\boot.log` is the bridge's own trace (delete it
before a test run):

```
doorstop entry reached
Assembly-CSharp found
settled
focus hook subscribed
log hooks injected (mainThreadId=1)
focus event focus=True tid=1
component awake
listener up (main-thread pump) on 127.0.0.1:8495
selftest srv recv n=9 [selftest_]
selftest cli recv n=3 [ok_]
component armed on main thread
```

The in-process `selftest` lines prove the engine's own TCP stack round-trips
before any external client is involved. If `component armed off-thread
(watchdog fallback)` appears instead of a focus event, the engine started
without ever gaining focus — focus the window once.

`MissingMethodException` at runtime means a trimmed overload slipped into a
method; remember Mono fails the whole method at JIT, not at the call site.
