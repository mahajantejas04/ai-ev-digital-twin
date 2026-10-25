/**
 * Main Application Controller
 * Orchestrates 3D scene, live telemetry polling, vehicle inspector,
 * predictive maintenance center, and ML benchmark analytics.
 */

document.addEventListener("DOMContentLoaded", () => {
    App.init();
});

const App = {
    selectedVehicleId: "EV-001",
    pollInterval: null,
    fleetCache: [],
    scene3D: null,

    async init() {
        console.log("Initializing EV Digital Twin Platform...");

        // 1. Setup Tab Navigation
        this._setupTabs();

        // 2. Initialize 3D WebGL Scene
        if (window.EVFleet3DScene) {
            this.scene3D = new EVFleet3DScene("three-canvas-container", (selectedId) => {
                this.selectVehicle(selectedId);
            });
        }

        // 3. Initialize Charts
        if (window.ChartManager) {
            ChartManager.initTelemetryCharts();
        }

        // 4. Setup Simulation Controls
        this._setupSimulationControls();

        // 5. Setup Maintenance Center Filters & Actions
        this._setupMaintenanceCenter();

        // 6. Initial Data Load & Start Polling
        await this.refreshFleet();
        await this.loadVehicleDetails(this.selectedVehicleId);
        await this.loadMLBenchmarks();
        await this.loadAlerts();

        // Live polling cadence (1.5 seconds)
        this.pollInterval = setInterval(() => {
            this.pollLoop();
        }, 1500);

        this._setup3DViewControls();
    },

    _setupTabs() {
        const tabBtns = document.querySelectorAll(".nav-tab-btn");
        const tabPanes = document.querySelectorAll(".tab-pane");

        tabBtns.forEach(btn => {
            btn.addEventListener("click", () => {
                const targetTab = btn.getAttribute("data-tab");

                tabBtns.forEach(b => b.classList.remove("active"));
                tabPanes.forEach(p => p.classList.remove("active"));

                btn.classList.add("active");
                const activePane = document.getElementById(targetTab);
                if (activePane) {
                    activePane.classList.add("active");
                }

                // If switching to ML tab, trigger chart resize/render
                if (targetTab === "tab-ml" && this.mlReportCache) {
                    ChartManager.renderMLBenchmarks(this.mlReportCache);
                }
            });
        });
    },

    _setup3DViewControls() {
        const btnOverview = document.getElementById("btn-view-overview");
        const btnFocus = document.getElementById("btn-view-focus");
        const btnTopdown = document.getElementById("btn-view-topdown");
        const btnXray = document.getElementById("btn-view-xray");

        if (btnOverview) {
            btnOverview.addEventListener("click", () => this.scene3D?.resetCameraView("overview"));
        }
        if (btnFocus) {
            btnFocus.addEventListener("click", () => this.scene3D?.resetCameraView("focus"));
        }
        if (btnTopdown) {
            btnTopdown.addEventListener("click", () => this.scene3D?.resetCameraView("topdown"));
        }
        if (btnXray) {
            btnXray.addEventListener("click", () => {
                const isXray = this.scene3D?.toggleXRayMode();
                btnXray.classList.toggle("btn-primary", isXray);
                btnXray.classList.toggle("btn-secondary", !isXray);
                this.showToast(isXray ? "Battery X-Ray Mode: ON" : "Battery X-Ray Mode: OFF");
            });
        }
    },

    _setupSimulationControls() {
        const btnStart = document.getElementById("btn-sim-start");
        const btnPause = document.getElementById("btn-sim-pause");
        const btnReset = document.getElementById("btn-sim-reset");
        const selectSpeed = document.getElementById("select-sim-speed");
        const selectScenario = document.getElementById("select-sim-scenario");

        if (btnStart) {
            btnStart.addEventListener("click", async () => {
                await API.startSimulation();
                this._updateSimControlsUI(true);
                this.showToast("Simulation Started");
            });
        }

        if (btnPause) {
            btnPause.addEventListener("click", async () => {
                await API.pauseSimulation();
                this._updateSimControlsUI(false);
                this.showToast("Simulation Paused");
            });
        }

        if (btnReset) {
            btnReset.addEventListener("click", async () => {
                await API.resetSimulation();
                this._updateSimControlsUI(false);
                await this.refreshFleet();
                await this.loadVehicleDetails(this.selectedVehicleId);
                this.showToast("Simulation Reset to Initial Baseline");
            });
        }

        if (selectSpeed) {
            selectSpeed.addEventListener("change", async (e) => {
                await API.setSimulationSpeed(e.target.value);
                this.showToast(`Simulation Speed: ${e.target.value}x`);
            });
        }

        if (selectScenario) {
            selectScenario.addEventListener("change", async (e) => {
                const scenario = e.target.value;
                await API.setSimulationScenario(scenario);
                this.showToast(`Active Scenario: ${scenario.replace(/_/g, " ")}`);
                await this.refreshFleet();
            });
        }
    },

    _updateSimControlsUI(isRunning) {
        const btnStart = document.getElementById("btn-sim-start");
        const btnPause = document.getElementById("btn-sim-pause");
        const statusBadge = document.getElementById("sim-status-badge");

        if (btnStart && btnPause) {
            btnStart.style.display = isRunning ? "none" : "inline-flex";
            btnPause.style.display = isRunning ? "inline-flex" : "none";
        }
        if (statusBadge) {
            statusBadge.textContent = isRunning ? "RUNNING" : "PAUSED";
            statusBadge.className = `kpi-badge ${isRunning ? "badge-healthy" : "badge-blue"}`;
        }
    },

    async pollLoop() {
        try {
            await this.refreshFleet();
            await this.refreshSimStatus();
            if (this.selectedVehicleId) {
                await this.loadVehicleDetails(this.selectedVehicleId, false);
            }
        } catch (e) {
            console.warn("Poll loop warning:", e);
            const connDot = document.getElementById("conn-dot");
            const connText = document.getElementById("conn-text");
            if (connDot) connDot.classList.add("disconnected");
            if (connText) connText.textContent = "Backend Offline";
        }
    },

    async refreshSimStatus() {
        const status = await API.getSimulationStatus();
        this._updateSimControlsUI(status.is_running);

        const clockEl = document.getElementById("sim-clock-val");
        if (clockEl) clockEl.textContent = status.simulated_time_formatted || "00:00:00";

        const speedSelect = document.getElementById("select-sim-speed");
        if (speedSelect && Math.abs(parseFloat(speedSelect.value) - status.speed_multiplier) > 0.1) {
            speedSelect.value = String(status.speed_multiplier);
        }

        const scenSelect = document.getElementById("select-sim-scenario");
        if (scenSelect && scenSelect.value !== status.active_scenario) {
            scenSelect.value = status.active_scenario;
        }

        const connDot = document.getElementById("conn-dot");
        const connText = document.getElementById("conn-text");
        if (connDot) connDot.classList.remove("disconnected");
        if (connText) connText.textContent = "Backend Active";
    },

    async refreshFleet() {
        const data = await API.getFleetOverview();
        this.fleetCache = data.fleet || [];

        // 1. Update KPI Counters
        document.getElementById("kpi-total-evs").textContent = data.total_vehicles;
        document.getElementById("kpi-healthy-evs").textContent = data.healthy_count;
        document.getElementById("kpi-warning-evs").textContent = data.warning_count;
        document.getElementById("kpi-maintenance-evs").textContent = data.maintenance_count;
        document.getElementById("kpi-avg-soh").textContent = `${data.average_soh}%`;

        // 2. Synchronize 3D Scene
        if (this.scene3D) {
            this.scene3D.updateFleet(this.fleetCache);
        }

        // 3. Render Fleet Table
        this._renderFleetTable(this.fleetCache);
    },

    _renderFleetTable(fleet) {
        const tbody = document.getElementById("fleet-table-body");
        if (!tbody) return;

        tbody.innerHTML = fleet.map(v => {
            const isSelected = v.id === this.selectedVehicleId ? "selected" : "";
            let badgeClass = "badge-healthy";
            if (v.health_category === "Maintenance Required") badgeClass = "badge-danger";
            else if (v.health_category === "Inspection Recommended" || v.is_anomaly) badgeClass = "badge-warning";

            return `
                <tr class="${isSelected}" onclick="App.selectVehicle('${v.id}')">
                    <td>
                        <div class="table-vehicle-cell">
                            <span class="tv-name">${v.name}</span>
                            <span class="tv-id">${v.id} &bull; ${v.model_type}</span>
                        </div>
                    </td>
                    <td><span class="kpi-badge badge-blue">${v.status}</span></td>
                    <td><strong>${v.soc.toFixed(1)}%</strong></td>
                    <td>${v.soh.toFixed(1)}%</td>
                    <td>${v.predicted_soh.toFixed(1)}%</td>
                    <td>${v.voltage.toFixed(1)} V</td>
                    <td>${v.temperature.toFixed(1)} °C</td>
                    <td>${v.internal_resistance_mohm.toFixed(1)} mΩ</td>
                    <td><span class="kpi-badge ${badgeClass}">${v.health_category}</span></td>
                </tr>
            `;
        }).join("");
    },

    selectVehicle(vehicleId) {
        this.selectedVehicleId = vehicleId;
        if (this.scene3D) {
            this.scene3D.selectVehicle(vehicleId);
        }
        this._renderFleetTable(this.fleetCache);
        this.loadVehicleDetails(vehicleId);

        // Update selector dropdown
        const selectEl = document.getElementById("vehicle-select");
        if (selectEl) selectEl.value = vehicleId;
    },

    async loadVehicleDetails(vehicleId, isManualSwitch = true) {
        try {
            const data = await API.getVehicle(vehicleId);
            const v = data.vehicle;
            const phys = data.physical_state;
            const ml = data.ml_evaluation;

            // Inspector Header
            document.getElementById("insp-veh-title").textContent = `${v.name} (${v.id})`;
            document.getElementById("insp-veh-subtitle").textContent = `${v.model_type} &bull; Chemistry: ${v.battery_chemistry} &bull; ${v.cooling_type}`;

            // Gauges
            document.getElementById("gauge-soc").textContent = phys.soc.toFixed(1);
            document.getElementById("gauge-soh").textContent = phys.soh.toFixed(1);
            document.getElementById("gauge-voltage").textContent = phys.voltage.toFixed(1);
            document.getElementById("gauge-current").textContent = phys.current.toFixed(1);
            document.getElementById("gauge-temp").textContent = phys.temperature.toFixed(1);
            document.getElementById("gauge-r-int").textContent = phys.internal_resistance_mohm.toFixed(1);
            document.getElementById("gauge-capacity").textContent = phys.available_capacity_kwh.toFixed(1);
            document.getElementById("gauge-cycles").textContent = phys.cycle_count;

            // Physical vs ML Model Comparison Banner
            if (ml) {
                const primaryPred = ml.ml_soh_prediction.primary_soh;
                const rfPred = ml.ml_soh_prediction.random_forest_soh;
                const ridgePred = ml.ml_soh_prediction.baseline_ridge_soh;
                const degCategory = ml.degradation_assessment.category;
                const conf = (ml.degradation_assessment.confidence * 100).toFixed(0);

                document.getElementById("comp-ml-soh").textContent = `${primaryPred}% (RF: ${rfPred}%, Ridge: ${ridgePred}%)`;
                document.getElementById("comp-ml-deg").textContent = `${degCategory} (${conf}% Confidence)`;

                const rec = ml.maintenance_recommendation;
                const alertBanner = document.getElementById("insp-rec-banner");
                const alertReason = document.getElementById("insp-rec-reason");
                const alertAction = document.getElementById("insp-rec-action");

                if (alertBanner && rec) {
                    alertReason.textContent = rec.reasons.join(" ");
                    alertAction.textContent = rec.recommended_action;

                    alertBanner.className = `alert-item-card ${rec.risk_level === "Maintenance Required" ? "danger" : (rec.risk_level === "Inspection Recommended" ? "warning" : "")}`;
                }
            }

            // Update Telemetry Line Charts
            if (window.ChartManager && data.recent_history) {
                ChartManager.updateTelemetryCharts(data.recent_history);
            }

            // Setup operating status switcher
            const statusSelect = document.getElementById("insp-status-select");
            if (statusSelect && isManualSwitch) {
                statusSelect.value = v.current_status;
                statusSelect.onchange = async (e) => {
                    await API.setVehicleStatus(vehicleId, e.target.value);
                    this.showToast(`Updated ${v.name} status to ${e.target.value}`);
                    await this.refreshFleet();
                };
            }
        } catch (e) {
            console.error("Error loading vehicle details:", e);
        }
    },

    _setupMaintenanceCenter() {
        const filterSelect = document.getElementById("alert-filter-risk");
        if (filterSelect) {
            filterSelect.addEventListener("change", () => this.loadAlerts());
        }
    },

    async loadAlerts() {
        const filterRisk = document.getElementById("alert-filter-risk")?.value || "";
        const params = {};
        if (filterRisk) params.risk_level = filterRisk;

        const alerts = await API.getMaintenanceAlerts(params);
        const container = document.getElementById("alerts-list-container");
        if (!container) return;

        if (alerts.length === 0) {
            container.innerHTML = `
                <div style="text-align: center; padding: 2.5rem; color: var(--text-muted); font-size: 0.9rem;">
                    ✓ No active predictive maintenance tickets. All fleet systems are operating within nominal thresholds.
                </div>
            `;
            return;
        }

        container.innerHTML = alerts.map(a => {
            const isDanger = a.risk_level === "Maintenance Required";
            const badgeClass = isDanger ? "badge-danger" : "badge-warning";
            const dateStr = a.timestamp ? new Date(a.timestamp).toLocaleTimeString() : "Recent";

            return `
                <div class="alert-item-card ${isDanger ? "danger" : "warning"}">
                    <div class="alert-content-group">
                        <div class="alert-top-row">
                            <span class="alert-vehicle-tag">${a.vehicle_id}</span>
                            <span class="kpi-badge ${badgeClass}">${a.risk_level} &bull; Urgency: ${a.urgency}</span>
                            <span style="font-size: 0.75rem; color: var(--text-muted); margin-left: auto;">Logged: ${dateStr}</span>
                        </div>
                        <div class="alert-reason">
                            <strong>Diagnostic Root Cause:</strong> ${a.alert_reason}
                        </div>
                        <div class="alert-action-rec">
                            <strong>Recommended Action:</strong> ${a.recommended_action}
                        </div>
                    </div>
                    <div>
                        ${a.resolved ? `
                            <span class="kpi-badge badge-healthy">Resolved</span>
                        ` : `
                            <button class="btn btn-secondary btn-sm" onclick="App.resolveAlert(${a.id})">
                                Acknowledge & Resolve
                            </button>
                        `}
                    </div>
                </div>
            `;
        }).join("");
    },

    async resolveAlert(alertId) {
        await API.resolveAlert(alertId);
        this.showToast(`Alert #${alertId} marked as resolved.`);
        await this.loadAlerts();
    },

    async loadMLBenchmarks() {
        try {
            const report = await API.getMLMetrics();
            this.mlReportCache = report;

            // Render Benchmark Table
            const tbody = document.getElementById("ml-metrics-table-body");
            if (tbody && report.models) {
                const ridge = report.models.baseline_ridge?.metrics || {};
                const rf = report.models.random_forest_regressor?.metrics || {};
                const gb = report.models.gradient_boosting_regressor?.metrics || {};

                tbody.innerHTML = `
                    <tr>
                        <td><strong>Gradient Boosting Regressor</strong></td>
                        <td>0.07 learning rate, 120 estimators, depth 4</td>
                        <td><strong>${gb.test_mae?.toFixed(3)}%</strong></td>
                        <td><strong>${gb.test_rmse?.toFixed(3)}%</strong></td>
                        <td><strong>${gb.test_r2?.toFixed(4)}</strong></td>
                        <td><span class="kpi-badge badge-healthy">Production Best</span></td>
                    </tr>
                    <tr>
                        <td><strong>Random Forest Regressor</strong></td>
                        <td>100 trees, max depth 10, min split 4</td>
                        <td>${rf.test_mae?.toFixed(3)}%</td>
                        <td>${rf.test_rmse?.toFixed(3)}%</td>
                        <td>${rf.test_r2?.toFixed(4)}</td>
                        <td><span class="kpi-badge badge-blue">Alternative</span></td>
                    </tr>
                    <tr>
                        <td><strong>Linear Ridge Regression (Baseline)</strong></td>
                        <td>L2 regularization, alpha 1.0, StandardScaler</td>
                        <td>${ridge.test_mae?.toFixed(3)}%</td>
                        <td>${ridge.test_rmse?.toFixed(3)}%</td>
                        <td>${ridge.test_r2?.toFixed(4)}</td>
                        <td><span class="kpi-badge badge-warning">Baseline</span></td>
                    </tr>
                `;
            }

            // Classification & Confusion Matrix
            if (report.models && report.models.degradation_classifier) {
                const cls = report.models.degradation_classifier.metrics;
                document.getElementById("cls-accuracy").textContent = `${(cls.accuracy * 100).toFixed(1)}%`;
                document.getElementById("cls-f1").textContent = cls.f1_macro.toFixed(4);
                document.getElementById("cls-precision").textContent = cls.precision_macro.toFixed(4);
                document.getElementById("cls-recall").textContent = cls.recall_macro.toFixed(4);

                const cm = cls.confusion_matrix;
                if (cm) {
                    const cmContainer = document.getElementById("confusion-matrix-grid");
                    if (cmContainer) {
                        const labels = ["Pred: Healthy", "Pred: Warning", "Pred: Maint"];
                        cmContainer.innerHTML = cm.flatMap((row, rIdx) => {
                            return row.map((val, cIdx) => `
                                <div class="cm-cell">
                                    <span class="cm-label">Act: ${report.models.degradation_classifier.metrics.class_names[rIdx]} &rarr; ${labels[cIdx]}</span>
                                    <span class="cm-val">${val}</span>
                                </div>
                            `);
                        }).join("");
                    }
                }
            }

            // Render Charts
            if (window.ChartManager) {
                ChartManager.renderMLBenchmarks(report);
            }
        } catch (e) {
            console.error("Error loading ML benchmarks:", e);
        }
    },

    showToast(message) {
        const container = document.getElementById("toast-container");
        if (!container) return;

        const toast = document.createElement("div");
        toast.className = "toast";
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.remove();
        }, 3000);
    }
};

window.App = App;
