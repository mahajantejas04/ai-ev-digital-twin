/**
 * 3D Fleet Digital Twin WebGL Environment
 * Built with Three.js (Zero-installation, high-performance in-browser rendering)
 * Features:
 * - 8 dedicated EV parking & charging bays
 * - Interactive 3D vehicle models with wheels, headlights, and battery pack chassis
 * - Dynamic color-coded status halos (Healthy=Green, Warning=Amber, Maintenance=Red)
 * - Click-to-inspect raycaster with smooth camera transitions
 * - Battery Pack X-Ray mode
 * - Real-time synchronization with FastAPI Digital Twin backend
 */

class EVFleet3DScene {
    constructor(containerId, onVehicleSelectCallback) {
        this.container = document.getElementById(containerId);
        this.onSelectCallback = onVehicleSelectCallback;

        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;

        if (typeof THREE === "undefined") {
            console.warn("Three.js is not loaded. Showing fallback 3D placeholder.");
            this.isSupported = false;
            this._showFallback();
            return;
        }

        this.raycaster = new THREE.Raycaster();
        this.mouse = new THREE.Vector2();

        this.vehicles = {}; // id -> 3D Object
        this.halos = {}; // id -> Halo Mesh
        this.batteryPacks = {}; // id -> Battery Mesh
        this.wheels = {}; // id -> Array of Wheel Meshes

        this.selectedVehicleId = "EV-001";
        this.selectionRing = null;
        this.isXRayMode = false;
        this.animationFrameId = null;

        this.isSupported = this._checkWebGL();
        if (this.isSupported) {
            this.init();
        } else {
            this._showFallback();
        }
    }

    _checkWebGL() {
        try {
            const canvas = document.createElement("canvas");
            return !!(window.WebGLRenderingContext && (canvas.getContext("webgl") || canvas.getContext("experimental-webgl")));
        } catch (e) {
            return false;
        }
    }

    _showFallback() {
        const fallback = document.getElementById("webgl-fallback");
        if (fallback) fallback.style.display = "flex";
    }

    init() {
        // 1. Scene
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x0f172a); // Deep modern dark slate
        this.scene.fog = new THREE.FogExp2(0x0f172a, 0.012);

        // 2. Camera
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        this.camera = new THREE.PerspectiveCamera(45, width / height, 0.5, 500);
        this.camera.position.set(0, 32, 52);

