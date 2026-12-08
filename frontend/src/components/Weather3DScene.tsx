"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  getWeatherAnimationSpec,
  resolveWeatherConditionKey,
  type WeatherConditionKey,
} from "@/lib/weather-condition-mapper";
import { WeatherAnimation } from "@/components/WeatherAnimation";

export interface Weather3DSceneProps {
  condition?: string | null;
  weatherCode?: number | null;
  temperature?: number | null;
  intensity?: "low" | "medium" | "high";
  width?: number | string;
  height?: number | string;
  interactive?: boolean;
  animated?: boolean;
  className?: string;
}

function resolveIntensity(
  key: WeatherConditionKey,
  override?: "low" | "medium" | "high"
): "low" | "medium" | "high" {
  if (override) return override;
  if (
    key === "heavy_rain" ||
    key === "thunderstorm" ||
    key === "thunderstorm_rain" ||
    key === "heavy_snow"
  ) {
    return "high";
  }
  if (
    key === "moderate_rain" ||
    key === "snow" ||
    key === "overcast" ||
    key === "windy"
  ) {
    return "medium";
  }
  return "low";
}

function getSceneBackgroundGradient(key: WeatherConditionKey): string {
  switch (key) {
    case "clear_sky":
    case "mainly_clear":
      return "from-[#0B3A66] via-[#12538C] to-[#0A2542]";
    case "partly_cloudy":
      return "from-[#0D3257] via-[#103D66] to-[#081F36]";
    case "cloudy":
      return "from-[#122D47] via-[#173957] to-[#0B1F33]";
    case "overcast":
      return "from-[#162738] via-[#1B2F42] to-[#0C1926]";
    case "light_drizzle":
    case "drizzle":
    case "light_rain":
    case "moderate_rain":
    case "heavy_rain":
      return "from-[#09243D] via-[#0E3152] to-[#071829]";
    case "thunderstorm":
    case "thunderstorm_rain":
      return "from-[#0B172B] via-[#132240] to-[#07101F]";
    case "fog":
    case "mist":
    case "haze":
    case "dust":
      return "from-[#182E42] via-[#1E3950] to-[#0F2130]";
    case "light_snow":
    case "snow":
    case "heavy_snow":
      return "from-[#123659] via-[#1B4973] to-[#0D253D]";
    case "windy":
      return "from-[#0B3052] via-[#12426E] to-[#081E33]";
    default:
      return "from-[#0B2845] via-[#103559] to-[#07182B]";
  }
}

