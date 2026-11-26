// MtBridgeBootstrap.cs
// ====================
// Tiny doorstop entrypoint (mscorlib-only references!). Doorstop's early
// target load cannot resolve UnityEngine/Harmony references, so this
// bootstrap waits for the right moment and manually loads the real
// MtBridge.dll (which carries all Unity logic), then invokes its entry.

using System;
using System.Reflection;

namespace Doorstop
{
    public static class Entrypoint
    {
        public static void Start()
        {
            try
            {
                string here = System.IO.Path.GetDirectoryName(
                    Assembly.GetExecutingAssembly().Location);
                Assembly full = Assembly.LoadFrom(
                    System.IO.Path.Combine(here, "MtBridge.dll"));
                Type entry = full.GetType("AliceShimadaBot.Entrypoint", true);
                // Doorstop entry runs on the engine's main thread; record its
                // managed thread id so the plugin can identify main-thread
                // log callbacks later (one-shot main-thread dispatch).
                Type comp = full.GetType("AliceShimadaBot.MtBridgeComponent", true);
                if (comp != null)
                {
                    FieldInfo mainThread = comp.GetField("MainThreadId");
                    if (mainThread != null)
                    {
                        mainThread.SetValue(null,
                            System.Threading.Thread.CurrentThread.ManagedThreadId);
                    }
                }
                entry.GetMethod("Start").Invoke(null, null);
            }
            catch (System.Exception exc)
            {
                try
                {
                    System.IO.File.WriteAllText(
                        System.IO.Path.Combine(
                            System.IO.Path.GetDirectoryName(
                                Assembly.GetExecutingAssembly().Location),
                            "boot.log"),
                        "bootstrap failed: " + exc);
                }
                catch (System.Exception) { }
            }
        }
    }
}