        // 3. Renderer
        this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: false });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.renderer.shadowMap.enabled = true;
        this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        this.container.appendChild(this.renderer.domElement);

        // 4. Controls
        if (THREE.OrbitControls) {
            this.controls = new THREE.OrbitControls(this.camera, this.renderer.domElement);
            this.controls.enableDamping = true;
            this.controls.dampingFactor = 0.05;
            this.controls.maxPolarAngle = Math.PI / 2.1;
            this.controls.minDistance = 8;
            this.controls.maxDistance = 120;
            this.controls.target.set(0, 0, 0);
        }

        // 5. Lighting
        this._setupLighting();

        // 6. Environment Ground & Staging Track
        this._buildEnvironment();

        // 7. Event Listeners with Click/Drag Disambiguation
        let pointerDownPos = { x: 0, y: 0 };
        let isDragging = false;

        this.renderer.domElement.addEventListener("pointerdown", (e) => {
            pointerDownPos = { x: e.clientX, y: e.clientY };
            isDragging = false;
        });

        this.renderer.domElement.addEventListener("pointermove", (e) => {
            const dist = Math.hypot(e.clientX - pointerDownPos.x, e.clientY - pointerDownPos.y);
            if (dist > 6) {
                isDragging = true;
            }
            this._onMouseMove(e);
        });

        this.renderer.domElement.addEventListener("pointerup", (e) => {
            if (!isDragging) {
                this._onClick(e);
            }
        });

        window.addEventListener("resize", () => this._onWindowResize());

        // 8. Animation Loop
        this.animate = this.animate.bind(this);
        this.animate();
    }

    _setupLighting() {
        const ambient = new THREE.AmbientLight(0xffffff, 0.65);
        this.scene.add(ambient);

        const sun = new THREE.DirectionalLight(0xffffff, 1.2);
        sun.position.set(40, 60, 40);
        sun.castShadow = true;
        sun.shadow.mapSize.width = 2048;
        sun.shadow.mapSize.height = 2048;
        sun.shadow.camera.near = 10;
        sun.shadow.camera.far = 150;
        sun.shadow.camera.left = -45;
        sun.shadow.camera.right = 45;
        sun.shadow.camera.top = 45;
        sun.shadow.camera.bottom = -45;
        this.scene.add(sun);

        // Secondary soft rim light for metallic highlights
        const rim = new THREE.DirectionalLight(0x38bdf8, 0.5);
        rim.position.set(-40, 30, -30);
        this.scene.add(rim);
    }

    _buildEnvironment() {
        // Main Ground (Asphalt Plaza)
        const groundGeo = new THREE.PlaneGeometry(120, 100);
        const groundMat = new THREE.MeshStandardMaterial({
            color: 0x1e293b,
            roughness: 0.85,
            metalness: 0.1
        });
        const ground = new THREE.Mesh(groundGeo, groundMat);
        ground.rotation.x = -Math.PI / 2;
        ground.receiveShadow = true;
        this.scene.add(ground);

        // Grid floor markings
        const grid = new THREE.GridHelper(100, 50, 0x334155, 0x1e293b);
        grid.position.y = 0.02;
        this.scene.add(grid);

        // Roadway Lane Perimeter
        const trackGeo = new THREE.RingGeometry(38, 45, 64);
        const trackMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.9 });
        const track = new THREE.Mesh(trackGeo, trackMat);
        track.rotation.x = -Math.PI / 2;
        track.position.y = 0.03;
        track.receiveShadow = true;
        this.scene.add(track);

        // Active Vehicle Selection Highlight Ring
        const selGeo = new THREE.RingGeometry(2.6, 3.0, 48);
        selGeo.rotateX(-Math.PI / 2);
        const selMat = new THREE.MeshBasicMaterial({
            color: 0x38bdf8,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: 0.9
        });
        this.selectionRing = new THREE.Mesh(selGeo, selMat);
        this.selectionRing.position.set(0, 0.05, 0);
        this.selectionRing.visible = false;
        this.scene.add(this.selectionRing);
    }

    /**
     * Initializes or updates the 8 vehicles in the 3D scene from fleet data
     */
    updateFleet(fleetList) {
        if (!this.scene) return;

        // Position coordinates for 8 bays: 2 rows of 4
        const bayPositions = [
            { x: -21, z: -10, rot: 0 },
            { x: -7,  z: -10, rot: 0 },
            { x: 7,   z: -10, rot: 0 },
            { x: 21,  z: -10, rot: 0 },
            { x: -21, z: 12,  rot: Math.PI },
            { x: -7,  z: 12,  rot: Math.PI },
            { x: 7,   z: 12,  rot: Math.PI },
            { x: 21,  z: 12,  rot: Math.PI }
        ];

        // Vehicle palette for models
        const carColors = [
            0x2563eb, // CyberPulse GT - Electric Blue
            0xf8fafc, // AeroVanguard 7 - Arctic White
            0x64748b, // VoltTransit Van - Steel Grey
            0x0ea5e9, // Nexus Urban E1 - Cyan
            0x0f172a, // Apex Cruiser - Obsidian Black
            0xeab308, // TerraCargo Hauler - Industrial Amber
            0xdc2626, // Hyperion Sprint - Crimson Red
            0x10b981  // Solstice Shuttle - Emerald Green
        ];

        fleetList.forEach((v, index) => {
            const vId = v.id;
            const pos = bayPositions[index % bayPositions.length];
            const baseColor = carColors[index % carColors.length];

            if (!this.vehicles[vId]) {
                // Create 3D Vehicle GameObject
                this._createVehicleModel(vId, v, pos, baseColor);
            }

            // Update Halo color based on health status
            this._updateVehicleHalo(vId, v.health_category, v.is_anomaly);

            // Update Battery glow based on SOC & Temperature
            this._updateBatteryVisuals(vId, v.soc, v.temperature);
        });
    }

    _createVehicleModel(vId, vData, bayPos, bodyColor) {
        const vehicleGroup = new THREE.Group();
        vehicleGroup.name = vId;
        vehicleGroup.position.set(bayPos.x, 0, bayPos.z);
        vehicleGroup.rotation.y = bayPos.rot;

        // 1. Bay Markings & Number
        const bayMat = new THREE.MeshBasicMaterial({ color: 0x475569 });
        const bayLineGeo = new THREE.BoxGeometry(4.5, 0.05, 7.5);
        const bayBox = new THREE.Mesh(bayLineGeo, new THREE.MeshBasicMaterial({ color: 0x1e293b, wireframe: true }));
        bayBox.position.y = 0.03;
        bayBox.userData = { vehicleId: vId };
        vehicleGroup.add(bayBox);

        // 2. Charging Pedestal
        const chargerGeo = new THREE.BoxGeometry(0.8, 2.2, 0.6);
        const chargerMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.5, roughness: 0.4 });
        const charger = new THREE.Mesh(chargerGeo, chargerMat);
        charger.position.set(2.4, 1.1, -3.2);
        charger.castShadow = true;
        charger.userData = { vehicleId: vId };
        vehicleGroup.add(charger);

        // Charger status screen light
        const screenGeo = new THREE.PlaneGeometry(0.4, 0.5);
        const screenMat = new THREE.MeshBasicMaterial({ color: 0x38bdf8 });
        const screen = new THREE.Mesh(screenGeo, screenMat);
        screen.position.set(2.4, 1.4, -2.89);
        vehicleGroup.add(screen);

        // 3. Vehicle Chassis & Body
        const isVan = vData.model_type.includes("Van") || vData.model_type.includes("Hauler");
        const bodyWidth = isVan ? 2.4 : 2.1;
        const bodyHeight = isVan ? 1.7 : 1.1;
        const bodyLength = isVan ? 5.2 : 4.4;

        const bodyGeo = new THREE.BoxGeometry(bodyWidth, bodyHeight, bodyLength);
        const bodyMat = new THREE.MeshStandardMaterial({
            color: bodyColor,
            metalness: 0.75,
            roughness: 0.25,
            transparent: true,
            opacity: 1.0
        });
        const body = new THREE.Mesh(bodyGeo, bodyMat);
        body.position.y = (bodyHeight / 2) + 0.5;
        body.castShadow = true;
        body.receiveShadow = true;
        body.userData = { isCarBody: true, vehicleId: vId };
        vehicleGroup.add(body);

        // 4. Cabin & Windows
        const cabinWidth = bodyWidth * 0.88;
        const cabinHeight = isVan ? 0.8 : 0.75;
        const cabinLength = isVan ? bodyLength * 0.75 : bodyLength * 0.52;
        const cabinGeo = new THREE.BoxGeometry(cabinWidth, cabinHeight, cabinLength);
        const cabinMat = new THREE.MeshStandardMaterial({
            color: 0x090d16,
            roughness: 0.1,
            metalness: 0.9,
            transparent: true,
            opacity: 0.85
        });
        const cabin = new THREE.Mesh(cabinGeo, cabinMat);
        cabin.position.set(0, body.position.y + (bodyHeight / 2) + (cabinHeight / 2) - 0.05, -0.2);
        cabin.castShadow = true;
        cabin.userData = { isCarBody: true, vehicleId: vId };
        vehicleGroup.add(cabin);

        // 5. LED Headlights & Taillights
        const headlightMat = new THREE.MeshBasicMaterial({ color: 0xffffff });
        const headlightGeo = new THREE.BoxGeometry(0.4, 0.15, 0.1);
        const hlLeft = new THREE.Mesh(headlightGeo, headlightMat);
        hlLeft.position.set(-0.7, body.position.y, (bodyLength / 2) + 0.01);
        const hlRight = hlLeft.clone();
        hlRight.position.x = 0.7;
        vehicleGroup.add(hlLeft, hlRight);

        const taillightMat = new THREE.MeshBasicMaterial({ color: 0xdc2626 });
        const tlLeft = new THREE.Mesh(headlightGeo, taillightMat);
        tlLeft.position.set(-0.7, body.position.y, -(bodyLength / 2) - 0.01);
        const tlRight = tlLeft.clone();
        tlRight.position.x = 0.7;
        vehicleGroup.add(tlLeft, tlRight);

        // 6. High-Voltage Battery Pack (Mounted along chassis floor)
        const battWidth = bodyWidth * 0.8;
        const battHeight = 0.3;
        const battLength = bodyLength * 0.7;
        const battGeo = new THREE.BoxGeometry(battWidth, battHeight, battLength);
        const battMat = new THREE.MeshStandardMaterial({
            color: 0x10b981,
            emissive: 0x059669,
            emissiveIntensity: 0.5,
            metalness: 0.4,
            roughness: 0.5
        });
        const batteryPack = new THREE.Mesh(battGeo, battMat);
        batteryPack.position.y = 0.4;
        batteryPack.castShadow = true;
        batteryPack.userData = { vehicleId: vId };
        vehicleGroup.add(batteryPack);
        this.batteryPacks[vId] = batteryPack;

        // 7. Wheels (4 Rubber Tires with Rims)
        const wheelGeo = new THREE.CylinderGeometry(0.42, 0.42, 0.32, 24);
        wheelGeo.rotateZ(Math.PI / 2);
        const wheelMat = new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.9 });
        const rimMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8, roughness: 0.2 });

        const wheelOffsets = [
            [-bodyWidth / 2 - 0.08, 0.42, bodyLength * 0.3],
            [bodyWidth / 2 + 0.08, 0.42, bodyLength * 0.3],
            [-bodyWidth / 2 - 0.08, 0.42, -bodyLength * 0.3],
            [bodyWidth / 2 + 0.08, 0.42, -bodyLength * 0.3]
        ];

        const carWheels = [];
        wheelOffsets.forEach(([wx, wy, wz]) => {
            const wheel = new THREE.Mesh(wheelGeo, wheelMat);
            wheel.position.set(wx, wy, wz);
            wheel.castShadow = true;
            wheel.userData = { vehicleId: vId };
            vehicleGroup.add(wheel);
            carWheels.push(wheel);
        });
        this.wheels[vId] = carWheels;

        // 8. Overhead Health Status Halo Ring
        const haloGeo = new THREE.TorusGeometry(1.4, 0.06, 16, 48);
        haloGeo.rotateX(Math.PI / 2);
        const haloMat = new THREE.MeshBasicMaterial({
            color: 0x16a34a,
            transparent: true,
            opacity: 0.85
        });
        const halo = new THREE.Mesh(haloGeo, haloMat);
        halo.position.set(0, bodyHeight + 1.8, 0);
        halo.userData = { vehicleId: vId };
        vehicleGroup.add(halo);
        this.halos[vId] = halo;

        vehicleGroup.userData = { vehicleId: vId };
        this.scene.add(vehicleGroup);
        this.vehicles[vId] = vehicleGroup;
    }

    _updateVehicleHalo(vId, healthCategory, isAnomaly) {
        const halo = this.halos[vId];
        if (!halo) return;

        let targetColor = 0x16a34a; // Green
        if (healthCategory === "Maintenance Required") {
            targetColor = 0xdc2626; // Red
        } else if (healthCategory === "Inspection Recommended" || isAnomaly) {
            targetColor = 0xd97706; // Amber
        }

        halo.material.color.setHex(targetColor);
    }

    _updateBatteryVisuals(vId, soc, temp) {
        const batt = this.batteryPacks[vId];
        if (!batt) return;

        // Temperature-dependent emissive tint:
        // Nominal (25-35°C): Emerald green
        // Warm (36-44°C): Amber
        // Overheating (>45°C): Hot orange-red
        if (temp > 45.0) {
            batt.material.emissive.setHex(0xdc2626);
            batt.material.emissiveIntensity = 0.8;
        } else if (temp > 36.0) {
            batt.material.emissive.setHex(0xd97706);
            batt.material.emissiveIntensity = 0.55;
        } else {
            batt.material.emissive.setHex(0x059669);
            batt.material.emissiveIntensity = 0.35;
        }
    }

    toggleXRayMode() {
        this.isXRayMode = !this.isXRayMode;
        Object.values(this.vehicles).forEach((group) => {
            group.traverse((child) => {
                if (child.userData && child.userData.isCarBody) {
                    child.material.opacity = this.isXRayMode ? 0.25 : 1.0;
                    child.material.transparent = true;
                }
            });
        });
        return this.isXRayMode;
    }

    selectVehicle(vId, notify = false) {
        if (!vId) return;
        this.selectedVehicleId = vId;
        const targetVehicle = this.vehicles[vId];
        if (!targetVehicle) return;

        // Position and display glowing selection indicator ring
        if (this.selectionRing) {
            this.selectionRing.position.set(targetVehicle.position.x, 0.05, targetVehicle.position.z);
            this.selectionRing.visible = true;
        }

        // Focus camera orbit target smoothly on selected vehicle
        if (this.controls) {
            const targetPos = targetVehicle.position;
            this.controls.target.set(targetPos.x, targetPos.y + 1.2, targetPos.z);
        }

        // Update HUD Selected Vehicle Label
        const hud = document.getElementById("hud-selected-id");
        if (hud) hud.textContent = vId;

        // Prevent infinite recursion: only notify caller if explicitly instructed (e.g. from 3D click)
        if (notify && this.onSelectCallback) {
            this.onSelectCallback(vId);
        }
    }

    resetCameraView(viewType = "overview") {
        if (!this.controls) return;

        if (viewType === "overview") {
            this.controls.target.set(0, 0, 0);
            this.camera.position.set(0, 32, 52);
        } else if (viewType === "topdown") {
            this.controls.target.set(0, 0, 0);
            this.camera.position.set(0, 65, 0.1);
        } else if (viewType === "focus" && this.selectedVehicleId) {
            const targetVehicle = this.vehicles[this.selectedVehicleId];
            if (targetVehicle) {
                const pos = targetVehicle.position;
                this.controls.target.set(pos.x, pos.y + 1.2, pos.z);
                this.camera.position.set(pos.x, pos.y + 4.0, pos.z + 9.0);
            }
        }
    }

    _findHitVehicleId(intersects) {
        for (const hit of intersects) {
            let obj = hit.object;
            let vId = obj.userData?.vehicleId;
            while (!vId && obj && obj.parent) {
                obj = obj.parent;
                if (obj.userData?.vehicleId) {
                    vId = obj.userData.vehicleId;
                    break;
                }
                if (this.vehicles[obj.name]) {
                    vId = obj.name;
                    break;
                }
            }
            if (vId && this.vehicles[vId]) {
                return vId;
            }
        }
        return null;
    }

    _onClick(event) {
        const rect = this.renderer.domElement.getBoundingClientRect();
        this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
        this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

        this.raycaster.setFromCamera(this.mouse, this.camera);
        const intersects = this.raycaster.intersectObjects(this.scene.children, true);

        const vId = this._findHitVehicleId(intersects);
        if (vId) {
            this.selectVehicle(vId, true);
        }
    }

    _onMouseMove(event) {
        const rect = this.renderer.domElement.getBoundingClientRect();
        this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
        this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

        this.raycaster.setFromCamera(this.mouse, this.camera);
        const intersects = this.raycaster.intersectObjects(this.scene.children, true);

        const vId = this._findHitVehicleId(intersects);
        this.renderer.domElement.style.cursor = vId ? "pointer" : "default";
    }

    _onWindowResize() {
        if (!this.container || !this.renderer || !this.camera) return;
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }

    animate() {
        this.animationFrameId = requestAnimationFrame(this.animate);

        const time = performance.now() * 0.001;

        // Subtle floating rotation for halos
        Object.values(this.halos).forEach((halo) => {
            if (halo) {
                halo.rotation.z = time * 0.6;
                halo.position.y = 2.4 + Math.sin(time * 2.0) * 0.08;
            }
        });

        // Pulsing and rotating active selection ring
        if (this.selectionRing && this.selectionRing.visible) {
            this.selectionRing.rotation.z = time * 0.8;
            this.selectionRing.material.opacity = 0.75 + Math.sin(time * 4.0) * 0.2;
        }

        if (this.controls) {
            this.controls.update();
        }

        if (this.renderer && this.scene && this.camera) {
            this.renderer.render(this.scene, this.camera);
        }
    }
}

window.EVFleet3DScene = EVFleet3DScene;
