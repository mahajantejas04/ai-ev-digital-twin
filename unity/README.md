# Unity 3D Simulation & WebGL Integration Guide
## AI-Powered 3D Digital Twin for Predictive EV Maintenance

This folder contains the complete Unity C# architecture to build native Standalone or WebGL 3D simulations of the EV fleet that connect directly to the FastAPI backend.

---

### 1. Architecture Overview

```
Unity 3D Scene / WebGL Canvas
  ├── FleetManager.cs           (Coordinates camera, scene framing, and fleet layout)
  ├── EVVehicleTwin.cs          (Represents individual 3D vehicle, wheel rotation, battery glow, halo)
  ├── TelemetryAPIClient.cs     (HTTP polling /api/fleet using UnityWebRequest)
  └── WebGLBridge.cs            (JavaScript-to-C# bi-directional interop)
          ▲
          │ HTTP / JSON REST Telemetry
          ▼
FastAPI Python Backend (/api/fleet & /api/vehicles/{id})
```

---

### 2. Unity Project Setup Instructions

1. **Unity Version**: Recommended **Unity 2022.3 LTS**, **Unity 2023.2**, or **Unity 6**.
2. **Setup Scene**:
   - Create an empty GameObject named `FleetManager` and attach `FleetManager.cs`.
   - Attach `TelemetryAPIClient.cs` to the same GameObject and set `apiBaseUrl` to your deployed backend URL or `http://127.0.0.1:8000/api`.
   - Create 8 vehicle GameObjects (or import 3D car prefabs), add the `EVVehicleTwin.cs` component to each, and assign their IDs: `EV-001` through `EV-008`.
   - Add a Box Collider to each vehicle to enable `OnMouseDown` click selection.

---

### 3. WebGL Build Optimization (Free Tier Constraints)

Unity WebGL builds typically produce **30 MB – 100 MB+** of compressed WASM and asset data, which can exceed free hosting limits (e.g. GitHub Pages or Render bandwidth limits) or cause heavy mobile loading delays.

To optimize the Unity WebGL build for free-tier deployment:
1. Go to **Project Settings > Player > WebGL**:
   - **Compression Format**: Select `Brotli` or `Gzip`.
   - **Code Optimization**: Set to `Size` instead of `Speed`.
   - **Publishing Settings > WebGL Memory Size**: Set to `256 MB` to prevent out-of-memory errors on free instances.
   - **Strip Engine Code**: Checked.
2. In the build folder, place the resulting `Build/` artifacts into `frontend/unity_build/`.

---

### 4. Zero-Dependency Default: In-Browser Three.js

To guarantee instant 60 FPS loading without requiring users to download a multi-gigabyte Unity Editor or wait for 50MB WASM bundles, this repository **also provides a native Three.js WebGL visualizer directly embedded in the web dashboard** (`frontend/js/scene3d.js`). Both implementations utilize the identical Digital Twin REST API contracts.
