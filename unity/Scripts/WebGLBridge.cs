using System.Runtime.InteropServices;
using UnityEngine;

namespace EVDigitalTwin
{
    /// <summary>
    /// JavaScript-to-Unity C# Interop Bridge for WebGL builds.
    /// Enables bi-directional events between HTML dashboard and Unity 3D scene.
    /// </summary>
    public static class WebGLBridge
    {
#if UNITY_WEBGL && !UNITY_EDITOR
        [DllImport("__Internal")]
        private static extern void OnUnityVehicleSelected(string vehicleId);
#endif

        public static void NotifyBrowserVehicleSelected(string vehicleId)
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            try
            {
                OnUnityVehicleSelected(vehicleId);
            }
            catch (System.Exception e)
            {
                Debug.LogWarning($"WebGL Bridge failed: {e.Message}");
            }
#else
            Debug.Log($"[WebGLBridge Mock] Vehicle selected in Unity: {vehicleId}");
#endif
        }
    }
}
