using System;
using System.Reflection;
using ColossalFramework;
using ColossalFramework.Plugins;
using UnityEngine;

namespace RealGlass
{
    /// <summary>
    /// Whether the Light and Shade mod is installed and enabled. The water's Wave contrast is for its sky
    /// only: without it the row is not shown and the effect is off (the author's call, 2026-12-31).
    /// </summary>
    public static class LightAndShade
    {
        private const string AssemblyName = "LightAndShade";

        /// <summary>Seconds between two looks at the list of mods: it is long, and the water asks every frame.</summary>
        private const float Interval = 5f;

        private static bool _on;
        private static float _lookedAt = float.NegativeInfinity;

        /// <summary>Installed and enabled, looked up at most every <see cref="Interval"/> s. Never throws.</summary>
        public static bool On
        {
            get
            {
                float now = Time.realtimeSinceStartup;
                if (now - _lookedAt >= Interval)
                {
                    _lookedAt = now;
                    bool on = Look();
                    if (on != _on)
                        Log.Msg("Light and Shade is " + (on ? "on: the water's wave contrast is available" : "off: no wave contrast on the water"));
                    _on = on;
                }

                return _on;
            }
        }

        private static bool Look()
        {
            try
            {
                foreach (PluginManager.PluginInfo plugin in Singleton<PluginManager>.instance.GetPluginsInfo())
                {
                    if (!plugin.isEnabled)
                        continue;

                    foreach (Assembly assembly in plugin.GetAssemblies())
                    {
                        if (assembly.GetName().Name == AssemblyName)
                            return true;
                    }
                }
            }
            catch (Exception)
            {
                // No list of mods to read: as if absent.
            }

            return false;
        }
    }
}