export function Weather3DScene({
  condition,
  weatherCode,
  temperature,
  intensity,
  width = "100%",
  height = 240,
  interactive = true,
  animated = true,
  className = "",
}: Weather3DSceneProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [webglFailed, setWebglFailed] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [ready, setReady] = useState(false);

  const conditionKey = useMemo(
    () => resolveWeatherConditionKey(condition, weatherCode),
    [condition, weatherCode]
  );
  const spec = useMemo(
    () => getWeatherAnimationSpec(condition, weatherCode),
    [condition, weatherCode]
  );
  const resolvedIntensity = useMemo(
    () => resolveIntensity(conditionKey, intensity),
    [conditionKey, intensity]
  );

  // Store dynamic props in refs so we can smoothly update without recreating WebGL context
  const stateRef = useRef({
    conditionKey,
    resolvedIntensity,
    interactive,
    animated,
    pointerX: 0,
    pointerY: 0,
    isVisible: true,
  });

  useEffect(() => {
    stateRef.current.conditionKey = conditionKey;
    stateRef.current.resolvedIntensity = resolvedIntensity;
    stateRef.current.interactive = interactive;
    stateRef.current.animated = animated;
  }, [conditionKey, resolvedIntensity, interactive, animated]);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  // Build Three.js scene once and rebuild only scene contents when condition changes
  const rebuildSceneRef = useRef<((key: WeatherConditionKey, lvl: "low" | "medium" | "high") => void) | null>(null);

  useEffect(() => {
    if (rebuildSceneRef.current) {
      rebuildSceneRef.current(conditionKey, resolvedIntensity);
    }
  }, [conditionKey, resolvedIntensity]);

  useEffect(() => {
    if (reducedMotion || !animated) return;
    const el = containerRef.current;
    if (!el) return;

    let disposed = false;
    let rafId = 0;
    let renderer: import("three").WebGLRenderer | null = null;
    let resizeObserver: ResizeObserver | null = null;
    let intersectionObserver: IntersectionObserver | null = null;

    const disposableGeometries: import("three").BufferGeometry[] = [];
    const disposableMaterials: import("three").Material[] = [];

    const clearGroup = (group: import("three").Group) => {
      while (group.children.length > 0) {
        group.remove(group.children[0]);
      }
      while (disposableGeometries.length > 0) {
        disposableGeometries.pop()?.dispose();
      }
      while (disposableMaterials.length > 0) {
        disposableMaterials.pop()?.dispose();
      }
    };

    import("three")
      .then((THREE) => {
        if (disposed || !containerRef.current) return;

        const rect = el.getBoundingClientRect();
        const w = Math.max(200, rect.width || 320);
        const h = Math.max(140, rect.height || 240);

        try {
          renderer = new THREE.WebGLRenderer({
            antialias: true,
            alpha: true,
            powerPreference: "high-performance",
          });
        } catch {
          setWebglFailed(true);
          return;
        }

        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
        renderer.setSize(w, h);
        renderer.domElement.style.width = "100%";
        renderer.domElement.style.height = "100%";
        renderer.domElement.style.display = "block";
        el.innerHTML = "";
        el.appendChild(renderer.domElement);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 100);
        camera.position.set(0, 0.4, 8.2);

        const ambientLight = new THREE.AmbientLight(0xdbeeff, 1.15);
        scene.add(ambientLight);

        const keyLight = new THREE.DirectionalLight(0xffffff, 1.4);
        keyLight.position.set(4, 6, 5);
        scene.add(keyLight);

        const lightningLight = new THREE.PointLight(0xa5f3fc, 0, 20);
        lightningLight.position.set(0, 2.5, 2);
        scene.add(lightningLight);

        const weatherGroup = new THREE.Group();
        scene.add(weatherGroup);

        // Per-frame animation callbacks
        type TickFn = (t: number, dt: number) => void;
        let tickCallbacks: TickFn[] = [];
        const dummy = new THREE.Object3D();

        const makeCloud = (
          scale: number,
          colorHex: number,
          opacity = 0.92
        ): import("three").Group => {
          const cloud = new THREE.Group();
          const mat = new THREE.MeshStandardMaterial({
            color: colorHex,
            roughness: 0.85,
            metalness: 0.05,
            transparent: opacity < 1,
            opacity,
          });
          disposableMaterials.push(mat);

          const puffs: Array<[number, number, number, number]> = [
            [0, 0.12, 0, 0.72],
            [-0.65, -0.05, 0.1, 0.54],
            [0.68, -0.04, -0.05, 0.56],
            [-0.25, 0.34, 0.12, 0.48],
            [0.32, 0.28, -0.08, 0.45],
          ];
          const sphereGeo = new THREE.SphereGeometry(1, 16, 14);
          disposableGeometries.push(sphereGeo);

          for (const [px, py, pz, r] of puffs) {
            const m = new THREE.Mesh(sphereGeo, mat);
            m.position.set(px, py, pz);
            m.scale.setScalar(r);
            cloud.add(m);
          }
          cloud.scale.setScalar(scale);
          return cloud;
        };

        const buildSceneForCondition = (
          key: WeatherConditionKey,
          lvl: "low" | "medium" | "high"
        ) => {
          clearGroup(weatherGroup);
          tickCallbacks = [];
          lightningLight.intensity = 0;

          const isMobile = window.innerWidth < 640;
          const mult = isMobile ? 0.55 : 1;

          const isClear = key === "clear_sky" || key === "mainly_clear";
          const isPartly = key === "partly_cloudy";
          const isCloudy = key === "cloudy";
          const isOvercast = key === "overcast";
          const isDrizzle = key === "light_drizzle" || key === "drizzle";
          const isRain =
            isDrizzle ||
            key === "light_rain" ||
            key === "moderate_rain" ||
            key === "heavy_rain" ||
            key === "thunderstorm" ||
            key === "thunderstorm_rain";
          const isStorm =
            key === "thunderstorm" || key === "thunderstorm_rain";
          const isFog =
            key === "fog" || key === "mist" || key === "haze" || key === "dust";
          const isSnow =
            key === "light_snow" || key === "snow" || key === "heavy_snow";
          const isWindy = key === "windy";

          // Adjust lighting by mood
          ambientLight.intensity = isStorm ? 0.55 : isOvercast ? 0.75 : 1.15;
          keyLight.intensity = isStorm ? 0.65 : isOvercast ? 0.85 : 1.4;

          // 1. SUN + RAYS (Clear / Mainly Clear / Partly Cloudy)
          if (isClear || isPartly) {
            const sunGroup = new THREE.Group();
            sunGroup.position.set(isPartly ? -1.4 : 0, isPartly ? 0.85 : 0.2, -0.8);

            const sunGeo = new THREE.SphereGeometry(0.95, 28, 24);
            const sunMat = new THREE.MeshBasicMaterial({ color: 0xffd166 });
            disposableGeometries.push(sunGeo);
            disposableMaterials.push(sunMat);
            sunGroup.add(new THREE.Mesh(sunGeo, sunMat));

            const glowGeo = new THREE.SphereGeometry(1.28, 24, 20);
            const glowMat = new THREE.MeshBasicMaterial({
              color: 0xf5b94c,
              transparent: true,
              opacity: 0.25,
            });
            disposableGeometries.push(glowGeo);
            disposableMaterials.push(glowMat);
            const glowMesh = new THREE.Mesh(glowGeo, glowMat);
            sunGroup.add(glowMesh);

            const raysGroup = new THREE.Group();
            const rayGeo = new THREE.ConeGeometry(0.11, 0.52, 8);
            const rayMat = new THREE.MeshBasicMaterial({
              color: 0xfde68a,
              transparent: true,
              opacity: 0.75,
            });
            disposableGeometries.push(rayGeo);
            disposableMaterials.push(rayMat);
            for (let i = 0; i < 10; i++) {
              const angle = (i / 10) * Math.PI * 2;
              const ray = new THREE.Mesh(rayGeo, rayMat);
              ray.position.set(Math.cos(angle) * 1.48, Math.sin(angle) * 1.48, 0);
              ray.rotation.z = angle - Math.PI / 2;
              raysGroup.add(ray);
            }
            sunGroup.add(raysGroup);
            weatherGroup.add(sunGroup);

            // Subtle atmospheric shimmer particles for clear sky
            if (isClear) {
              const count = Math.round(45 * mult);
              const moteGeo = new THREE.SphereGeometry(0.03, 6, 6);
              const moteMat = new THREE.MeshBasicMaterial({
                color: 0x9befff,
                transparent: true,
                opacity: 0.55,
              });
              disposableGeometries.push(moteGeo);
              disposableMaterials.push(moteMat);
              const motes = new THREE.InstancedMesh(moteGeo, moteMat, count);
              const data = Array.from({ length: count }, () => ({
                x: (Math.random() - 0.5) * 9,
                y: (Math.random() - 0.5) * 4.5,
                z: (Math.random() - 0.5) * 3,
                speed: 0.3 + Math.random() * 0.5,
                phase: Math.random() * Math.PI * 2,
              }));
              weatherGroup.add(motes);

              tickCallbacks.push((t) => {
                raysGroup.rotation.z = t * 0.22;
                const pulse = 1 + Math.sin(t * 2) * 0.05;
                glowMesh.scale.setScalar(pulse);
                data.forEach((d, idx) => {
                  dummy.position.set(
                    d.x + Math.sin(t * d.speed + d.phase) * 0.3,
                    d.y + Math.cos(t * d.speed + d.phase) * 0.2,
                    d.z
                  );
                  dummy.scale.setScalar(1);
                  dummy.updateMatrix();
                  motes.setMatrixAt(idx, dummy.matrix);
                });
                motes.instanceMatrix.needsUpdate = true;
              });
            } else {
              tickCallbacks.push((t) => {
                raysGroup.rotation.z = t * 0.18;
              });
            }
          }

          // 2. CLOUDS (Partly Cloudy, Cloudy, Overcast, Rain, Storm, Snow, Windy)
          if (isPartly || isCloudy || isOvercast || isRain || isSnow || isWindy) {
            const cloudCount = isOvercast || isStorm ? 6 : isCloudy ? 5 : 3;
            const cloudColor = isStorm
              ? 0x334b63
              : isOvercast
              ? 0x627c94
              : isRain
              ? 0x7b98b2
              : 0xdbeeff;

            const clouds: Array<{
              mesh: import("three").Group;
              baseX: number;
              baseY: number;
              speed: number;
              phase: number;
            }> = [];

            for (let i = 0; i < cloudCount; i++) {
              const scale = isOvercast ? 1.15 : 0.85 + (i % 3) * 0.18;
              const cloud = makeCloud(
                scale,
                cloudColor,
                isOvercast ? 0.96 : 0.9
              );
              const bx = -3.4 + (i / Math.max(1, cloudCount - 1)) * 6.8;
              const by = isRain || isStorm ? 1.35 + (i % 2) * 0.35 : 0.35 + (i % 3) * 0.45;
              const bz = -0.6 + (i % 3) * 0.45;
              cloud.position.set(bx, by, bz);
              weatherGroup.add(cloud);
              clouds.push({
                mesh: cloud,
                baseX: bx,
                baseY: by,
                speed: isWindy ? 0.95 : 0.22 + (i % 3) * 0.07,
                phase: i * 1.4,
              });
            }

            tickCallbacks.push((t) => {
              for (const c of clouds) {
                const span = 9.5;
                const x =
                  ((((c.baseX + t * c.speed + span / 2) % span) + span) % span) -
                  span / 2;
                c.mesh.position.x = x;
                c.mesh.position.y =
                  c.baseY + Math.sin(t * 0.7 + c.phase) * 0.08;
              }
            });
          }

          // 3. RAIN & SPLASHES (InstancedMesh)
          if (isRain) {
            const baseCount =
              lvl === "high" ? 320 : lvl === "medium" ? 190 : 95;
            const count = Math.round(baseCount * mult);

            const dropGeo = new THREE.CylinderGeometry(0.012, 0.012, isDrizzle ? 0.24 : 0.42, 4);
            const dropMat = new THREE.MeshBasicMaterial({
              color: 0x65e5f5,
              transparent: true,
              opacity: isDrizzle ? 0.55 : 0.75,
            });
            disposableGeometries.push(dropGeo);
            disposableMaterials.push(dropMat);

            const rainMesh = new THREE.InstancedMesh(dropGeo, dropMat, count);
            const drops = Array.from({ length: count }, () => ({
              x: (Math.random() - 0.5) * 9.5,
              y: -2.2 + Math.random() * 4.2,
              z: (Math.random() - 0.5) * 3.5,
              vy: (isDrizzle ? 2.4 : lvl === "high" ? 6.5 : 4.5) + Math.random() * 1.5,
            }));
            weatherGroup.add(rainMesh);

            // Subtle splash rings on moderate/heavy rain
            const splashCount = lvl === "low" ? 0 : Math.round(14 * mult);
            let splashMesh: import("three").InstancedMesh | null = null;
            const splashes: Array<{ x: number; z: number; phase: number }> = [];
            if (splashCount > 0) {
              const ringGeo = new THREE.RingGeometry(0.06, 0.1, 14);
              const ringMat = new THREE.MeshBasicMaterial({
                color: 0x65e5f5,
                transparent: true,
                opacity: 0.45,
                side: THREE.DoubleSide,
              });
              disposableGeometries.push(ringGeo);
              disposableMaterials.push(ringMat);
              splashMesh = new THREE.InstancedMesh(ringGeo, ringMat, splashCount);
              for (let i = 0; i < splashCount; i++) {
                splashes.push({
                  x: (Math.random() - 0.5) * 7,
                  z: (Math.random() - 0.5) * 2.5,
                  phase: Math.random() * Math.PI * 2,
                });
              }
              weatherGroup.add(splashMesh);
            }

            let nextFlashAt = 2.6;
            tickCallbacks.push((t, dt) => {
              drops.forEach((d, idx) => {
                d.y -= d.vy * dt;
                d.x -= 0.45 * dt;
                if (d.y < -2.1) {
                  d.y = 1.8 + Math.random() * 0.4;
                  d.x = (Math.random() - 0.5) * 9.5;
                }
                dummy.position.set(d.x, d.y, d.z);
                dummy.rotation.set(0, 0, -0.1);
                dummy.scale.setScalar(1);
                dummy.updateMatrix();
                rainMesh.setMatrixAt(idx, dummy.matrix);
              });
              rainMesh.instanceMatrix.needsUpdate = true;

              if (splashMesh) {
                splashes.forEach((s, idx) => {
                  const cycle = ((t * 1.8 + s.phase) % 1);
                  dummy.position.set(s.x, -2.05, s.z);
                  dummy.rotation.set(-Math.PI / 2, 0, 0);
                  dummy.scale.setScalar(0.5 + cycle * 1.4);
                  dummy.updateMatrix();
                  splashMesh!.setMatrixAt(idx, dummy.matrix);
                });
                splashMesh.instanceMatrix.needsUpdate = true;
              }

              // Occasional gentle lightning flash (safe <= 1 flash per ~3s)
              if (isStorm) {
                if (t > nextFlashAt) {
                  lightningLight.intensity = 5.5;
                  nextFlashAt = t + 2.8 + Math.random() * 2.5;
                } else {
                  lightningLight.intensity = Math.max(
                    0,
                    lightningLight.intensity - dt * 18
                  );
                }
              }
            });
          }

          // 4. SNOW (InstancedMesh)
          if (isSnow) {
            const count = Math.round((lvl === "high" ? 220 : 120) * mult);
            const flakeGeo = new THREE.SphereGeometry(0.045, 8, 8);
            const flakeMat = new THREE.MeshBasicMaterial({
              color: 0xf4f9ff,
              transparent: true,
              opacity: 0.9,
            });
            disposableGeometries.push(flakeGeo);
            disposableMaterials.push(flakeMat);
            const snowMesh = new THREE.InstancedMesh(flakeGeo, flakeMat, count);
            const flakes = Array.from({ length: count }, () => ({
              x: (Math.random() - 0.5) * 9,
              y: -2.0 + Math.random() * 4.2,
              z: (Math.random() - 0.5) * 3.5,
              vy: 0.55 + Math.random() * 0.6,
              phase: Math.random() * Math.PI * 2,
            }));
            weatherGroup.add(snowMesh);

            tickCallbacks.push((t, dt) => {
              flakes.forEach((f, idx) => {
                f.y -= f.vy * dt;
                f.x += Math.sin(t * 1.4 + f.phase) * 0.35 * dt;
                if (f.y < -2.1) {
                  f.y = 2.1;
                  f.x = (Math.random() - 0.5) * 9;
                }
                dummy.position.set(f.x, f.y, f.z);
                dummy.rotation.set(0, 0, 0);
                dummy.scale.setScalar(1);
                dummy.updateMatrix();
                snowMesh.setMatrixAt(idx, dummy.matrix);
              });
              snowMesh.instanceMatrix.needsUpdate = true;
            });
          }

          // 5. FOG / MIST / HAZE
          if (isFog) {
            const layerGeo = new THREE.PlaneGeometry(11, 1.4);
            const fogLayers: Array<{
              mesh: import("three").Mesh;
              baseX: number;
              speed: number;
            }> = [];
            for (let i = 0; i < 6; i++) {
              const mat = new THREE.MeshBasicMaterial({
                color: 0x9db2c7,
                transparent: true,
                opacity: 0.14 + (i % 2) * 0.06,
                depthWrite: false,
              });
              disposableMaterials.push(mat);
              const plane = new THREE.Mesh(layerGeo, mat);
              const bx = (i % 2 === 0 ? -1 : 1) * 0.8;
              plane.position.set(bx, -1.2 + i * 0.45, -1 + i * 0.35);
              weatherGroup.add(plane);
              fogLayers.push({
                mesh: plane,
                baseX: bx,
                speed: 0.2 + i * 0.05,
              });
            }
            disposableGeometries.push(layerGeo);

            tickCallbacks.push((t) => {
              fogLayers.forEach((l, i) => {
                l.mesh.position.x = l.baseX + Math.sin(t * l.speed + i) * 1.1;
              });
            });
          }

          // 6. WINDY PARTICLES & TRAILS
          if (isWindy) {
            const count = Math.round(70 * mult);
            const streakGeo = new THREE.BoxGeometry(0.55, 0.022, 0.022);
            const streakMat = new THREE.MeshBasicMaterial({
              color: 0x65e5f5,
              transparent: true,
              opacity: 0.6,
            });
            disposableGeometries.push(streakGeo);
            disposableMaterials.push(streakMat);
            const streaks = new THREE.InstancedMesh(streakGeo, streakMat, count);
            const items = Array.from({ length: count }, () => ({
              x: (Math.random() - 0.5) * 10,
              y: (Math.random() - 0.5) * 3.8,
              z: (Math.random() - 0.5) * 2.5,
              vx: 3.5 + Math.random() * 2.5,
            }));
            weatherGroup.add(streaks);

            tickCallbacks.push((_t, dt) => {
              items.forEach((p, idx) => {
                p.x += p.vx * dt;
                if (p.x > 5.2) p.x = -5.2;
                dummy.position.set(p.x, p.y, p.z);
                dummy.rotation.set(0, 0, 0);
                dummy.scale.setScalar(1);
                dummy.updateMatrix();
                streaks.setMatrixAt(idx, dummy.matrix);
              });
              streaks.instanceMatrix.needsUpdate = true;
            });
          }
        };

        rebuildSceneRef.current = buildSceneForCondition;
        buildSceneForCondition(
          stateRef.current.conditionKey,
          stateRef.current.resolvedIntensity
        );
        setReady(true);

        const clock = new THREE.Clock();

        const animate = () => {
          if (disposed) return;
          rafId = requestAnimationFrame(animate);
          if (!stateRef.current.isVisible || !stateRef.current.animated) return;

          const dt = Math.min(clock.getDelta(), 0.05);
          const elapsed = clock.elapsedTime;

          // Subtle interactive pointer parallax
          const targetCamX = stateRef.current.interactive
            ? stateRef.current.pointerX * 0.55
            : 0;
          const targetCamY = stateRef.current.interactive
            ? 0.4 - stateRef.current.pointerY * 0.3
            : 0.4;
          camera.position.x += (targetCamX - camera.position.x) * 0.06;
          camera.position.y += (targetCamY - camera.position.y) * 0.06;
          camera.lookAt(0, 0.1, 0);

          for (const fn of tickCallbacks) {
            fn(elapsed, dt);
          }

          renderer?.render(scene, camera);
        };
        rafId = requestAnimationFrame(animate);

        resizeObserver = new ResizeObserver((entries) => {
          const entry = entries[0];
          if (!entry || !renderer) return;
          const nw = Math.max(200, entry.contentRect.width);
          const nh = Math.max(140, entry.contentRect.height);
          camera.aspect = nw / nh;
          camera.updateProjectionMatrix();
          renderer.setSize(nw, nh);
        });
        resizeObserver.observe(el);

        intersectionObserver = new IntersectionObserver(
          (entries) => {
            if (entries[0]) {
              stateRef.current.isVisible = entries[0].isIntersecting;
            }
          },
          { threshold: 0.05 }
        );
        intersectionObserver.observe(el);
      })
      .catch(() => {
        if (!disposed) setWebglFailed(true);
      });

    return () => {
      disposed = true;
      cancelAnimationFrame(rafId);
      resizeObserver?.disconnect();
      intersectionObserver?.disconnect();
      if (renderer) {
        renderer.dispose();
        renderer.domElement.remove();
      }
      rebuildSceneRef.current = null;
    };
  }, [reducedMotion, animated]);

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!interactive) return;
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return;
    stateRef.current.pointerX = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    stateRef.current.pointerY = ((e.clientY - rect.top) / rect.height) * 2 - 1;
  };

  const handlePointerLeave = () => {
    stateRef.current.pointerX = 0;
    stateRef.current.pointerY = 0;
  };

  const useFallback = webglFailed || reducedMotion || !animated;
  const bgGradient = getSceneBackgroundGradient(conditionKey);

  return (
    <div
      onPointerMove={handlePointerMove}
      onPointerLeave={handlePointerLeave}
      style={{ width, height }}
      role="img"
      aria-label={`Live 3D weather visualization: ${spec.label}${
        temperature !== null && temperature !== undefined
          ? `, ${temperature.toFixed(1)}°C`
          : ""
      }`}
      className={`relative overflow-hidden rounded-2xl border border-borderblue/80 bg-gradient-to-br ${bgGradient} ${className}`}
    >
      {!useFallback && (
        <div
          ref={containerRef}
          className={`h-full w-full transition-opacity duration-300 ${
            ready ? "opacity-100" : "opacity-0"
          }`}
        />
      )}

      {(useFallback || !ready) && (
        <div className="absolute inset-0 flex items-center justify-center">
          <WeatherAnimation
            condition={condition}
            weatherCode={weatherCode}
            temperature={temperature}
            animated={!reducedMotion && animated}
            size="xl"
          />
        </div>
      )}

      {/* Subtle scene label pill */}
      <div className="pointer-events-none absolute bottom-2.5 left-3 inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-navy-950/60 px-2.5 py-0.5 text-[10px] font-semibold text-skytech-300 backdrop-blur-sm">
        <span className="h-1.5 w-1.5 rounded-full bg-skytech-400" />
        <span>{useFallback ? spec.label : `Live 3D · ${spec.label}`}</span>
      </div>
    </div>
  );
}

export default Weather3DScene;
