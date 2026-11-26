// MtBridgePlugin.cs
// ==================
// MtBridge, doorstop-direct edition. Restores the MtBridge loopback link
// into MateEngine X without any mod loader (the engine's Mono is a
// stripped profile: no Module.GetPEKind, no TcpListener, no SceneModule,
// no two-arg AmbiguousMatchException, no RuntimeHelpers.PrepareMethod -
// BepInEx's preloaders, HarmonyX and MonoMod are all unusable here).
//
// Assembly layout (single DLL + tiny bootstrap, D:\Apps\MateEngine\MtBridge\):
//   MtBridgeBootstrap.dll - mscorlib-only doorstop target; records the main
//     thread id and defers to this assembly's Entrypoint.Start.
//   MtBridge.dll          - everything below. Compiled WITH a reference to
//     the engine's own Assembly-CSharp.dll, so VRMLoader /
//     UniversalBlendshapes are strongly typed.
//
// Main-thread arming: a worker thread waits for Assembly-CSharp, then hooks
// Application.focusChanged (a public static event this stripped build still
// ships). Unity dispatches it on the main thread whenever the window gains
// or loses focus, so the first focus change creates the bridge component as
// a proper scene object with Update. If no focus change ever arrives, a
// watchdog falls back to off-thread creation (listener binds; Update
// delivery is then not guaranteed).
//
// Socket I/O: entirely on the main thread, non-blocking, pumped once per
// Update. Threads spawned inside this Mono either fail to JIT or hang in
// Poll(), so nothing here relies on them. NOTE for maintainers: this
// System.dll is trimmed - Socket.Receive(byte[]) and Socket.Available do
// NOT exist, and Mono resolves method references at JIT time, so a single
// missing overload makes the whole containing method unJITtable. Use
// Receive(byte[], int, int, SocketFlags) and Send(byte[], int, int,
// SocketFlags) only.
//
// exp drives expressions through the engine's own UpdateState ->
// VRMBlendShapeProxy.SetValues/Apply pathway, so mouth values are
// inherently sticky (mouth keys never overlap blink keys, so natural
// blinking coexists with lip-sync).
//
// Protocol: byte-compatible with desktop/mate_bridge.py.

using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Threading;
using UnityEngine;

namespace AliceShimadaBot
{
    // -- doorstop entrypoint (called on the Unity main thread, early) --------

    public static class Entrypoint
    {
        private static Thread _worker;

        public static void Start()
        {
            Trace("doorstop entry reached");
            _worker = new Thread(BootstrapWorker);
            _worker.IsBackground = true;
            _worker.Start();
        }

        private static void Trace(string msg)
        {
            try
            {
                File.AppendAllText(BootLogPath(),
                    DateTime.Now.ToString("HH:mm:ss.fff") + "  " + msg + "\n");
            }
            catch (Exception) { }
        }

        internal static string BootLogPath()
        {
            return Path.Combine(
                Path.GetDirectoryName(typeof(Entrypoint).Assembly.Location) ?? ".",
                "boot.log");
        }

        private static void BootstrapWorker()
        {
            try
            {
                // Thread-safe readiness check: poll the AppDomain only
                // (Unity API calls crash when made off the main thread).
                var deadline = DateTime.UtcNow.AddMinutes(5);
                Assembly game = null;
                while (DateTime.UtcNow < deadline)
                {
                    foreach (Assembly asm in AppDomain.CurrentDomain.GetAssemblies())
                    {
                        if (asm.GetName().Name == "Assembly-CSharp") { game = asm; break; }
                    }
                    if (game != null) break;
                    Thread.Sleep(500);
                }
                if (game == null) { Trace("Assembly-CSharp never appeared"); return; }
                Trace("Assembly-CSharp found");

                // give the first scene a moment to settle before patching
                Thread.Sleep(2500);
                Trace("settled");

                try
                {
                    // MonoMod/Harmony are unusable on this stripped Mono
                    // (PrepareMethod / AmbiguousMatchException both missing),
                    // and UnitySynchronizationContext is not reachable from a
                    // worker thread. One-shot main-thread dispatch instead:
                    // Application.logMessageReceived fires on the thread that
                    // produced the log, and Unity's main thread logs plenty
                    // during scene setup - so the first main-thread log hands
                    // us the main thread for arming.
                    MtBridgeComponent.HookMainThread();
                    Trace("log hook armed");

                    // Watchdog: if no main-thread log arrives, fall back to
                    // off-thread arming (listener binds; Update delivery is
                    // then the known risk).
                    var armDeadline = DateTime.UtcNow.AddSeconds(90);
                    while (!MtBridgeComponent.IsArmed && DateTime.UtcNow < armDeadline)
                        Thread.Sleep(500);
                    if (!MtBridgeComponent.IsArmed)
                    {
                        MtBridgeComponent.ArmOffThread();
                        Trace("armed off-thread (watchdog fallback)");
                    }
                }
                catch (Exception exc)
                {
                    Trace("arm failed: " + exc);
                }
            }
            catch (Exception exc)
            {
                Trace("bootstrap crashed: " + exc);
            }
        }
    }

