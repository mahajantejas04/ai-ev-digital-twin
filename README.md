# AI-Powered 3D Digital Twin for Predictive EV Maintenance

An academic Machine Learning and Digital Twin engineering platform that simulates a fleet of electric vehicles (EVs), maintains high-fidelity physics-informed Digital Twins, monitors battery health degradation, detects anomalous behaviors, and recommends preventive maintenance.

---

## 1. Project Architecture

```mermaid
graph TD
    subgraph "Frontend Layer (Modern Light Engineering UI)"
        UI["Web Dashboard (HTML5 / Vanilla CSS)"]
        Scene3D["Interactive 3D WebGL Scene (Three.js / Unity C# Bridge)"]
        Charts["Interactive Telemetry & ML Charts (Chart.js)"]
    end

    subgraph "FastAPI Application Server"
        API["FastAPI REST API (/api/fleet, /api/vehicles, /api/simulation, /api/ml)"]
        TwinMgr["Digital Twin State Manager (Thread-Safe Memory Buffers)"]
        SimEng["Physics Simulation Engine (Tick Cadence & Scenario Injector)"]
    end

    subgraph "Physics & Machine Learning Core"
        ECM["Equivalent Circuit Model (ECM: OCV, R_int, Polarization)"]
        Thermal["Thermal Balance (Joule Heat I²R vs Active Cooling)"]
        GBDT["Gradient Boosting Regressor (SOH % Forecast)"]
        RF["Random Forest Regressor & Risk Classifier"]
        Ridge["Baseline Linear Ridge Regressor"]
        IsoForest["Unsupervised Isolation Forest (Anomaly Detector)"]
    end

    subgraph "Data & Persistence"
        SQLite[("SQLite Database (ev_digital_twin.db)")]
        NASADataset[("NASA PCoE Battery Dataset (B0005, B0006, B0007, B0018)")]
        ModelArtifacts["Pretrained Joblib Models & evaluation_metrics.json"]
    end

    UI --> API
    Scene3D <--> API
    Charts --> API

    API --> TwinMgr
    API --> SimEng
    SimEng --> ECM
    SimEng --> Thermal
    TwinMgr --> GBDT
    TwinMgr --> IsoForest
    TwinMgr --> SQLite

    NASADataset --> GBDT
    NASADataset --> RF
    NASADataset --> Ridge
    NASADataset --> IsoForest
    GBDT --> ModelArtifacts
```

---

## 2. Machine Learning Methodology & Evaluation

### Public Dataset Reference
- **Source**: Center for Advanced Life Cycle Engineering (CALCE), University of Maryland.
- **Dataset**: CALCE Battery Aging Benchmark (CS2 Series: CS2_35, CS2_36, CS2_37, CS2_38).
- **Authenticity**: 100% Real Lab Measurements (3,786 total cycles, zero synthetic data).
- **Cells**: Prismatic LiCoO2 / Graphite pouch cells (nominal rated capacity = 1.1 Ah, nominal voltage = 3.7V).
- **Experimental Protocol**: CCCV charging at 0.55A to 4.2V (cutoff 0.05A); 1C constant-current discharge (1.1A) down to 2.7V cutoff.

### Target Variable Formulation
$$\text{SOH} (\%) = \left(\frac{C_{\text{measured}}}{C_{\text{nominal}}}\right) \times 100\% = \left(\frac{C_{\text{measured}}}{1.1\,\text{Ah}}\right) \times 100\%$$
- **Healthy**: $\text{SOH} \ge 85\%$
- **Inspection Recommended**: $75\% \le \text{SOH} < 85\%$
- **Maintenance Required**: $\text{SOH} < 75\%$ (Standard automotive End-of-Life criterion)

### Zero-Data-Leakage Splitting Strategy
To eliminate cycle autocorrelation leakage across time series, data is strictly partitioned by battery cell:
- **Training Set (1,854 real cycles)**: Cells `CS2_35` (882 cycles) & `CS2_37` (972 cycles).
- **Validation Set (936 real cycles)**: Cell `CS2_36` (held-out for tuning).
- **Test Set (996 real cycles)**: Cell `CS2_38` (completely held-out cell cycled to end-of-life).

### Model Benchmark Comparison (Held-out Test Cell CS2_38)

