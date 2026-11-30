export const joints = [
  { name: "Đế xoay", min: -180, max: 180 },
  { name: "Vai", min: -90, max: 135 },
  { name: "Khuỷu", min: -150, max: 150 },
  { name: "Cổ tay", min: -120, max: 120 },
];
export type Angles = [number, number, number, number];
export const home: Angles = [0, 0, 0, 0];
export interface Point {
  name: string;
  angles: Angles;
}
export interface Session {
  angles: Angles;
  points: Point[];
  long: boolean;
  speed: number;
}
export const initial: Session = {
  angles: [15, 58, -68, 12],
  points: [],
  long: false,
  speed: 45,
};
export const lengths = (long: boolean) =>
  long ? [160, 320, 250, 140] : [100, 200, 150, 100];
export function coords(angles: Angles, long: boolean) {
  const [base, ...links] = lengths(long);
  const yaw = (angles[0] * Math.PI) / 180;
  let reach = 0,
    z = base,
    pitch = 0;
  links.forEach((length, i) => {
    pitch += (angles[i + 1] * Math.PI) / 180;
    reach += length * Math.cos(pitch);
    z += length * Math.sin(pitch);
  });
  return [reach * Math.cos(yaw), reach * Math.sin(yaw), z];
}
export function parseSession(text: string): Session {
  const s = JSON.parse(text);
  const valid = (a: unknown) =>
    Array.isArray(a) &&
    a.length === 4 &&
    a.every(
      (n, i) => Number.isFinite(n) && n >= joints[i].min && n <= joints[i].max,
    );
  if (
    !s ||
    s.format !== "robot-studio-workspace-1" ||
    !valid(s.angles) ||
    typeof s.long !== "boolean" ||
    !Number.isFinite(s.speed) ||
    s.speed < 1 ||
    s.speed > 180 ||
    !Array.isArray(s.points) ||
    !s.points.every(
      (p: Point) =>
        p && typeof p.name === "string" && p.name.trim() && valid(p.angles),
    )
  )
    throw Error("Tệp không đúng định dạng phiên Studio.");
  return s;
}
