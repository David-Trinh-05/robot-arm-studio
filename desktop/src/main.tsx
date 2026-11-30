import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { invoke, isTauri } from "@tauri-apps/api/core";
import {
  Activity,
  Box,
  Orbit,
  FolderOpen,
  Save,
  RotateCcw,
  Scan,
  Plus,
  Trash2,
  Play,
  Square,
  SlidersHorizontal,
  Waypoints,
  ChevronUp,
  ChevronDown,
  MousePointer2,
  Layers3,
} from "lucide-react";
import { Scene } from "./Scene";
import {
  coords,
  home,
  initial,
  joints,
  parseSession,
  type Angles,
  type Session,
} from "./model";
import "./style.css";

function App() {
  const [s, set] = useState<Session>(() => {
    try {
      return parseSession(localStorage.getItem("studio") || "");
    } catch {
      return initial;
    }
  });
  const [selected, select] = useState(0),
    [running, run] = useState(false),
    [camera, reset] = useState(0),
    [message, msg] = useState(""),
    [platform, os] = useState("Web");
  const file = useRef<HTMLInputElement>(null),
    frame = useRef(0),
    list = useRef<HTMLElement>(null);
  const documentText = JSON.stringify(
    { ...s, format: "robot-studio-workspace-1" },
    null,
    2,
  );
  useEffect(() => {
    if (!running) {
      try {
        localStorage.setItem("studio", documentText);
      } catch {
        msg("Bộ nhớ cục bộ đầy. Hãy lưu phiên ra tệp.");
      }
    }
  }, [documentText, running]);
  useEffect(() => {
    if (isTauri())
      invoke<string>("platform")
        .then(os)
        .catch(() => os("Desktop"));
    return () => cancelAnimationFrame(frame.current);
  }, []);
  const tcp = coords(s.angles, s.long),
    limits = s.long ? "710" : "450";
  function change(i: number, n: number) {
    set((old) => ({
      ...old,
      angles: old.angles.map((v, j) => (j === i ? n : v)) as Angles,
    }));
  }
  function stop() {
    cancelAnimationFrame(frame.current);
    run(false);
  }
  function play() {
    if (!s.points.length) return;
    const steps = [s.angles, ...s.points.map((p) => p.angles)];
    const ends = [0];
    steps
      .slice(1)
      .forEach((v, i) =>
        ends.push(
          ends[i] +
            (Math.max(...v.map((x, j) => Math.abs(x - steps[i][j]))) /
              s.speed) *
              1000,
        ),
      );
    const start = performance.now();
    run(true);
    const tick = (now: number) => {
      const t = now - start,
        i = ends.findIndex((end) => end > t);
      if (i < 1) {
        set((old) => ({ ...old, angles: steps.at(-1)! }));
        select(steps.length - 2);
        run(false);
        return;
      }
      const k = (t - ends[i - 1]) / (ends[i] - ends[i - 1]);
      set((old) => ({
        ...old,
        angles: steps[i - 1].map((v, j) => v + k * (steps[i][j] - v)) as Angles,
      }));
      select(i - 1);
      frame.current = requestAnimationFrame(tick);
    };
    frame.current = requestAnimationFrame(tick);
  }
  async function save() {
    try {
      if (isTauri()) {
        if (
          !(await invoke<boolean>("save_session", { document: documentText }))
        )
          return;
      } else {
        const url = URL.createObjectURL(
          new Blob([documentText], { type: "application/json" }),
        );
        const a = document.createElement("a");
        a.href = url;
        a.download = "robot.studio.json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }
      msg("Đã lưu phiên làm việc.");
    } catch (e) {
      msg(String(e));
    }
  }
  function move(offset: number) {
    const points = [...s.points],
      next = selected + offset;
    points.splice(next, 0, points.splice(selected, 1)[0]);
    set({ ...s, points });
    select(next);
  }
  return (
    <main>
      <aside>
        <div className="brand">
          <Orbit size={32} />
          <div>
            Robot Arm<small>STUDIO</small>
          </div>
        </div>
        <div className="section-label">KHÔNG GIAN LÀM VIỆC</div>
        <button
          className="nav active"
          onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
        >
          <Box /> Mô phỏng
        </button>
        <button
          className="nav"
          onClick={() => list.current?.scrollIntoView({ behavior: "smooth" })}
        >
          <Waypoints /> Chương trình
        </button>
        <div className="section-label">PHIÊN LÀM VIỆC</div>
        <button
          className="nav"
          disabled={running}
          onClick={() => file.current?.click()}
        >
          <FolderOpen /> Mở phiên
        </button>
        <button className="nav" disabled={running} onClick={save}>
          <Save /> Lưu phiên
        </button>
        <div className="system">
          <span className="dot" /> {platform} <span>v0.3</span>
        </div>
      </aside>
      <div className="desk">
        <header className="flex items-center justify-between gap-4">
          <div>
            <p className="eyebrow">ROBOT ARM STUDIO</p>
            <h1>Bàn mô phỏng</h1>
          </div>
          <div className="online">
            <span className="dot" />
            {running ? "Đang phát" : "Sẵn sàng"}
          </div>
        </header>
        <input
          hidden
          type="file"
          ref={file}
          accept=".json"
          onChange={async (e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f)
              try {
                set(parseSession(await f.text()));
                select(0);
                msg("Đã mở phiên.");
              } catch {
                msg("Cần tệp .studio.json của giao diện này.");
              }
          }}
        />
        <div className="workgrid">
          <section className="card view">
            <div className="bar">
              <h2>
                <Box /> Khung nhìn 3D
              </h2>
              <button
                title="Đặt lại camera"
                aria-label="Đặt lại camera"
                onClick={() => reset(camera + 1)}
              >
                <Scan size={18} />
              </button>
            </div>
            <div className="canvas">
              <Scene session={s} reset={camera} />
              <span className="viewtag">PHỐI CẢNH</span>
              <div className="legend">
                <b>X</b>
                <b>Y</b>
                <b>Z</b>
              </div>
            </div>
            <div className="viewfoot">
              <MousePointer2 size={14} /> Kéo để xoay · Cuộn để thu phóng
            </div>
            <div className="readout">
              <div>
                <Activity size={16} /> Vị trí TCP
              </div>
              {tcp.map((v, i) => (
                <label key={i}>
                  {"XYZ"[i]} <strong>{v.toFixed(1)}</strong>
                  <small>mm</small>
                </label>
              ))}
            </div>
          </section>
          <section className="card controls">
            <div className="bar">
              <h2>
                <SlidersHorizontal /> Điều khiển
              </h2>
            </div>
            <fieldset disabled={running}>
              <label className="field">
                Mẫu robot
                <select
                  value={Number(s.long)}
                  onChange={(e) =>
                    set({ ...s, long: !!Number(e.target.value) })
                  }
                >
                  <option value="0">Cánh tay nhỏ</option>
                  <option value="1">Tầm với dài</option>
                </select>
              </label>
              <p className="spec">
                4 trục <span>·</span> Tầm với {limits} mm
              </p>
              {joints.map((j, i) => (
                <label className="joint" key={j.name}>
                  <div>
                    <small>J{i + 1}</small>
                    <b>{j.name}</b>
                    <output>{s.angles[i].toFixed(1)}°</output>
                  </div>
                  <input
                    type="range"
                    aria-label={j.name}
                    min={j.min}
                    max={j.max}
                    value={s.angles[i]}
                    step=".1"
                    onChange={(e) => change(i, +e.target.value)}
                  />
                  <footer>
                    <span>{j.min}°</span>
                    <span>{j.max}°</span>
                  </footer>
                </label>
              ))}
              <button
                className="outline"
                onClick={() => set({ ...s, angles: home })}
              >
                <RotateCcw size={15} /> Về tư thế gốc
              </button>
            </fieldset>
          </section>
        </div>
        <section className="card program" ref={list}>
          <div className="bar">
            <h2>
              <Layers3 /> Chương trình <small>{s.points.length} điểm</small>
            </h2>
            <div className="flex gap-2">
              <button
                disabled={running}
                onClick={() => {
                  select(s.points.length);
                  set({
                    ...s,
                    points: [
                      ...s.points,
                      {
                        name: "Điểm " + (s.points.length + 1),
                        angles: s.angles,
                      },
                    ],
                  });
                }}
              >
                <Plus /> Ghi điểm
              </button>
              <button
                className="primary"
                disabled={!s.points.length}
                onClick={running ? stop : play}
              >
                {running ? <Square /> : <Play />}
                {running ? "Dừng" : "Phát"}
              </button>
            </div>
          </div>
          {!s.points.length ? (
            <div className="empty">
              <Waypoints /> Đặt tư thế robot rồi chọn Ghi điểm để tạo đường
              chạy.
            </div>
          ) : (
            <fieldset disabled={running}>
              <div className="rows">
                {s.points.map((p, i) => (
                  <div
                    className={"row " + (i === selected ? "chosen" : "")}
                    key={i}
                  >
                    <button
                      onClick={() => {
                        select(i);
                        set({ ...s, angles: p.angles });
                      }}
                      aria-label={"Chọn " + p.name}
                    >
                      {String(i + 1).padStart(2, "0")}
                    </button>
                    <input
                      aria-label={"Tên điểm " + (i + 1)}
                      value={p.name}
                      onChange={(e) =>
                        set({
                          ...s,
                          points: s.points.map((q, j) =>
                            i === j ? { ...q, name: e.target.value } : q,
                          ),
                        })
                      }
                      onBlur={() => {
                        if (!p.name.trim())
                          set({
                            ...s,
                            points: s.points.map((q, j) =>
                              i === j ? { ...q, name: "Điểm " + (i + 1) } : q,
                            ),
                          });
                      }}
                    />
                    <code>
                      {p.angles.map((v) => v.toFixed(1) + "°").join(" / ")}
                    </code>
                  </div>
                ))}
              </div>
              <div className="tools">
                <label>
                  Tốc độ{" "}
                  <input
                    type="number"
                    min="1"
                    max="180"
                    value={s.speed}
                    onChange={(e) =>
                      set({
                        ...s,
                        speed: Math.max(1, Math.min(180, +e.target.value)),
                      })
                    }
                  />{" "}
                  °/s
                </label>
                <button
                  onClick={() =>
                    set({
                      ...s,
                      points: s.points.map((p, i) =>
                        i === selected ? { ...p, angles: s.angles } : p,
                      ),
                    })
                  }
                >
                  Cập nhật điểm
                </button>
                <button
                  aria-label="Lên"
                  disabled={!selected}
                  onClick={() => move(-1)}
                >
                  <ChevronUp />
                </button>
                <button
                  aria-label="Xuống"
                  disabled={selected >= s.points.length - 1}
                  onClick={() => move(1)}
                >
                  <ChevronDown />
                </button>
                <button
                  aria-label="Xóa điểm"
                  onClick={() => {
                    set({
                      ...s,
                      points: s.points.filter((_, i) => i !== selected),
                    });
                    select(Math.max(0, selected - 1));
                  }}
                >
                  <Trash2 />
                </button>
              </div>
            </fieldset>
          )}
        </section>
        <p role="status">{message}</p>
      </div>
    </main>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