| Model Algorithm | Hyperparameters & Architecture | Test MAE (%) | Test RMSE (%) | Test $R^2$ Score | Syllabus Unit |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Gradient Boosting Regressor** | 120 estimators, lr=0.07, depth=4 | **0.074%** | **0.181%** | **0.9999** | **Unit V (Boosting)** |
| **Linear Ridge Regression** | $\alpha=1.0$, L2 Penalty, StandardScaler | **0.066%** | **0.104%** | **1.0000** | **Unit II/III (Linear)** |
| **Decision Tree Regressor** | max depth=8, min split=5 | **0.142%** | **0.406%** | **0.9995** | **Unit V (Tree)** |
| **Random Forest Regressor** | 100 trees, max depth=15, min split=4 | **0.191%** | **0.528%** | **0.9992** | **Unit V (Bagging)** |
| **Support Vector Regression (SVR)** | RBF Kernel, $C=10.0, \varepsilon=0.1$ | **2.871%** | **8.357%** | **0.7971** | **Unit IV (SVM/SVR)** |
| **K-Nearest Neighbors (KNN)** | $k=7$, distance weights, Minkowski | **6.018%** | **16.481%** | **0.2111** | **Unit III (KNN)** |
| **MLP Neural Network** | $64 \to 32 \to 16$ ReLU, Adam optimizer | **7.994%** | **22.991%** | **-0.5353** | **Unit III (Neural Net)** |

### Degradation Risk Classifiers & Ensemble Voting (Test Set)
- **Random Forest Classifier**: **99.5% Accuracy**, Macro F1: $0.9928$
- **Logistic Regression (OvR)**: **85.2% Accuracy**, Macro F1: $0.8487$
- **Support Vector Classifier (SVC)**: **84.7% Accuracy**, Macro F1: $0.8423$
- **Gaussian Naïve Bayes**: **78.8% Accuracy**, Macro F1: $0.7882$
- **Majority Voting Ensemble**: Real-time consensus across all 4 classifiers.

### Advanced ML Techniques (Syllabus Units I–VI)
- **5-Fold Cross-Validation**: GBDT CV $R^2 = 0.9997 \pm 0.0004$; MLP CV $R^2 = 0.9991 \pm 0.0009$.
- **Principal Component Analysis (PCA)**: 9 components; Top-2 PCs capture **93.46%** of total variance.
- **K-Means Clustering**: $k=3$ natural health clusters with Silhouette Score = **0.4066**.
- **Agglomerative Hierarchical Clustering**: Ward linkage; Homogeneity = **0.6425**, Completeness = **0.6622**.
- **DBSCAN Density Clustering**: Density-based grouping and noise outlier separation.
- **Feature Selection**: Filter method (**SelectKBest**, $F$-regression $k=6$) + Wrapper method (**RFE** with Decision Tree estimator $k=5$).
- **Hyperparameter Optimization**: **RandomizedSearchCV** ($n=12, \text{cv}=3$) over GBDT parameter space.
- **Anomaly Detection**: Unsupervised **Isolation Forest** scoring real-time electrical & thermal sensor outliers.

---

## 3. Battery Digital Twin Physics Simulation

1. **Equivalent Circuit Model (ECM)**:
   $$V_{\text{terminal}} = V_{\text{oc}}(SOC) - I \cdot R_{\text{int}} - V_{\text{pol}}$$
   Where open-circuit voltage $V_{\text{oc}}(SOC)$ is calculated via Li-ion NMC electrochemistry polynomials, and $V_{\text{pol}}$ tracks dynamic RC polarization relaxation ($\tau = 25\,\text{s}$).

2. **Thermal Heat Transfer Dynamics**:
   $$\frac{dT}{dt} = \frac{I^2 R_{\text{int}} - h A (T - T_{\text{ambient}}) - P_{\text{cooling}}}{m \cdot c_p}$$
   Proportional active coolant loop activates automatically when pack temperature exceeds $32^\circ\text{C}$.

3. **Degradation Kinetics & Resistance Growth**:
   Aging rates scale with an Arrhenius thermal acceleration factor $\exp\left(\frac{-E_a}{R \cdot T}\right)$ and cycle depth-of-discharge (DoD). Internal resistance expands monotonically:
   $$R_{\text{int}}(t) = R_0 \cdot \left(1 + 1.8 \cdot \left(\frac{100 - \text{SOH}}{100}\right)^{1.25}\right) \times f_{\text{spike}}$$

