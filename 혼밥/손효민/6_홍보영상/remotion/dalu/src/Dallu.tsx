import { Audio, Video } from "@remotion/media";
import { AbsoluteFill, Easing, getStaticFiles, Img, interpolate, Sequence, staticFile, useCurrentFrame } from "remotion";

// Focus points are fractions of the 720x1280 source frame.
type Focus = { x: number; y: number; s: number };

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = { ...clamp, easing: Easing.inOut(Easing.cubic) };

// Puts the focus point at screen centre without ever showing an empty edge.
const place = ({ x, y, s }: Focus): React.CSSProperties => ({
  position: "absolute",
  maxWidth: "none",
  width: 1080 * s,
  height: 1920 * s,
  left: Math.min(0, Math.max(1080 - 1080 * s, 540 - x * 1080 * s)),
  top: Math.min(0, Math.max(1920 - 1920 * s, 960 - y * 1920 * s)),
});

const Zoom = ({ still, frames, keys }: { still: string; frames: number[]; keys: Focus[] }) => {
  const frame = useCurrentFrame();
  const at = (k: keyof Focus) => interpolate(frame, frames, keys.map((f) => f[k]), ease);
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      <Img src={staticFile(`stills/${still}`)} style={place({ x: at("x"), y: at("y"), s: at("s") })} />
    </AbsoluteFill>
  );
};

const Highlight = ({ x, y, r, label }: { x: number; y: number; r: number; label?: string }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 6, 30, 38], [0, 1, 1, 0], clamp);
  const scale = interpolate(frame, [0, 10], [1.35, 1], ease);
  return (
    <AbsoluteFill style={{ opacity }}>
      <div style={{ position: "absolute", left: x - r, top: y - r, width: r * 2, height: r * 2, borderRadius: "50%", border: "7px solid #FFD76A", boxShadow: "0 0 28px #FFD76A", scale: String(scale) }} />
      {label ? (
        <div style={{ position: "absolute", left: x - 220, width: 440, top: y + r + 18, textAlign: "center", color: "#FFF7F5", fontSize: 48, fontWeight: 700, textShadow: "0 3px 12px #000" }}>{label}</div>
      ) : null}
    </AbsoluteFill>
  );
};

const Caption = ({ text, hideAfter }: { text: string; hideAfter: number }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [4, 12, hideAfter - 8, hideAfter], [0, 1, 1, 0], clamp);
  return (
    <div style={{ position: "absolute", top: 1400, left: 108, width: 864, display: "flex", justifyContent: "center", opacity }}>
      <div style={{ background: "rgba(36,9,35,0.72)", color: "#FFF7F5", borderRadius: 24, padding: "20px 38px", fontSize: 56, fontWeight: 700 }}>{text}</div>
    </div>
  );
};

// A line is heard only once its file exists in public/voice.
const Voice = ({ n }: { n: number }) =>
  getStaticFiles().some((f) => f.name === `voice/line${n}.wav`) ? (
    <Sequence from={4} layout="none">
      <Audio src={staticFile(`voice/line${n}.wav`)} />
    </Sequence>
  ) : null;

const Fade = ({ children, length, out = false }: { children: React.ReactNode; length: number; out?: boolean }) => {
  const frame = useCurrentFrame();
  const fadeIn = interpolate(frame, [0, 8], [0, 1], clamp);
  const fadeOut = out ? interpolate(frame, [length - 12, length - 1], [1, 0], clamp) : 1;
  return <AbsoluteFill style={{ opacity: fadeIn * fadeOut }}>{children}</AbsoluteFill>;
};

export const Dallu = () => (
  <AbsoluteFill style={{ backgroundColor: "#000", fontFamily: "'Malgun Gothic', sans-serif" }}>
    <Sequence name="1 골목의 아침" durationInFrames={90}>
      <Fade length={90}>
        <Zoom still="s001.png" frames={[0, 89]} keys={[{ x: 0, y: 0.57, s: 3.9 }, { x: 0, y: 0.5, s: 3.7 }]} />
      </Fade>
      <Caption text="약령시장의 아침" hideAfter={90} />
      <Voice n={1} />
    </Sequence>

    <Sequence name="2 달루 등장" from={90} durationInFrames={120}>
      <Fade length={120}>
        <Zoom still="s001.png" frames={[0, 20, 80, 119]} keys={[{ x: 0.5, y: 0.9, s: 2.3 }, { x: 0.5, y: 0.9, s: 2.3 }, { x: 0.51, y: 0.27, s: 2.3 }, { x: 0.52, y: 0.27, s: 2.5 }]} />
      </Fade>
      <Sequence from={80} layout="none">
        <Highlight x={540} y={960} r={340} />
      </Sequence>
      <Caption text="안녕, 나는 달루" hideAfter={120} />
      <Voice n={2} />
    </Sequence>

    <Sequence name="3 골목 걷기" from={210} durationInFrames={150}>
      <Video src={staticFile("scene3.mp4")} muted style={{ width: 1080, height: 1920 }} />
      <Sequence from={8} durationInFrames={40} layout="none">
        <Highlight x={610} y={360} r={230} label="부채꼴 머리깃" />
      </Sequence>
      <Sequence from={108} durationInFrames={40} layout="none">
        <Highlight x={540} y={1340} r={230} label="금빛 자수 조끼" />
      </Sequence>
      <Caption text="한방화장품을 찾아서" hideAfter={75} />
      <Voice n={3} />
    </Sequence>

    <Sequence name="4 약재 구경" from={360} durationInFrames={90}>
      <Sequence durationInFrames={42}>
        <Fade length={42}>
          <Zoom still="s001.png" frames={[0, 41]} keys={[{ x: 0, y: 0.62, s: 3.6 }, { x: 0, y: 0.6, s: 3.9 }]} />
        </Fade>
      </Sequence>
      <Sequence from={42}>
        <Zoom still="s044.png" frames={[0, 47]} keys={[{ x: 0.43, y: 0.32, s: 2.0 }, { x: 0.43, y: 0.32, s: 2.35 }]} />
      </Sequence>
      <Caption text="어떤 향기일까?" hideAfter={90} />
      <Voice n={4} />
    </Sequence>

    <Sequence name="5 발견" from={450} durationInFrames={90}>
      <Zoom still="s101.png" frames={[0, 10, 89]} keys={[{ x: 0.55, y: 0.34, s: 1.4 }, { x: 0.56, y: 0.32, s: 2.4 }, { x: 0.56, y: 0.32, s: 2.6 }]} />
      <Sequence from={10} layout="none">
        <Highlight x={540} y={960} r={420} />
      </Sequence>
      <Caption text="찾았다!" hideAfter={90} />
      <Voice n={5} />
    </Sequence>

    <Sequence name="6 마무리" from={540} durationInFrames={60}>
      <Fade length={60} out>
        <Zoom still="s120.png" frames={[0, 45]} keys={[{ x: 0.56, y: 0.35, s: 1.6 }, { x: 0.5, y: 0.5, s: 1 }]} />
        <Caption text="달루와 함께" hideAfter={70} />
      </Fade>
      <Voice n={6} />
    </Sequence>

    <div style={{ position: "absolute", top: 40, left: 40, color: "#fff", fontSize: 30, textShadow: "0 2px 8px #000", opacity: 0.85 }}>AI 생성 영상</div>
  </AbsoluteFill>
);