    // -- bridge component -----------------------------------------------------

    public class MtBridgeComponent : MonoBehaviour
    {
        // Set by the bootstrap at doorstop entry (main thread).
        public static int MainThreadId;

        private static bool _armed;
        private static bool _logHooked;

        public static bool IsArmed { get { return _armed; } }

        // -- one-shot main-thread dispatch via log callbacks ----------------------
        //
        // This engine's stripped UnityEngine.Application has no public
        // logMessageReceived events, but the native side still dispatches logs
        // through the private static delegate fields
        // Application.s_LogCallbackHandler (main-thread logs) and
        // s_LogCallbackHandlerThreaded. Injecting our delegate into those
        // fields gives us a safe main-thread entry: the first main-thread log
        // hands us the main thread for arming. Field access itself touches no
        // native Unity state.

        private static Delegate _logHook;

        public static void HookMainThread()
        {
            if (_logHooked) return;
            _logHooked = true;
            try
            {
                // Vector 1: public static focusChanged event - Unity dispatches
                // it on the main thread when the game window gains/loses focus.
                Application.focusChanged += OnFocusChanged;
                Trace("focus hook subscribed");
            }
            catch (Exception exc)
            {
                Trace("focus hook failed: " + exc);
            }
            try
            {
                // Vector 2: private static log delegate fields.
                FieldInfo fh = typeof(UnityEngine.Application).GetField(
                    "s_LogCallbackHandler",
                    BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public);
                FieldInfo ft = typeof(UnityEngine.Application).GetField(
                    "s_LogCallbackHandlerThreaded",
                    BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public);
                MethodInfo mi = typeof(MtBridgeComponent).GetMethod("OnLogAnyThread",
                    BindingFlags.Static | BindingFlags.NonPublic);
                if (fh == null || mi == null)
                {
                    Trace("log hook: fields not found");
                    return;
                }
                Delegate d = Delegate.CreateDelegate(fh.FieldType, mi);
                _logHook = d;
                foreach (FieldInfo f in new FieldInfo[] { fh, ft })
                {
                    object cur = f.GetValue(null);
                    f.SetValue(null,
                        cur is Delegate ? Delegate.Combine((Delegate)cur, d) : d);
                }
                Trace("log hooks injected (mainThreadId=" + MainThreadId + ")");
            }
            catch (Exception exc)
            {
                Trace("log hook failed: " + exc);
            }
        }

        // Runs on the main thread on every window focus change.
        private static void OnFocusChanged(bool focus)
        {
            Trace("focus event focus=" + focus + " tid="
                  + Thread.CurrentThread.ManagedThreadId);
            if (_armed) return;
            if (MainThreadId == 0
                || Thread.CurrentThread.ManagedThreadId != MainThreadId) return;
            try { Application.focusChanged -= OnFocusChanged; }
            catch (Exception) { }
            ArmOnMainThread();
        }

        private static void OnLogAnyThread(string condition, string stackTrace,
            LogType type)
        {
            if (_armed) return;
            if (MainThreadId == 0
                || Thread.CurrentThread.ManagedThreadId != MainThreadId) return;
            UnhookMainThread();
            ArmOnMainThread();
        }

        private static void UnhookMainThread()
        {
            try
            {
                if (_logHook == null) return;
                foreach (string name in new string[] {
                             "s_LogCallbackHandler", "s_LogCallbackHandlerThreaded" })
                {
                    FieldInfo f = typeof(UnityEngine.Application).GetField(name,
                        BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public);
                    if (f == null) continue;
                    object cur = f.GetValue(null);
                    if (cur is Delegate)
                        f.SetValue(null, Delegate.Remove((Delegate)cur, _logHook));
                }
                _logHook = null;
            }
            catch (Exception) { }
        }