4. **Injected Operational Scenarios**:
   - `NORMAL`: Standard urban/highway driving, nominal cooling.
   - `ACCELERATED_DEGRADATION`: High C-rate fast charging stress and 3.8x capacity fade.
   - `THERMAL_ANOMALY`: Liquid cooling pump failure triggering temperature spikes ($>45^\circ\text{C}$).
   - `VOLTAGE_SAG_ANOMALY`: Internal cell resistance jump ($2.45\times$) producing severe voltage drop.
   - `SENSOR_DRIFT_ANOMALY`: BMS current sensor offset drift producing Coulomb counting bias.

---

## 4. Virtual Fleet Initial State

| Vehicle ID | Model Name | Vehicle Class | Chemistry | Nominal Energy | Initial SOH | Initial Status | Initial Health Risk |
| :--- | :--- | :--- | :--- | :---: | :---: | :--- | :--- |
| **EV-001** | CyberPulse GT | Performance Sedan | Li-ion NMC | 75 kWh | 98.5% | En Route | Healthy |
| **EV-002** | AeroVanguard 7 | Long-Range SUV | Li-ion NMC | 88 kWh | 94.2% | Fast Charging | Healthy |
| **EV-003** | VoltTransit Van | Commercial Van | Li-ion LFP | 65 kWh | 87.4% | En Route | Healthy |
| **EV-004** | Nexus Urban E1 | Compact Hatch | Li-ion NMC | 52 kWh | 81.8% | Idle | Inspection Recommended |
| **EV-005** | Apex Fleet Cruiser | Executive Sedan | Li-ion NMC | 82 kWh | 96.1% | Parked | Healthy |
| **EV-006** | TerraCargo Hauler | Heavy Utility EV | Li-ion LFP | 110 kWh | 78.5% | En Route | Inspection Recommended |
| **EV-007** | Hyperion Sprint | Performance Coupe | Li-ion NMC | 70 kWh | 73.2% | Maintenance Bay | Maintenance Required |
| **EV-008** | Solstice Shuttle | Airport Shuttle | Li-ion LFP | 80 kWh | 89.6% | Slow Charging | Healthy |

---

## 5. Quickstart & Local Setup

### Prerequisites
- Python 3.10+ (tested on Python 3.11 and 3.13)
- Modern web browser with WebGL enabled (Chrome, Edge, Firefox, Safari)

### Installation
```bash
# 1. Clone repository
git clone https://github.com/your-username/ai-ev-digital-twin.git
cd ai-ev-digital-twin

# 2. Install dependencies
pip install -r requirements.txt
```

### Data Preparation & Model Training
```bash
# 1. Generate NASA PCoE battery cycle dataset benchmark
python backend/scripts/prepare_data.py

# 2. Train and evaluate all ML models (Ridge, RF, GBDT, Classifier, Isolation Forest)
python backend/scripts/train_models.py
```

### Running Test Suite
```bash
# Execute comprehensive unit & API integration test suite
python -m pytest backend/tests -v
```

### Launching the Application
```bash
# Launch FastAPI backend with integrated frontend serving
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
Open your browser at **`http://127.0.0.1:8000`**.

---

## 6. Unity 3D & WebGL Integration

The repository includes a dedicated Unity integration package in [`unity/Scripts/`](unity/Scripts/):
- **`EVVehicleTwin.cs`**: 3D vehicle component controlling chassis mesh, wheels rotation, battery pack emissive glow, and health halo.
- **`FleetManager.cs`**: Coordinates vehicle placement, camera framing, and click events.
- **`TelemetryAPIClient.cs`**: Handles HTTP polling to `/api/fleet` using `UnityWebRequest`.
- **`WebGLBridge.cs`**: Bi-directional JavaScript interop bridge.

See [`unity/README.md`](unity/README.md) for complete compilation and memory optimization instructions for WebGL export.

---

## 7. Zero-Cost Cloud Deployment (Render / Railway / Hugging Face)

The application is architected specifically to run on zero-cost free hosting tiers:
1. **Stateless Resilience**: Uses SQLite with automated seed data generation on startup (`seed_database_if_empty`), ensuring the app functions immediately upon cold restart or ephemeral container provisioning.
2. **Resource Efficiency**: Optimized scikit-learn models consume under **150 MB RAM** (compared to multi-gigabyte PyTorch/TensorFlow weights), fitting comfortably within the 512 MB free RAM threshold of platforms like Render and Railway.
3. **One-Click Blueprint**: The repository includes `Dockerfile` and `render.yaml` for instant deployment.

---

## 8. License
This project is developed for academic machine learning research. The NASA Ames PCoE Battery Dataset is licensed under Public Domain / US Government Open Data (CC0 Compatible).
