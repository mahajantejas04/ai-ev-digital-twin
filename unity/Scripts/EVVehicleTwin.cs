using System;
using UnityEngine;

namespace EVDigitalTwin
{
    /// <summary>
    /// Represents an individual 3D Virtual Electric Vehicle in Unity.
    /// Synchronizes telemetry, battery glow, and status halo with backend Digital Twin state.
    /// </summary>
    public class EVVehicleTwin : MonoBehaviour
    {
        [Header("Vehicle Identification")]
        public string vehicleId = "EV-001";
        public string vehicleName = "CyberPulse GT";

        [Header("Visual Components")]
        public MeshRenderer bodyRenderer;
        public MeshRenderer batteryRenderer;
        public MeshRenderer haloRenderer;
        public Transform[] wheels;

        [Header("Telemetry State")]
        [Range(0, 100)] public float soc = 80.0f;
        [Range(0, 100)] public float soh = 98.0f;
        public float packVoltage = 400.0f;
        public float packCurrent = 0.0f;
        public float packTemperature = 25.0f;
        public float internalResistanceMohm = 50.0f;
        public string status = "Parked";
        public string healthCategory = "Healthy";
        public bool isAnomaly = false;

        private Material _haloMaterial;
        private Material _batteryMaterial;

        private void Awake()
        {
            if (haloRenderer != null) _haloMaterial = haloRenderer.material;
            if (batteryRenderer != null) _batteryMaterial = batteryRenderer.material;
        }

        private void Update()
        {
            // Rotate wheels if vehicle is En Route (driving)
            if (status == "En Route" && wheels != null)
            {
                float rotSpeed = 360.0f * Time.deltaTime;
                foreach (var wheel in wheels)
                {
                    if (wheel != null) wheel.Rotate(Vector3.right, rotSpeed, Space.Self);
                }
            }

            // Animate subtle floating halo
            if (haloRenderer != null)
            {
                haloRenderer.transform.Rotate(Vector3.up, 30.0f * Time.deltaTime, Space.World);
            }
        }

        /// <summary>
        /// Updates vehicle state from telemetry JSON payload.
        /// </summary>
        public void UpdateFromTelemetry(TelemetryData data)
        {
            this.soc = data.soc;
            this.soh = data.soh;
            this.packVoltage = data.voltage;
            this.packCurrent = data.current;
            this.packTemperature = data.temperature;
            this.internalResistanceMohm = data.internal_resistance_mohm;
            this.status = data.status;
            this.healthCategory = data.health_category;
            this.isAnomaly = data.is_anomaly;

            UpdateVisualIndicators();
        }

        private void UpdateVisualIndicators()
        {
            // 1. Halo Color
            if (_haloMaterial != null)
            {
                Color haloColor = Color.green;
                if (healthCategory == "Maintenance Required")
                {
                    haloColor = Color.red;
                }
                else if (healthCategory == "Inspection Recommended" || isAnomaly)
                {
                    haloColor = new Color(1.0f, 0.6f, 0.0f); // Amber
                }
                _haloMaterial.color = haloColor;
            }

            // 2. Battery Pack Thermal Glow
            if (_batteryMaterial != null)
            {
                Color glowColor = Color.green;
                if (packTemperature > 45.0f) glowColor = Color.red;
                else if (packTemperature > 36.0f) glowColor = new Color(1.0f, 0.5f, 0.0f);

                _batteryMaterial.SetColor("_EmissionColor", glowColor);
            }
        }

        private void OnMouseDown()
        {
            // Notify fleet manager of user selection
            FleetManager.Instance?.SelectVehicle(this.vehicleId);
        }
    }

    [Serializable]
    public class TelemetryData
    {
        public string id;
        public string name;
        public string status;
        public float soc;
        public float soh;
        public float predicted_soh;
        public float voltage;
        public float current;
        public float temperature;
        public float internal_resistance_mohm;
        public string health_category;
        public bool is_anomaly;
    }
}