        private static readonly Dictionary<string, float> StickyOverlay =
            new Dictionary<string, float>(StringComparer.OrdinalIgnoreCase);
        private static bool StickyLocked;
        private static readonly object Gate = new object();

        private Socket _listener;
        private readonly List<Client> _clients = new List<Client>();

        private class Client
        {
            public Socket Sock;
            public readonly StringBuilder Buf = new StringBuilder();
            public DateTime Last;
        }

        // -- arming ---------------------------------------------------------------

        // Must run on the main thread (via the Application.focusChanged
        // callback or a main-thread log callback) so the component is a
        // first-class scene object with Update/LateUpdate.
        public static void ArmOnMainThread()
        {
            if (_armed) return;
            _armed = true;
            try
            {
                GameObject go = new GameObject("MtBridgeHost");
                UnityEngine.Object.DontDestroyOnLoad(go);
                go.AddComponent<MtBridgeComponent>();
                Trace("component armed on main thread");
            }
            catch (Exception exc)
            {
                Trace("arm failed: " + exc);
            }
        }

        // Watchdog fallback used only when no main-thread callback ever
        // fires: the listener still binds; Update delivery is the known risk.
        public static void ArmOffThread()
        {
            if (_armed) return;
            _armed = true;
            try
            {
                GameObject go = new GameObject("MtBridgeHost");
                go.AddComponent<MtBridgeComponent>();
                Trace("component armed off-thread");
            }
            catch (Exception exc)
            {
                Trace("off-thread arm failed: " + exc);
            }
        }

        private static void Trace(string msg)
        {
            try
            {
                File.AppendAllText(Entrypoint.BootLogPath(),
                    DateTime.Now.ToString("HH:mm:ss.fff") + "  " + msg + "\n");
            }
            catch (Exception) { }
        }

        // -- component lifecycle ----------------------------------------------------

        private void Awake()
        {
            Trace("component awake");
            int port = ResolvePort();
            try
            {
                // The engine's Mono System.dll is stripped (no TcpListener);
                // raw sockets only.
                _listener = new Socket(AddressFamily.InterNetwork,
                    SocketType.Stream, ProtocolType.Tcp);
                _listener.Bind(new IPEndPoint(IPAddress.Loopback, port));
                _listener.Listen(8);
                // All socket work happens on the main thread from Update:
                // threads spawned inside this engine's Mono either never run
                // or hang in Poll(), so the listener is non-blocking and
                // pumped once per frame (<=66 ms at 15 FPS).
                _listener.Blocking = false;
                Debug.Log("[MtBridge] listening on 127.0.0.1:" + port);
                Trace("listener up (main-thread pump) on 127.0.0.1:" + port);
                SelfTest(port);
            }
            catch (Exception exc)
            {
                Debug.LogError("[MtBridge] listener failed: " + exc.Message);
                Trace("listener FAILED: " + exc);
            }
        }

        private void OnDestroy()
        {            for (int i = 0; i < _clients.Count; i++)
            {
                try { _clients[i].Sock.Close(); } catch (Exception) { }
            }
            _clients.Clear();
            if (_listener != null)
            {
                try { _listener.Close(); } catch (Exception) { }
                _listener = null;
            }
        }

        private static int ResolvePort()
        {
            string v = Environment.GetEnvironmentVariable("MT_BRIDGE_PORT");
            int port;
            if (!string.IsNullOrEmpty(v) && int.TryParse(v.Trim(), out port) && port > 0)
                return port;
            return 8495;
        }

        // -- TCP plumbing (raw Socket: TcpListener is stripped) ----------------------

