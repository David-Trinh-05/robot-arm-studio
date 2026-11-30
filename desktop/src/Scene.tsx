import { useEffect, useRef } from "react";
import * as T from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { coords, lengths, type Session, type Angles } from "./model";

export function Scene({ session, reset }: { session: Session; reset: number }) {
  const host = useRef<HTMLDivElement>(null);
  const latest = useRef(session);
  latest.current = session;
  useEffect(() => {
    const node = host.current!;
    let renderer: T.WebGLRenderer;
    try {
      renderer = new T.WebGLRenderer({ antialias: true });
    } catch {
      node.textContent = "Cần WebGL để hiển thị robot 3D.";
      return;
    }
    node.appendChild(renderer.domElement);
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.shadowMap.enabled = true;
    const scene = new T.Scene();
    scene.background = new T.Color("#e5eae7");
    scene.fog = new T.Fog("#e5eae7", 1000, 2100);
    const camera = new T.PerspectiveCamera(35, 1, 1, 3500);
    const controls = new OrbitControls(camera, renderer.domElement);
    const dims = lengths(latest.current.long),
      scale = dims[1] / 200;
    controls.target.set(160 * scale, 105 * scale, 0);
    camera.position.set(595 * scale, 370 * scale, 645 * scale);
    controls.update();
    controls.minDistance = 180 * scale;
    controls.maxDistance = 1550 * scale;
    controls.maxPolarAngle = Math.PI * 0.49;
    scene.add(new T.HemisphereLight(0xffffff, 0xa6b0ae, 2.3));
    const light = new T.DirectionalLight(0xffffff, 3);
    light.position.set(250, 650, 290);
    light.castShadow = true;
    Object.assign(light.shadow.camera, {
      left: -850,
      right: 850,
      top: 850,
      bottom: -850,
      far: 2000,
    });
    light.shadow.mapSize.set(1024, 1024);
    light.shadow.bias = -0.001;
    scene.add(light);
    const floor = new T.Mesh(
      new T.PlaneGeometry(7000, 7000),
      new T.MeshStandardMaterial({ color: 0xe1e6e3 }),
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);
    const grid = new T.GridHelper(3600, 90, 0xafbeb8, 0xc5cfca);
    grid.position.y = 0.6;
    scene.add(grid);
    const metal = (color: string) =>
      new T.MeshStandardMaterial({ color, metalness: 0.38, roughness: 0.4 });
    const shell = metal("#e2e5dc"),
      dark = metal("#283339"),
      accent = metal("#238e7f"),
      steel = metal("#899998");
    function mesh(
      parent: T.Object3D,
      geometry: T.BufferGeometry,
      mat: T.Material,
      x: number,
      y: number,
      z = 0,
    ) {
      const m = new T.Mesh(geometry, mat);
      m.position.set(x, y, z);
      m.castShadow = true;
      m.receiveShadow = true;
      parent.add(m);
      return m;
    }
    function cylinder(
      p: T.Object3D,
      r: number,
      h: number,
      y: number,
      mat: T.Material,
    ) {
      return mesh(p, new T.CylinderGeometry(r, r, h, 48), mat, 0, y);
    }
    cylinder(scene, 62, 12, 7, dark);
    cylinder(scene, 52, 15, 20, steel);
    const base = new T.Group();
    scene.add(base);
    cylinder(base, 44, 19, 35, accent);
    cylinder(base, 37, dims[0] - 40, (dims[0] + 40) / 2, shell);
    let parent: T.Object3D = base;
    const pivots: T.Group[] = [];
    dims.slice(1).forEach((length, i) => {
      const group = new T.Group();
      parent.add(group);
      group.position.set(i ? dims[i] : 0, i ? 0 : dims[0], 0);
      pivots.push(group);
      const radius = (i === 0 ? 24 : i === 1 ? 20 : 13) * Math.sqrt(scale);
      for (const side of [-1, 1]) {
        const plate = new T.Shape();
        plate.moveTo(0, -radius);
        plate.lineTo(length, -radius * 0.63);
        plate.absarc(
          length,
          0,
          radius * 0.63,
          -Math.PI / 2,
          Math.PI / 2,
          false,
        );
        plate.lineTo(0, radius);
        plate.absarc(0, 0, radius, Math.PI / 2, Math.PI * 1.5, false);
        mesh(
          group,
          new T.ExtrudeGeometry(plate, {
            depth: 6,
            bevelThickness: 2,
            bevelSize: 2,
            bevelSegments: 2,
          }),
          i === 2 ? dark : shell,
          0,
          0,
          side * radius * 0.65 - 3,
        );
      }
      mesh(
        group,
        new T.BoxGeometry(length * 0.8, radius * 0.96, radius * 1.17),
        steel,
        length * 0.5,
        0,
      );
      const hub = mesh(
        group,
        new T.CylinderGeometry(radius * 0.8, radius * 0.8, radius * 1.95, 40),
        dark,
        0,
        0,
      );
      hub.rotation.x = Math.PI / 2;
      for (const side of [-1, 1]) {
        const cap = mesh(
          group,
          new T.CylinderGeometry(radius * 0.49, radius * 0.49, 3, 32),
          accent,
          0,
          0,
          side * radius,
        );
        cap.rotation.x = Math.PI / 2;
      }
      parent = group;
    });
    const tip = mesh(
      parent,
      new T.SphereGeometry(5, 20, 12),
      accent,
      dims[3],
      0,
    );
    tip.castShadow = false;
    const path = new T.Line(
      new T.BufferGeometry(),
      new T.LineBasicMaterial({ color: 0xb66931 }),
    );
    scene.add(path);
    const resize = new ResizeObserver(() => {
      const w = node.clientWidth,
        h = node.clientHeight;
      if (w && h) {
        renderer.setSize(w, h, false);
        camera.aspect = w / h;
        camera.updateProjectionMatrix();
      }
    });
    resize.observe(node);
    let last: Session | undefined;
    renderer.setAnimationLoop(() => {
      const s = latest.current;
      if (s !== last) {
        base.rotation.y = (s.angles[0] * Math.PI) / 180;
        pivots.forEach(
          (p, i) => (p.rotation.z = (s.angles[i + 1] * Math.PI) / 180),
        );
        let prev = s.angles;
        const positions: T.Vector3[] = [];
        for (const point of s.points) {
          for (let k = 0; k <= 24; k++) {
            const a = prev.map(
              (v, i) => v + ((point.angles[i] - v) * k) / 24,
            ) as Angles;
            const [x, y, z] = coords(a, s.long);
            positions.push(new T.Vector3(x, z, -y));
          }
          prev = point.angles;
        }
        path.geometry.dispose();
        path.geometry = new T.BufferGeometry().setFromPoints(positions);
        last = s;
      }
      renderer.render(scene, camera);
    });
    return () => {
      resize.disconnect();
      renderer.setAnimationLoop(null);
      controls.dispose();
      scene.traverse((o) => {
        if (o instanceof T.Mesh || o instanceof T.Line) {
          o.geometry.dispose();
          for (const m of [o.material].flat()) m.dispose();
        }
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [session.long, reset]);
  return <div ref={host} className="viewport" />;
}
