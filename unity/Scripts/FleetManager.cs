using System;
using System.Collections.Generic;
using UnityEngine;

namespace EVDigitalTwin
{
    /// <summary>
    /// Manages the fleet of EVVehicleTwin objects in Unity scene.
    /// Handles camera target framing and vehicle selection events.
    /// </summary>
    public class FleetManager : MonoBehaviour
    {
        public static FleetManager Instance { get; private set; }

        [Header("Scene References")]
        public Transform cameraRig;
        public List<EVVehicleTwin> vehicles = new List<EVVehicleTwin>();

        public string SelectedVehicleId { get; private set; } = "EV-001";

        public event Action<string> OnVehicleSelected;

        private void Awake()
        {
            if (Instance != null && Instance != this)
            {
                Destroy(gameObject);
                return;
            }
            Instance = this;
        }

        public void SelectVehicle(string vehicleId)
        {
            SelectedVehicleId = vehicleId;
            Debug.Log($"[FleetManager] Vehicle selected: {vehicleId}");

            var target = vehicles.Find(v => v.vehicleId == vehicleId);
            if (target != null && cameraRig != null)
            {
                cameraRig.position = target.transform.position + new Vector3(0, 4.0f, -8.0f);
                cameraRig.LookAt(target.transform.position + Vector3.up);
            }

            OnVehicleSelected?.Invoke(vehicleId);

            // Forward selection to WebGL JS if running in browser
            WebGLBridge.NotifyBrowserVehicleSelected(vehicleId);
        }

        public void UpdateFleetState(List<TelemetryData> fleetList)
        {
            foreach (var telemetry in fleetList)
            {
                var twin = vehicles.Find(v => v.vehicleId == telemetry.id);
                if (twin != null)
                {
                    twin.UpdateFromTelemetry(telemetry);
                }
            }
        }
    }
}
