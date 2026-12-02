// 실제 앱 화면(capture/capture.mjs 로 찍은 그림)을 이어 붙여 앱을 쓰는 모습처럼 보여 준다.
// 가게·일기·추천 결과는 지어낸 예시 (capture.mjs 설명 참고)
import React from "react";
import { Easing, Img, interpolate, staticFile, useCurrentFrame } from "remotion";
import shotsJson from "../public/app/shots.json";

type Shot = { f?: string; seq?: string[]; tap?: number[]; ops?: [string, ...number[]][]; picks?: number[][] };
export const SH = shotsJson as unknown as Record<string, Shot>;

const BRAND = "#f4601a";
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const io = (t: number) => Easing.inOut(Easing.cubic)(Math.min(1, Math.max(0, t)));

// 폰 틀 (영상 px). 안쪽 760x1180 = 앱 390x605 화면을 K배
export const PHONE = { left: 150, top: 100, w: 780, h: 1200, border: 10 };
const IW = PHONE.w - PHONE.border * 2;
export const K = IW / 390;
const IH = Math.round(605 * K);

export type Step = { at: number; shot: string; dur?: number };

const srcAt = (s: Step, f: number) => {
  const m = SH[s.shot];
  if (!m) throw new Error("없는 화면: " + s.shot);
  if (m.seq) return m.seq[Math.round(io((f - s.at) / (s.dur ?? 16)) * (m.seq.length - 1))];
  return m.f!;
};

// 손가락으로 누르는 표시 (x, y: 앱 CSS px)
const Tap: React.FC<{ x: number; y: number; at: number }> = ({ x, y, at }) => {
  const frame = useCurrentFrame();
  if (frame < at - 12 || frame > at + 12) return null;
  const move = interpolate(frame, [at - 12, at - 2], [50, 0], { ...clamp, easing: Easing.out(Easing.cubic) });
  const o = interpolate(frame, [at - 12, at - 8, at + 6, at + 12], [0, 1, 1, 0], clamp);
  const ring = interpolate(frame, [at, at + 10], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", left: x * K, top: y * K, zIndex: 30, pointerEvents: "none" }}>
      <div style={{ position: "absolute", left: -30, top: -30, width: 60, height: 60, borderRadius: 30, border: `5px solid ${BRAND}`, background: "rgba(244,96,26,.15)", opacity: frame >= at ? 1 - ring : 0, transform: `scale(${1 + ring * 1.3})` }} />
      <div style={{ position: "absolute", left: -8, top: -6, fontSize: 64, opacity: o, transform: `translate(${move}px, ${move}px)`, filter: "drop-shadow(0 4px 6px rgba(0,0,0,.3))" }}>👆</div>
    </div>
  );
};

// 강조 테두리 (rect: [cx, cy, left, top, w, h] 앱 CSS px)
export const Glow: React.FC<{ rect: number[]; from: number; to?: number; pad?: number }> = ({ rect, from, to = 1e9, pad = 6 }) => {
  const frame = useCurrentFrame();
  const p = interpolate(frame, [from, from + 6, to - 4, to], [0, 1, 1, 0], clamp);
  if (p <= 0) return null;
  const [, , l, t, w, h] = rect;
  const s = 0.92 + 0.08 * Math.min(1, interpolate(frame, [from, from + 8], [0, 1], clamp));
  return (
    <div style={{ position: "absolute", left: (l - pad) * K, top: (t - pad) * K, width: (w + pad * 2) * K, height: (h + pad * 2) * K, borderRadius: 26, border: `6px solid ${BRAND}`, boxShadow: "0 0 0 8px rgba(244,96,26,.18), 0 10px 30px rgba(244,96,26,.25)", opacity: p, transform: `scale(${s})`, zIndex: 25 }} />
  );
};

// 화면들을 시간 순서대로. 한 화면에 tap 이 있으면 다음 화면으로 넘어가기 직전에 누른다
export const Flow: React.FC<{ steps: Step[]; children?: React.ReactNode }> = ({ steps, children }) => {
  const frame = useCurrentFrame();
  const inn = interpolate(frame, [0, 12], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  let i = 0;
  steps.forEach((s, j) => { if (frame >= s.at) i = j; });
  const cur = srcAt(steps[i], frame);
  const prev = i > 0 ? srcAt(steps[i - 1], steps[i].at) : null;
  const fade = interpolate(frame, [steps[i].at, steps[i].at + 3], [0, 1], clamp);
  const img = (src: string, o: number) => <Img key={src + o} src={staticFile(src)} style={{ position: "absolute", left: 0, top: 0, width: IW, height: IH, opacity: o }} />;
  return (
    <div style={{ position: "absolute", left: PHONE.left, top: PHONE.top, width: PHONE.w, height: PHONE.h, borderRadius: 54, background: "#fffdf9", border: `${PHONE.border}px solid #211912`, overflow: "hidden", boxShadow: "0 30px 80px rgba(120,60,20,0.25)", opacity: inn, transform: `translateY(${(1 - inn) * 60}px)` }}>
      {prev && fade < 1 ? img(prev, 1) : null}
      {img(cur, prev ? fade : 1)}
      {steps.map((s, j) => {
        const t = SH[s.shot].tap;
        return t && steps[j + 1] ? <Tap key={s.shot + j} x={t[0]} y={t[1]} at={steps[j + 1].at - 1} /> : null;
      })}
      {children}
    </div>
  );
};

// 같은 간격으로 화면을 늘어놓기: names 를 from~to 사이에
export const spread = (names: string[], from: number, to: number): Step[] =>
  names.map((shot, i) => ({ at: Math.round(from + ((to - from) * i) / names.length), shot }));