        // In-process loopback self-test: proves whether this engine's Mono
        // socket stack can round-trip TCP at all (send from an internal
        // client to our own listener). Bounded by receive timeouts.
        private void SelfTest(int port)
        {
            Socket cli = null, srv = null;
            try
            {
                cli = new Socket(AddressFamily.InterNetwork,
                    SocketType.Stream, ProtocolType.Tcp);
                cli.ReceiveTimeout = 2000;
                cli.Connect(new IPEndPoint(IPAddress.Loopback, port));
                _listener.Blocking = true;
                srv = _listener.Accept();
                srv.ReceiveTimeout = 2000;
                srv.Blocking = true;
                cli.Send(Encoding.UTF8.GetBytes("selftest\n"));
                byte[] buf = new byte[64];
                int n = srv.Receive(buf, 0, buf.Length, SocketFlags.None);
                Trace("selftest srv recv n=" + n
                      + " [" + Sanitize(Encoding.UTF8.GetString(buf, 0, Math.Max(n, 0))) + "]");
                srv.Send(Encoding.UTF8.GetBytes("ok\n"));
                n = cli.Receive(buf, 0, buf.Length, SocketFlags.None);
                Trace("selftest cli recv n=" + n
                      + " [" + Sanitize(Encoding.UTF8.GetString(buf, 0, Math.Max(n, 0))) + "]");
            }
            catch (Exception exc) { Trace("selftest failed: " + exc.Message); }
            finally
            {
                try { if (cli != null) cli.Close(); } catch (Exception) { }
                try { if (srv != null) srv.Close(); } catch (Exception) { }
                try { _listener.Blocking = false; } catch (Exception) { }
            }
        }

        private void PumpAccept()
        {
            while (true)
            {
                Socket s;
                try { s = _listener.Accept(); }
                catch (SocketException exc)
                {
                    if (exc.SocketErrorCode != SocketError.WouldBlock)
                        Trace("accept err " + exc.SocketErrorCode);
                    return;
                }
                catch (Exception exc) { Trace("accept err " + exc.Message); return; }
                try { s.Blocking = false; } catch (Exception) { }
                _clients.Add(new Client { Sock = s, Last = DateTime.UtcNow });
                Trace("client accepted n=" + _clients.Count);
            }
        }

        private void PumpClients()
        {
            byte[] one = new byte[4096];
            for (int i = _clients.Count - 1; i >= 0; i--)
            {
                Client c = _clients[i];
                bool drop = false;
                try
                {
                    int n = c.Sock.Receive(one, 0, one.Length, SocketFlags.None);
                    if (n <= 0) drop = true;
                    else
                    {
                        c.Last = DateTime.UtcNow;
                        c.Buf.Append(Encoding.UTF8.GetString(one, 0, n));
                        ProcessLines(c);
                    }
                }
                catch (SocketException exc)
                {
                    if (exc.SocketErrorCode != SocketError.WouldBlock) drop = true;
                }
                catch (Exception exc) { Trace("client err: " + exc.Message); drop = true; }
                // Long-lived links are normal for the bot (viseme streams,
                // the daemon reply reader); only reap truly idle clients.
                if (!drop && (DateTime.UtcNow - c.Last).TotalSeconds > 1800) drop = true;
                if (drop)
                {
                    try { c.Sock.Close(); } catch (Exception) { }
                    _clients.RemoveAt(i);
                    Trace("client dropped n=" + _clients.Count);
                }
            }
        }

        private void ProcessLines(Client c)
        {
            while (true)
            {
                string acc = c.Buf.ToString();
                int nl = acc.IndexOf('\n');
                if (nl < 0) return;
                string line = acc.Substring(0, nl).TrimEnd('\r').Trim();
                c.Buf.Remove(0, nl + 1);
                if (line.Length == 0) continue;
                List<string> replies;
                try { replies = Execute(line); }
                catch (Exception exc)
                {
                    replies = new List<string>();
                    replies.Add("err " + Sanitize(exc.Message));
                }
                Send(c.Sock, replies);
            }
        }

        private void Update()
        {
            if (_listener == null) return;
            PumpAccept();
            PumpClients();
        }

        private static void Send(Socket client, List<string> replies)
        {
            if (replies == null || replies.Count == 0) return;
            var sb = new StringBuilder();
            foreach (string r in replies) sb.Append(r).Append('\n');
            try
            {
                byte[] bytes = Encoding.UTF8.GetBytes(sb.ToString());
                client.Send(bytes);
            }
            catch (Exception) { }
        }

        // -- command dispatch ---------------------------------------------------------

