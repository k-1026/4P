"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";
import type { Scored } from "@/lib/score";

const Map = dynamic(() => import("./Map"), {
  ssr: false,
  loading: () => <div className="map-ph">지도를 불러오는 중…</div>,
});

type Props = { places: Scored[]; areas: string[]; categories: string[] };

export default function Explorer({ places, areas, categories }: Props) {
  const [kind, setKind] = useState("음식점");
  const [area, setArea] = useState("전체");
  const [category, setCategory] = useState("전체");
  const [minScore, setMinScore] = useState(60);
  const [late, setLate] = useState(false);
  const [noBreak, setNoBreak] = useState(false);
  const [selected, setSelected] = useState<number | null>(null);

  const list = useMemo(
    () =>
      places.filter(
        (p) =>
          (kind === "전체" || p.kind === kind) &&
          (area === "전체" || p.area === area) &&
          (category === "전체" || p.category === category) &&
          p.score >= minScore &&
          (!late || p.lateNight) &&
          (!noBreak || !p.hasBreak),
      ),
    [places, kind, area, category, minScore, late, noBreak],
  );

  const sel = list.find((p) => p.id === selected) ?? null;

  return (
    <div className="layout">
      <section className="panel">
        <div className="filters">
          <label>
            구분
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              {["음식점", "카페", "전체"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            지역
            <select value={area} onChange={(e) => setArea(e.target.value)}>
              {["전체", ...areas].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label>
            업종
            <select value={category} onChange={(e) => setCategory(e.target.value)}>
              {["전체", ...categories].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <label className="range">
            최소 점수 {minScore}
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
            />
          </label>
          <label className="chk">
            <input type="checkbox" checked={late} onChange={(e) => setLate(e.target.checked)} />
            늦게까지(23시 이후)
          </label>
          <label className="chk">
            <input type="checkbox" checked={noBreak} onChange={(e) => setNoBreak(e.target.checked)} />
            브레이크타임 없음
          </label>
        </div>
        <p className="count">{list.length}곳</p>
        <ul className="list">
          {list.slice(0, 100).map((p) => (
            <li key={p.id}>
              <button
                className={p.id === selected ? "card on" : "card"}
                onClick={() => setSelected(p.id)}
              >
                <span className="score">{p.score}</span>
                <span className="body">
                  <strong>{p.name}</strong>
                  <small>
                    {p.category} · {p.district} · {p.hours || "영업시간 미확인"}
                  </small>
                  <span className="tags">
                    {p.tags.map((t) => (
                      <i key={t}>{t}</i>
                    ))}
                  </span>
                </span>
              </button>
            </li>
          ))}
          {list.length === 0 && <li className="empty">조건에 맞는 곳이 없어요. 필터를 완화해 보세요.</li>}
        </ul>
      </section>

      <section className="mapwrap">
        <Map places={list} selectedId={selected} onSelect={setSelected} />
        {sel && (
          <aside className="detail">
            <button className="x" onClick={() => setSelected(null)} aria-label="닫기">
              ×
            </button>
            <h2>
              {sel.name} <span className="score">{sel.score}</span>
            </h2>
            <p>{sel.address}</p>
            <p>
              {sel.hours || "영업시간 미확인"}
              {sel.hasBreak && ` (브레이크 ${sel.breakStart}~${sel.breakEnd})`}
            </p>
            <ul className="reasons">
              {sel.reasons.map((r) => (
                <li key={r.label} className={r.delta >= 0 ? "pos" : "neg"}>
                  {r.delta > 0 ? "+" : ""}
                  {r.delta} {r.label}
                </li>
              ))}
            </ul>
            <small>기본 50점에서 위 항목을 더하고 뺀 추정값입니다. 가격은 미반영.</small>
          </aside>
        )}
      </section>
    </div>
  );
}
