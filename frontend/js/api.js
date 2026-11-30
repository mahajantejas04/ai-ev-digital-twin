/**
 * API Client Module
 * Provides unified communication with FastAPI backend endpoints.
 * Automatically resolves origin to support both localhost and remote cloud hosting.
 */

const API_BASE = window.location.origin.includes("localhost") || window.location.origin.includes("127.0.0.1")
    ? (window.location.port === "8000" ? "" : "http://127.0.0.1:8000")
    : (window.location.protocol === "file:" || !window.location.origin || window.location.origin === "null" ? "http://127.0.0.1:8000" : "");


const API = {
    async request(endpoint, options = {}) {
        const url = `${API_BASE}/api${endpoint}`;
        try {
            const res = await fetch(url, {
                headers: {
                    "Content-Type": "application/json",
                    ...options.headers
                },
                ...options
            });
            if (!res.ok) {
                const errData = await res.json().catch(() => ({}));
                throw new Error(errData.detail || `HTTP error ${res.status}: ${res.statusText}`);
            }
            return await res.json();
        } catch (err) {
            console.error(`API Error on ${endpoint}:`, err);
            throw err;
        }
    },

    // Health
    async checkHealth() {
        const url = `${API_BASE}/health`;
        const res = await fetch(url);
        return await res.json();
    },

    // Fleet
    async getFleetOverview() {
        return this.request("/fleet");
    },

    async resetFleet() {
        return this.request("/fleet/reset", { method: "POST" });
    },

    // Vehicle Digital Twin
    async getVehicle(vehicleId) {
        return this.request(`/vehicles/${vehicleId}`);
    },

    async setVehicleStatus(vehicleId, status, targetPower = null) {
        return this.request(`/vehicles/${vehicleId}/status`, {
            method: "POST",
            body: JSON.stringify({ status, target_power_kw: targetPower })
        });
    },

    async getVehicleHistory(vehicleId, limit = 50) {
        return this.request(`/vehicles/${vehicleId}/history?limit=${limit}`);
    },

    // Simulation Controls
    async getSimulationStatus() {
        return this.request("/simulation/status");
    },

    async startSimulation() {
        return this.request("/simulation/start", { method: "POST" });
    },

    async pauseSimulation() {
        return this.request("/simulation/pause", { method: "POST" });
    },

    async resetSimulation() {
        return this.request("/simulation/reset", { method: "POST" });
    },

    async setSimulationSpeed(speed) {
        return this.request("/simulation/speed", {
            method: "POST",
            body: JSON.stringify({ speed: parseFloat(speed) })
        });
    },

    async setSimulationScenario(scenario) {
        return this.request("/simulation/scenario", {
            method: "POST",
            body: JSON.stringify({ scenario })
        });
    },

    async stepSimulation(dtSeconds = 1.0) {
        return this.request("/simulation/step", {
            method: "POST",
            body: JSON.stringify({ dt_seconds: dtSeconds })
        });
    },

    // Predictive Maintenance Alerts
    async getMaintenanceAlerts(params = {}) {
        const query = new URLSearchParams(params).toString();
        return this.request(`/maintenance/alerts${query ? "?" + query : ""}`);
    },

    async resolveAlert(alertId) {
        return this.request(`/maintenance/alerts/${alertId}/resolve`, { method: "POST" });
    },

    // Machine Learning Benchmarks & Prediction
    async getMLMetrics() {
        return this.request("/ml/metrics");
    },

    async getDatasetInfo() {
        return this.request("/ml/dataset");
    },

    async predictTelemetry(telemetry) {
        return this.request("/ml/predict", {
            method: "POST",
            body: JSON.stringify(telemetry)
        });
    }
};

window.API = API;