        private List<string> Execute(string line)
        {
            string[] parts = line.Split(' ');
            string cmd = parts[0];
            List<string> outp = new List<string>();

            if (cmd == "ping") { outp.Add("pong"); return outp; }
            if (cmd == "sys")
            {
                outp.Add("sys datapath " + Sanitize(Application.dataPath));
                return outp;
            }
            if (cmd == "probe") { return CmdProbe(false, outp); }
            if (cmd == "probeall") { return CmdProbe(true, outp); }
            if (cmd == "avinfo") { return CmdAvinfo(outp); }
            if (cmd == "preset" || cmd == "mouth") { return CmdPreset(parts, outp); }
            if (cmd == "exp") { return CmdExp(parts, outp); }
            if (cmd == "lock") { return CmdLock(parts, outp); }
            if (cmd == "ereset") { return CmdEreset(outp); }
            if (cmd == "equery") { return CmdEquery(outp); }
            if (cmd == "reset") { return CmdReset(outp); }
            if (cmd == "load") { return CmdLoad(line, outp); }
            if (cmd == "show") { return CmdShow(outp); }
            if (cmd == "roots") { return CmdRoots(outp); }
            if (cmd == "tree") { return CmdTree(parts, outp); }

            outp.Add("err " + Sanitize(line));
            return outp;
        }

        // -- renderer inventory -----------------------------------------------------------

