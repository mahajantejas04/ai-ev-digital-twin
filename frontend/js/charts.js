/**
 * Charting Module for EV Battery Telemetry and ML Analytics
 * Uses Chart.js with clean light-theme styling
 */

const ChartManager = {
    instances: {},

    // Default aesthetic styling for engineering charts
    defaultOptions: {
        responsive: true,
        maintainAspectRatio: false,
        animation: { duration: 300 },
        plugins: {
            legend: {
                labels: {
                    font: { family: "-apple-system, BlinkMacSystemFont, Segoe UI, Roboto", size: 11, weight: "600" },
                    color: "#475569",
                    boxWidth: 12
                }
            },
            tooltip: {
                backgroundColor: "#0f172a",
                titleColor: "#ffffff",
                bodyColor: "#f1f5f9",
                borderColor: "#334155",
                borderWidth: 1,
                padding: 10,
                cornerRadius: 6
            }
        },
        scales: {
            x: {
                grid: { color: "#f1f5f9" },
                ticks: { color: "#64748b", font: { size: 10 } }
            },
            y: {
                grid: { color: "#e2e8f0" },
                ticks: { color: "#64748b", font: { size: 10 } }
            }
        }
    },

    initTelemetryCharts() {
        const vCanvas = document.getElementById("chart-voltage");
        const tCanvas = document.getElementById("chart-temperature");

        if (vCanvas && !this.instances.voltage) {
            this.instances.voltage = new Chart(vCanvas, {
                type: "line",
                data: {
                    labels: [],
                    datasets: [{
                        label: "Terminal Voltage (V)",
                        data: [],
                        borderColor: "#2563eb",
                        backgroundColor: "rgba(37, 99, 235, 0.08)",
                        borderWidth: 2,
                        tension: 0.25,
                        fill: true,
                        pointRadius: 0
                    }]
                },
                options: {
                    ...this.defaultOptions,
                    scales: {
                        ...this.defaultOptions.scales,
                        y: { ...this.defaultOptions.scales.y, title: { display: true, text: "Voltage (V)", color: "#64748b" } }
                    }
                }
            });
        }

        if (tCanvas && !this.instances.temperature) {
            this.instances.temperature = new Chart(tCanvas, {
                type: "line",
                data: {
                    labels: [],
                    datasets: [{
                        label: "Pack Temperature (°C)",
                        data: [],
                        borderColor: "#d97706",
                        backgroundColor: "rgba(217, 119, 6, 0.08)",
                        borderWidth: 2,
                        tension: 0.25,
                        fill: true,
                        pointRadius: 0
                    }]
                },
                options: {
                    ...this.defaultOptions,
                    scales: {
                        ...this.defaultOptions.scales,
                        y: { ...this.defaultOptions.scales.y, title: { display: true, text: "Temperature (°C)", color: "#64748b" } }
                    }
                }
            });
        }
    },

    updateTelemetryCharts(history) {
        if (!history || history.length === 0) return;

        const labels = history.map((item, idx) => {
            const timeVal = item.simulated_time_s || idx;
            return `${Math.round(timeVal)}s`;
        });
        const voltages = history.map(item => item.voltage);
        const temperatures = history.map(item => item.temperature);

        if (this.instances.voltage) {
            this.instances.voltage.data.labels = labels;
            this.instances.voltage.data.datasets[0].data = voltages;
            this.instances.voltage.update("none");
        }

        if (this.instances.temperature) {
            this.instances.temperature.data.labels = labels;
            this.instances.temperature.data.datasets[0].data = temperatures;
            this.instances.temperature.update("none");
        }
    },

    renderMLBenchmarks(evalReport) {
        const testCurveCanvas = document.getElementById("chart-soh-comparison");
        const featImpCanvas = document.getElementById("chart-feature-importance");

        // 1. SOH Degradation Test Curves
        if (testCurveCanvas && evalReport.test_curve_sample) {
            const sample = evalReport.test_curve_sample;
            const cycles = sample.map(s => `C-${s.cycle}`);
            const actual = sample.map(s => s.actual_soh);
            const predGB = sample.map(s => s.gb_predicted_soh);
            const predRF = sample.map(s => s.rf_predicted_soh);
            const predRidge = sample.map(s => s.ridge_predicted_soh);

            if (this.instances.sohComp) this.instances.sohComp.destroy();

            this.instances.sohComp = new Chart(testCurveCanvas, {
                type: "line",
                data: {
                    labels: cycles,
                    datasets: [
                        {
                            label: "Experimental Ground Truth SOH (%)",
                            data: actual,
                            borderColor: "#0f172a",
                            borderWidth: 2.5,
                            borderDash: [4, 4],
                            fill: false,
                            pointRadius: 1
                        },
                        {
                            label: "Gradient Boosting SOH (%) [Primary]",
                            data: predGB,
                            borderColor: "#16a34a",
                            borderWidth: 2,
                            fill: false,
                            pointRadius: 0
                        },
                        {
                            label: "Random Forest SOH (%)",
                            data: predRF,
                            borderColor: "#2563eb",
                            borderWidth: 2,
                            fill: false,
                            pointRadius: 0
                        },
                        {
                            label: "Baseline Ridge SOH (%)",
                            data: predRidge,
                            borderColor: "#9333ea",
                            borderWidth: 1.5,
                            fill: false,
                            pointRadius: 0
                        }
                    ]
                },
                options: {
                    ...this.defaultOptions,
                    scales: {
                        x: { ...this.defaultOptions.scales.x, title: { display: true, text: "Test Cell Cycle Index" } },
                        y: { ...this.defaultOptions.scales.y, title: { display: true, text: "State of Health (SOH %)" } }
                    }
                }
            });
        }

        // 2. Feature Importance Horizontal Bar Chart
        if (featImpCanvas && evalReport.models && evalReport.models.gradient_boosting_regressor) {
            const featImp = evalReport.models.gradient_boosting_regressor.metrics.feature_importances;
            const sortedFeats = Object.entries(featImp).sort((a, b) => b[1] - a[1]);

            const labels = sortedFeats.map(([f]) => f.replace(/_/g, " "));
            const values = sortedFeats.map(([, v]) => (v * 100).toFixed(1));

            if (this.instances.featImp) this.instances.featImp.destroy();

            this.instances.featImp = new Chart(featImpCanvas, {
                type: "bar",
                data: {
                    labels: labels,
                    datasets: [{
                        label: "Importance Contribution (%)",
                        data: values,
                        backgroundColor: "#3b82f6",
                        borderRadius: 4
                    }]
                },
                options: {
                    indexAxis: "y",
                    ...this.defaultOptions,
                    scales: {
                        x: { title: { display: true, text: "Relative Predictive Importance (%)" } }
                    }
                }
            });
        }
    }
};

window.ChartManager = ChartManager;
