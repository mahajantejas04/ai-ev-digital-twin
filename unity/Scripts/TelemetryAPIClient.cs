using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Networking;

namespace EVDigitalTwin
{
    /// <summary>
    /// Polls the FastAPI REST API (/api/fleet) and updates Unity FleetManager.
    /// Supports both Standalone Desktop builds (via UnityWebRequest) and WebGL browser integration.
    /// </summary>
    public class TelemetryAPIClient : MonoBehaviour
    {
        [Header("Backend API Configuration")]
        public string apiBaseUrl = "http://127.0.0.1:8000/api";
        public float pollIntervalSeconds = 1.5f;

        private void Start()
        {
            StartCoroutine(PollFleetRoutine());
        }

        private IEnumerator PollFleetRoutine()
        {
            while (true)
            {
                yield return StartCoroutine(FetchFleetData());
                yield return new WaitForSeconds(pollIntervalSeconds);
            }
        }

        private IEnumerator FetchFleetData()
        {
            string url = $"{apiBaseUrl}/fleet";
            using (UnityWebRequest req = UnityWebRequest.Get(url))
            {
                req.timeout = 5;
                yield return req.SendWebRequest();

                if (req.result == UnityWebRequest.Result.Success)
                {
                    string json = req.downloadHandler.text;
                    try
                    {
                        var response = JsonUtility.FromJson<FleetResponse>(json);
                        if (response != null && response.fleet != null)
                        {
                            FleetManager.Instance?.UpdateFleetState(response.fleet);
                        }
                    }
                    catch (Exception ex)
                    {
                        Debug.LogWarning($"[TelemetryAPIClient] JSON Parse error: {ex.Message}");
                    }
                }
                else
                {
                    Debug.LogWarning($"[TelemetryAPIClient] API request failed: {req.error}");
                }
            }
        }
    }

    [Serializable]
    public class FleetResponse
    {
        public int total_vehicles;
        public int healthy_count;
        public int warning_count;
        public int maintenance_count;
        public float average_soh;
        public List<TelemetryData> fleet;
    }
}