        private List<SkinnedMeshRenderer> ModelRenderers()
        {
            var list = new List<SkinnedMeshRenderer>();
            foreach (SkinnedMeshRenderer r in UnityEngine.Object.FindObjectsByType<SkinnedMeshRenderer>(
                FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (r == null || r.sharedMesh == null) continue;
                list.Add(r);
            }
            return list;
        }

        private static string PathOf(Transform t)
        {
            var sb = new StringBuilder();
            BuildPath(t, sb);
            return sb.ToString();
        }

        private static void BuildPath(Transform t, StringBuilder sb)
        {
            if (t.parent != null)
            {
                BuildPath(t.parent, sb);
                sb.Append('/');
            }
            sb.Append(t.name.Replace(' ', '_'));
        }

        private static int FindShape(SkinnedMeshRenderer r, string name)
        {
            Mesh mesh = r.sharedMesh;
            if (mesh == null) return -1;
            for (int i = 0; i < mesh.blendShapeCount; i++)
                if (mesh.GetBlendShapeName(i) == name)
                    return i;
            return -1;
        }

        private static int FindShapeLoose(SkinnedMeshRenderer r, string name)
        {
            Mesh mesh = r.sharedMesh;
            if (mesh == null) return -1;
            for (int i = 0; i < mesh.blendShapeCount; i++)
            {
                string n = mesh.GetBlendShapeName(i);
                if (n.Equals(name, StringComparison.OrdinalIgnoreCase)) return i;
                if (n.Replace(' ', '_').Equals(name, StringComparison.OrdinalIgnoreCase)) return i;
            }
            return -1;
        }

        private List<string> CmdProbe(bool includeInactive, List<string> outp)
        {
            List<SkinnedMeshRenderer> all = ModelRenderers();
            int total = all.Count;
            int activeCount = 0, statics = 0, staticsActive = 0;
            var rows = new List<string>();

            foreach (SkinnedMeshRenderer r in all)
            {
                bool active = r.gameObject.activeInHierarchy && r.enabled;
                if (active) activeCount++;
                if (!includeInactive && !active) continue;
                Mesh mesh = r.sharedMesh;
                var sb = new StringBuilder();
                sb.Append(includeInactive ? "probeall renderer=" : "probe renderer=");
                sb.Append(Sanitize(PathOf(r.transform)));
                sb.Append(" root=").Append(Sanitize(r.transform.root.name));
                sb.Append(" active=").Append(active ? "True" : "False");
                sb.Append(" shapes=").Append(mesh.blendShapeCount);
                for (int i = 0; i < mesh.blendShapeCount; i++)
                    sb.Append(' ').Append(i).Append(':')
                      .Append(Sanitize(mesh.GetBlendShapeName(i)));
                rows.Add(sb.ToString());
            }

            foreach (Renderer any in UnityEngine.Object.FindObjectsByType<Renderer>(
                FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                SkinnedMeshRenderer skip = any as SkinnedMeshRenderer;
                if (skip != null) continue;
                MeshFilter mf = any.GetComponent<MeshFilter>();
                if (mf == null || mf.sharedMesh == null) continue;
                bool active = any.gameObject.activeInHierarchy && any.enabled;
                statics++;
                if (active) staticsActive++;
                if (!includeInactive && !active) continue;
                rows.Add("probeall static=" + Sanitize(any.name)
                         + " root=" + Sanitize(any.transform.root.name)
                         + " mesh=" + Sanitize(mf.sharedMesh.name)
                         + " active=" + (active ? "True" : "False"));
            }

            if (includeInactive)
                outp.Add("probeall total=" + total
                         + " active=" + activeCount
                         + " statics=" + statics
                         + " staticsActive=" + staticsActive);
            foreach (string row in rows) outp.Add(row);
            if (outp.Count == 0) outp.Add("err probe no renderers");
            return outp;
        }

        // -- engine-typed commands (VRMLoader / UniversalBlendshapes) -----------------------

        private List<string> CmdAvinfo(List<string> outp)
        {
            VRMLoader loader = UnityEngine.Object.FindObjectOfType<VRMLoader>();
            if (loader == null)
            {
                outp.Add("avinfo err: VRMLoader not found");
                return outp;
            }
            bool loading = GetPrivate(loader, "isLoading") is bool && (bool)GetPrivate(loader, "isLoading");
            outp.Add("avinfo isLoading=" + (loading ? "True" : "False")
                     + " currentModel=" + NameOfGO(GetPrivate(loader, "currentModel") as GameObject)
                     + " mainModel=" + NameOfGO(loader.mainModel));
            return outp;
        }

        private static string NameOfGO(GameObject go)
        {
            if (go == null) return "";
            return Sanitize(go.name);
        }

        private static object GetPrivate(object instance, string field)
        {
            if (instance == null) return null;
            FieldInfo fi = instance.GetType().GetField(field,
                BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
            return fi != null ? fi.GetValue(instance) : null;
        }

        private static void CallUpdateState(UniversalBlendshapes ubs,
            string key, float value)
        {
            MethodInfo mi = typeof(UniversalBlendshapes).GetMethod("UpdateState",
                BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic,
                null,
                new Type[] { typeof(string), typeof(float), typeof(float), typeof(float) },
                null);
            if (mi == null)
                throw new InvalidOperationException("UpdateState not found");
            mi.Invoke(ubs, new object[] { key, value, 25f, 0.05f });
        }

        private List<string> CmdShow(List<string> outp)
        {
            VRMLoader loader = UnityEngine.Object.FindObjectOfType<VRMLoader>();
            if (loader == null)
            {
                outp.Add("show err VRMLoader not found");
                return outp;
            }
            outp.Add("show done main=" + NameOfGO(loader.mainModel)
                     + " current=" + NameOfGO(GetPrivate(loader, "currentModel") as GameObject));
            return outp;
        }

        private List<string> CmdLoad(string line, List<string> outp)
        {
            string path = line.Length > 5 ? line.Substring(5).Trim() : "";
            if (path.Length == 0)
            {
                outp.Add("err load missing path");
                return outp;
            }
            VRMLoader loader = UnityEngine.Object.FindObjectOfType<VRMLoader>();
            if (loader == null)
            {
                outp.Add("err load unavailable (VRMLoader not found)");
                return outp;
            }
            try
            {
                loader.LoadVRM(path);
                outp.Add("load queued path=" + Sanitize(path));
            }
            catch (Exception exc)
            {
                outp.Add("err load failed: " + Sanitize(exc.Message));
            }
            return outp;
        }

        // -- weight driving -------------------------------------------------------------------

        private List<string> CmdPreset(string[] parts, List<string> outp)
        {
            if (parts.Length < 3)
            {
                outp.Add("err preset needs <shape> <weight>");
                return outp;
            }
            float w;
            if (!float.TryParse(parts[2], System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out w))
            {
                outp.Add("err preset bad weight");
                return outp;
            }
            w = Mathf.Clamp01(w);
            string shape = parts[1];
            int hits = 0;
            foreach (SkinnedMeshRenderer r in ModelRenderers())
            {
                int idx = FindShapeLoose(r, shape);
                if (idx < 0) continue;
                r.SetBlendShapeWeight(idx, w * 100f);
                hits++;
            }
            outp.Add("applied " + Sanitize(shape) + " " + FormatW(w) + " hits=" + hits);
            return outp;
        }

        private static string FormatW(float w)
        {
            return w.ToString("0.0###", System.Globalization.CultureInfo.InvariantCulture);
        }

        // exp: drive the expression through the ENGINE's own pathway
        // (UniversalBlendshapes.UpdateState -> VRMBlendShapeProxy), so the
        // value is sticky by construction and natural blinking continues.
        private List<string> CmdExp(string[] parts, List<string> outp)
        {
            if (parts.Length < 3)
            {
                outp.Add("exp err missing args");
                return outp;
            }
            string key = parts[1];
            float w;
            if (!float.TryParse(parts[2], System.Globalization.NumberStyles.Float,
                System.Globalization.CultureInfo.InvariantCulture, out w))
            {
                outp.Add("exp err " + Sanitize(key) + " bad weight");
                return outp;
            }
            w = Mathf.Clamp01(w);
            string shape = ResolveShapeKey(key);
            if (shape == null)
            {
                outp.Add("exp err " + Sanitize(key) + " no shape on current model");
                return outp;
            }
            UniversalBlendshapes ubs = UnityEngine.Object.FindObjectOfType<UniversalBlendshapes>();
            if (ubs == null)
            {
                outp.Add("exp err " + Sanitize(key) + " UniversalBlendshapes not found");
                return outp;
            }
            try
            {
                // UpdateState(key, value, fadeSpeed, minHoldTime): the same
                // call the engine's own driver makes each frame. A high
                // fadeSpeed makes the value apply within one frame.
                CallUpdateState(ubs, shape, w);
                lock (Gate) StickyOverlay[shape] = w;
                outp.Add("exp done " + Sanitize(key) + " " + FormatW(w) + " hits=1");
            }
            catch (Exception exc)
            {
                outp.Add("exp err " + Sanitize(key) + " " + Sanitize(exc.Message));
            }
            return outp;
        }

        // VRM preset keys -> engine state keys: VRM0 legacy names, VRM1 Fcl_*
        // names, kana vowel shapes, and custom:<name> for an exact key.
        private static readonly string[][] AliasTable = new string[][]
        {
            new string[] { "aa", "aa", "Fcl_MTH_A", "mouth_a", "あ", "a" },
            new string[] { "ih", "ih", "Fcl_MTH_I", "mouth_i", "い", "i" },
            new string[] { "ou", "ou", "Fcl_MTH_O", "mouth_u", "う", "u" },
            new string[] { "ee", "ee", "Fcl_MTH_E", "mouth_e", "え", "e" },
            new string[] { "oh", "oh", "Fcl_MTH_O", "mouth_o", "お", "o" },
            new string[] { "blink", "Blink", "blink", "Fcl_EYE_Close", "eye_close" },
            new string[] { "blinkLeft", "blinkLeft", "blink_l", "Fcl_EYE_Close_L", "wink_l" },
            new string[] { "blinkRight", "blinkRight", "blink_r", "Fcl_EYE_Close_R", "wink_r" },
            new string[] { "happy", "Joy", "happy", "Fcl_FACE_Joy", "にこり" },
            new string[] { "angry", "Angry", "angry", "Fcl_FACE_Angry", "怒り" },
            new string[] { "sad", "Sorrow", "sad", "Fcl_FACE_Sorrow", "困る" },
            new string[] { "surprised", "surprised", "Fcl_FACE_Surprised" },
            new string[] { "relaxed", "relaxed", "Fcl_FACE_Relaxed" },
            new string[] { "neutral", "Neutral", "neutral" },
            new string[] { "lookUp", "LookUp", "lookUp", "Fcl_EYE_LookUp", "look_up" },
            new string[] { "lookDown", "LookDown", "lookDown", "Fcl_EYE_LookDown", "look_down" },
            new string[] { "lookLeft", "LookLeft", "lookLeft", "Fcl_EYE_LookLeft", "look_left" },
            new string[] { "lookRight", "LookRight", "lookRight", "Fcl_EYE_LookRight", "look_right" },
        };

        private static string ResolveShapeKey(string key)
        {
            if (key.StartsWith("custom:", StringComparison.OrdinalIgnoreCase))
                return key.Substring(7);
            foreach (string[] row in AliasTable)
            {
                if (!row[0].Equals(key, StringComparison.OrdinalIgnoreCase)) continue;
                // The engine's UpdateState accepts VRM0 preset keys directly
                // (vrm0Presets/vrm10KeyMap normalize them internally), so the
                // canonical name works even without a mesh-side match.
                return row[1];
            }
            return null;
        }

        private List<string> CmdLock(string[] parts, List<string> outp)
        {
            bool on = parts.Length > 1 && parts[1] == "1";
            if (on)
            {
                StickyLocked = true;
                ZeroAll();  // zero residual engine-written weights at takeover
            }
            else
            {
                StickyLocked = false;
                lock (Gate) StickyOverlay.Clear();
            }
            outp.Add("lock done");
            return outp;
        }

        private List<string> CmdEreset(List<string> outp)
        {
            lock (Gate) StickyOverlay.Clear();
            int zeroed = ZeroAll();
            outp.Add("ereset done zeroed=" + zeroed);
            return outp;
        }

        private List<string> CmdEquery(List<string> outp)
        {
            var sb = new StringBuilder("equery");
            lock (Gate)
            {
                foreach (KeyValuePair<string, float> kv in StickyOverlay)
                    sb.Append(' ').Append(Sanitize(kv.Key)).Append('=')
                      .Append(FormatW(kv.Value));
            }
            outp.Add(sb.ToString());
            return outp;
        }

        private List<string> CmdReset(List<string> outp)
        {
            lock (Gate) StickyOverlay.Clear();
            // Clear any sticky exp state in the engine driver too.
            UniversalBlendshapes ubs = UnityEngine.Object.FindObjectOfType<UniversalBlendshapes>();
            if (ubs != null)
            {
                lock (Gate)
                {
                    foreach (KeyValuePair<string, float> kv in StickyOverlay)
                    {
                        try { CallUpdateState(ubs, kv.Key, 0f); }
                        catch (Exception) { }
                    }
                }
            }
            int zeroed = ZeroAll();
            outp.Add("reset done zeroed=" + zeroed);
            return outp;
        }

        private static int ZeroAll()
        {
            int zeroed = 0;
            foreach (SkinnedMeshRenderer r in UnityEngine.Object.FindObjectsByType<SkinnedMeshRenderer>(
                FindObjectsInactive.Include, FindObjectsSortMode.None))
            {
                if (r == null || r.sharedMesh == null) continue;
                Mesh m = r.sharedMesh;
                for (int i = 0; i < m.blendShapeCount; i++)
                {
                    float cur = r.GetBlendShapeWeight(i);
                    if (Mathf.Abs(cur) > 0.0001f)
                    {
                        r.SetBlendShapeWeight(i, 0f);
                        zeroed++;
                    }
                }
            }
            return zeroed;
        }

        // -- scene introspection -----------------------------------------------------------
        // Scene APIs are stripped from this engine build; roots/tree derive
        // from scene transforms instead.

        private List<string> CmdRoots(List<string> outp)
        {
            var seen = new HashSet<string>();
            foreach (Transform t in UnityEngine.Object.FindObjectsByType<Transform>(
                FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                if (t == null || t.parent != null) continue;
                seen.Add(Sanitize(t.name));
            }
            var names = new List<string>(seen);
            names.Sort();
            var sb = new StringBuilder("roots ").Append(names.Count);
            foreach (string n in names) sb.Append(' ').Append(n);
            outp.Add(sb.ToString());
            return outp;
        }

        private List<string> CmdTree(string[] parts, List<string> outp)
        {
            if (parts.Length < 2)
            {
                outp.Add("err tree needs <name>");
                return outp;
            }
            string target = parts[1];
            Transform found = null;
            foreach (Transform t in UnityEngine.Object.FindObjectsByType<Transform>(
                FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                if (t == null || t.parent != null) continue;
                if (t.name.Replace(' ', '_') == target) { found = t; break; }
            }
            if (found == null)
            {
                outp.Add("err tree " + Sanitize(target) + " not found");
                return outp;
            }
            var sb = new StringBuilder("tree ").Append(Sanitize(target));
            foreach (Transform child in found)
                sb.Append(' ').Append(Sanitize(child.name));
            outp.Add(sb.ToString());
            return outp;
        }

        private static string Sanitize(string s)
        {
            if (s == null) return "";
            return s.Replace(' ', '_').Replace('\n', '_').Replace('\r', '_');
        }
    }
}
