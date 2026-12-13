import React from "react";
import {AbsoluteFill, Series, interpolate, spring, useCurrentFrame, useVideoConfig} from "remotion";
import {FRASE, PRODUCT_NAME, T, TEAM_NAME} from "./textos";

// ---------- estilo ----------
const C = {
  bg: "#0B1020",
  card: "#151C31",
  line: "#2A3452",
  text: "#EEF1F8",
  muted: "#8C97B3",
  accent: "#5B8CFF",
  ok: "#34D399",
  bad: "#F05252",
};
const SANS = '"Segoe UI", "Helvetica Neue", Arial, sans-serif';
const MONO = '"Cascadia Mono", Consolas, "Courier New", monospace';

// Duración de cada escena en segundos (el total sale de acá)
export const ESCENAS = {
  gancho: 8,
  problema: 15,
  modelos: 10,
  solucion: 6,
  registro: 10,
  detector: 18,
  volver: 10,
  reejecutar: 12,
  so: 12,
  sigue: 8,
  cierre: 6,
};
export const FPS = 30;
export const TOTAL_FRAMES = Object.values(ESCENAS).reduce((a, b) => a + b, 0) * FPS;

// ---------- helpers ----------
const ap = (f: number, start: number, dur = 15) =>
  interpolate(f, [start, start + dur], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});

const Fade: React.FC<{dur: number; children: React.ReactNode}> = ({dur, children}) => {
  const f = useCurrentFrame();
  const o = Math.min(ap(f, 0, 10), 1 - ap(f, dur - 10, 10));
  return <AbsoluteFill style={{backgroundColor: C.bg, opacity: o}}>{children}</AbsoluteFill>;
};

const In: React.FC<{at: number; children: React.ReactNode; style?: React.CSSProperties; rise?: number}> = ({
  at,
  children,
  style,
  rise = 30,
}) => {
  const f = useCurrentFrame();
  const p = ap(f, at, 15);
  return <div style={{opacity: p, transform: `translateY(${(1 - p) * rise}px)`, ...style}}>{children}</div>;
};

const Header: React.FC<{text: string}> = ({text}) => (
  <In at={0} style={{position: "absolute", left: 110, top: 70, fontFamily: SANS, fontSize: 68, fontWeight: 700, color: C.text}}>
    {text}
  </In>
);

const Caption: React.FC<{text: string; at: number; top?: number; color?: string}> = ({text, at, top = 920, color = C.muted}) => (
  <In
    at={at}
    style={{position: "absolute", left: 0, right: 0, top, textAlign: "center", fontFamily: SANS, fontSize: 44, color}}
  >
    {text}
  </In>
);

type NodeProps = {
  x: number;
  y: number;
  w?: number;
  h?: number;
  name: string;
  sub?: React.ReactNode;
  border?: string;
  glow?: number;
  opacity?: number;
  subSize?: number;
};
const Node: React.FC<NodeProps> = ({x, y, w = 440, h = 200, name, sub, border = C.line, glow = 0, opacity = 1, subSize = 38}) => (
  <div
    style={{
      position: "absolute",
      left: x,
      top: y,
      width: w,
      height: h,
      borderRadius: 24,
      background: C.card,
      border: `4px solid ${border}`,
      boxShadow: glow ? `0 0 ${50 * glow}px ${border}` : "none",
      opacity,
      display: "flex",
      flexDirection: "column",
      justifyContent: "center",
      alignItems: "center",
      gap: 12,
      boxSizing: "border-box",
    }}
  >
    <div style={{fontFamily: MONO, fontSize: 44, fontWeight: 700, color: C.text}}>{name}</div>
    {sub ? <div style={{fontFamily: SANS, fontSize: subSize, color: C.muted, textAlign: "center", whiteSpace: "nowrap"}}>{sub}</div> : null}
  </div>
);

// flecha horizontal; dir 1 = a la derecha, -1 = a la izquierda
const Arrow: React.FC<{x1: number; x2: number; y: number; color?: string; p?: number; dir?: 1 | -1; label?: string}> = ({
  x1,
  x2,
  y,
  color = C.line,
  p = 1,
  dir = 1,
  label,
}) => {
  const len = (x2 - x1) * p;
  const left = dir === 1 ? x1 : x2 - len;
  return (
    <>
      <div style={{position: "absolute", left, top: y - 3, width: len, height: 6, background: color, borderRadius: 3}} />
      {p > 0.95 ? (
        <div
          style={{
            position: "absolute",
            left: dir === 1 ? x2 - 4 : x1 - 18,
            top: y - 14,
            width: 0,
            height: 0,
            borderTop: "14px solid transparent",
            borderBottom: "14px solid transparent",
            ...(dir === 1 ? {borderLeft: `22px solid ${color}`} : {borderRight: `22px solid ${color}`}),
          }}
        />
      ) : null}
      {label ? (
        <div
          style={{
            position: "absolute",
            left: x1,
            width: x2 - x1,
            top: y - 52,
            textAlign: "center",
            fontFamily: MONO,
            fontSize: 28,
            color,
            opacity: p,
          }}
        >
          {label}
        </div>
      ) : null}
    </>
  );
};

const Check: React.FC<{state: "pending" | "ok" | "bad"; size?: number}> = ({state, size = 56}) => {
  const color = state === "ok" ? C.ok : state === "bad" ? C.bad : C.line;
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: size / 2,
        border: `4px solid ${color}`,
        background: state === "pending" ? "transparent" : color,
        color: C.bg,
        fontFamily: SANS,
        fontWeight: 800,
        fontSize: size * 0.6,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        boxSizing: "border-box",
        flexShrink: 0,
      }}
    >
      {state === "ok" ? "✓" : state === "bad" ? "✕" : ""}
    </div>
  );
};

// posiciones de la cadena de tres agentes
const CX = [130, 740, 1350];
const NW = 440;

// ---------- escenas ----------
const Gancho: React.FC = () => {
  const f = useCurrentFrame();
  const strike = ap(f, 120, 20);
  return (
    <Fade dur={ESCENAS.gancho * FPS}>
      <AbsoluteFill style={{alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 70}}>
        <In at={5}>
          <div
            style={{
              padding: "40px 80px",
              borderRadius: 28,
              background: C.card,
              border: `4px solid ${strike > 0.5 ? C.bad : C.line}`,
              fontFamily: SANS,
              fontSize: 64,
              color: C.text,
              position: "relative",
            }}
          >
            <span style={{color: C.muted, fontSize: 36, display: "block", marginBottom: 10}}>Dashboard</span>
            {T.gancho.tarjeta}
          </div>
        </In>
        <In at={40} style={{fontFamily: SANS, fontSize: 92, fontWeight: 700, color: C.text}}>
          {T.gancho.a}
        </In>
        <In at={110} style={{fontFamily: SANS, fontSize: 120, fontWeight: 800, color: C.bad}}>
          {T.gancho.b}
        </In>
      </AbsoluteFill>
    </Fade>
  );
};

const Problema: React.FC = () => {
  const f = useCurrentFrame();
  const A = f < 150;
  const B = f >= 150 && f < 300;
  const phaseOpacity = (s: number, e: number) => Math.min(ap(f, s, 12), 1 - ap(f, e - 12, 12));
  const agentes = T.problema.aAgentes;
  const bw = 330;
  const gap = (1920 - 220 - agentes.length * bw) / (agentes.length - 1);
  return (
    <Fade dur={ESCENAS.problema * FPS}>
      {/* A: cadena de agentes */}
      <AbsoluteFill style={{opacity: phaseOpacity(0, 150)}}>
        {A || f < 160 ? (
          <>
            <In at={0} style={{position: "absolute", left: 0, right: 0, top: 150, textAlign: "center", fontFamily: SANS, fontSize: 64, fontWeight: 700, color: C.text}}>
              {T.problema.a}
            </In>
            {agentes.map((a, i) => {
              const x = 110 + i * (bw + gap);
              const last = i === agentes.length - 1;
              const red = last && f > 80;
              return (
                <React.Fragment key={a}>
                  <div style={{opacity: ap(f, 10 + i * 10)}}>
                    <Node x={x} y={420} w={bw} h={170} name={a} border={red ? C.bad : C.line} sub={red ? "resultado mal" : undefined} />
                  </div>
                  {i < agentes.length - 1 ? <Arrow x1={x + bw + 10} x2={x + bw + gap - 10} y={505} p={ap(f, 20 + i * 10)} /> : null}
                </React.Fragment>
              );
            })}
            <In at={85} style={{position: "absolute", left: 0, right: 0, top: 720, textAlign: "center", fontFamily: SANS, fontSize: 56, color: C.bad, fontWeight: 600}}>
              {T.problema.a2}
            </In>
          </>
        ) : null}
      </AbsoluteFill>
      {/* B: herramientas actuales muestran chats */}
      <AbsoluteFill style={{opacity: phaseOpacity(150, 300)}}>
        {f >= 140 && f < 310 ? (
          <>
            <div style={{position: "absolute", left: 0, right: 0, top: 150, textAlign: "center", fontFamily: SANS, fontSize: 64, fontWeight: 700, color: C.text}}>
              {T.problema.b}
            </div>
            <div style={{position: "absolute", left: 0, right: 0, top: 280, display: "flex", justifyContent: "center", gap: 40}}>
              {T.problema.bHerramientas.map((h, i) => (
                <div
                  key={h}
                  style={{
                    opacity: ap(f, 160 + i * 8),
                    padding: "18px 40px",
                    borderRadius: 50,
                    border: `3px solid ${C.line}`,
                    fontFamily: SANS,
                    fontSize: 44,
                    color: C.text,
                  }}
                >
                  {h}
                </div>
              ))}
            </div>
            <div style={{position: "absolute", left: 560, width: 800, top: 420, display: "flex", flexDirection: "column", gap: 18}}>
              {[0, 1, 2, 3].map((i) => (
                <div
                  key={i}
                  style={{
                    opacity: ap(f, 180 + i * 8) * 0.9,
                    alignSelf: i % 2 ? "flex-end" : "flex-start",
                    width: 480 - (i % 3) * 80,
                    height: 56,
                    borderRadius: 28,
                    background: i % 2 ? "#22305A" : C.card,
                    border: `2px solid ${C.line}`,
                  }}
                />
              ))}
            </div>
            <div style={{position: "absolute", left: 0, right: 0, top: 800, textAlign: "center", fontFamily: SANS, fontSize: 56, color: C.accent, fontWeight: 600, opacity: ap(f, 215)}}>
              {T.problema.b2}
            </div>
          </>
        ) : null}
      </AbsoluteFill>
      {/* C: 100 agentes */}
      <AbsoluteFill style={{opacity: ap(f, 300, 12)}}>
        {f >= 290 ? (
          <>
            <div style={{position: "absolute", left: 360, top: 230, width: 1200, display: "grid", gridTemplateColumns: "repeat(20, 1fr)", gap: 14}}>
              {Array.from({length: 100}).map((_, i) => (
                <div key={i} style={{height: 44, borderRadius: 10, background: i === 63 && f > 360 ? C.bad : C.card, border: `2px solid ${C.line}`, opacity: ap(f, 300 + i * 0.6, 6)}} />
              ))}
            </div>
            <div style={{position: "absolute", left: 0, right: 0, top: 680, textAlign: "center", fontFamily: SANS, fontSize: 80, fontWeight: 700, color: C.text, opacity: ap(f, 340)}}>
              {T.problema.c}
            </div>
          </>
        ) : null}
      </AbsoluteFill>
    </Fade>
  );
};

const Modelos: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Fade dur={ESCENAS.modelos * FPS}>
      <In at={0} style={{position: "absolute", left: 0, right: 0, top: 130, textAlign: "center", fontFamily: SANS, fontSize: 80, fontWeight: 700, color: C.text}}>
        {T.modelos.titulo}
      </In>
      <In at={25} style={{position: "absolute", left: 0, right: 0, top: 250, textAlign: "center", fontFamily: SANS, fontSize: 48, color: C.muted}}>
        {T.modelos.sub}
      </In>
      <div style={{position: "absolute", left: 110, right: 110, top: 420, display: "flex", gap: 50}}>
        {T.modelos.causas.map((c, i) => (
          <div
            key={c}
            style={{
              flex: 1,
              opacity: ap(f, 60 + i * 30),
              transform: `translateY(${(1 - ap(f, 60 + i * 30)) * 30}px)`,
              height: 240,
              borderRadius: 24,
              background: C.card,
              border: `4px solid ${C.line}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              textAlign: "center",
              padding: 30,
              boxSizing: "border-box",
              fontFamily: SANS,
              fontSize: 52,
              fontWeight: 600,
              color: C.text,
            }}
          >
            {c}
          </div>
        ))}
      </div>
      <In at={180} style={{position: "absolute", left: 0, right: 0, top: 790, textAlign: "center", fontFamily: SANS, fontSize: 64, fontWeight: 700, color: C.accent}}>
        {T.modelos.cierre}
      </In>
    </Fade>
  );
};

const Frase: React.FC<{dur: number; extra?: React.ReactNode}> = ({dur, extra}) => (
  <Fade dur={dur}>
    <AbsoluteFill style={{alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 20}}>
      <In at={5} style={{fontFamily: SANS, fontSize: 110, fontWeight: 800, color: C.text}}>
        {FRASE.linea1}
      </In>
      <In at={25} style={{fontFamily: SANS, fontSize: 110, fontWeight: 800, color: C.accent}}>
        {FRASE.linea2}
      </In>
      {extra}
    </AbsoluteFill>
  </Fade>
);

const Registro: React.FC = () => {
  const f = useCurrentFrame();
  const recs = [
    {id: "ventas-1", padre: "null", agente: "ventas", salida: "total 300"},
    {id: "finanzas-2", padre: "ventas-1", agente: "finanzas", salida: "total 300"},
    {id: "dashboard-3", padre: "finanzas-2", agente: "dashboard", salida: "total 300"},
  ];
  return (
    <Fade dur={ESCENAS.registro * FPS}>
      <Header text={T.registro.titulo} />
      {recs.map((r, i) => {
        const at = 15 + i * 35;
        return (
          <React.Fragment key={r.id}>
            <div style={{opacity: ap(f, at)}}>
              <Node x={CX[i]} y={210} h={130} name={r.agente} />
            </div>
            {i < 2 ? <Arrow x1={CX[i] + NW + 15} x2={CX[i + 1] - 15} y={275} p={ap(f, at + 15)} /> : null}
            {/* tarjeta de registro */}
            <div
              style={{
                position: "absolute",
                left: CX[i],
                top: 420,
                width: NW,
                padding: "26px 32px",
                boxSizing: "border-box",
                borderRadius: 20,
                background: "#10172A",
                border: `3px solid ${C.accent}`,
                fontFamily: MONO,
                fontSize: 30,
                lineHeight: 1.55,
                color: C.text,
                opacity: ap(f, at + 20),
                transform: `translateY(${(1 - ap(f, at + 20)) * 40}px)`,
              }}
            >
              <div><span style={{color: C.muted}}>id:</span> {r.id}</div>
              <div style={{color: ap(f, 150) > 0 ? C.text : C.text}}>
                <span style={{color: C.muted}}>padre:</span>{" "}
                <span style={{color: f > 150 ? C.accent : C.text, fontWeight: f > 150 ? 700 : 400}}>{r.padre}</span>
              </div>
              <div><span style={{color: C.muted}}>agente:</span> {r.agente}</div>
              <div><span style={{color: C.muted}}>salida:</span> {r.salida}</div>
              <div><span style={{color: C.muted}}>hora:</span> 10:42:0{i + 1}</div>
            </div>
            {/* enlace al padre */}
            {i > 0 ? (
              <Arrow x1={CX[i - 1] + NW + 15} x2={CX[i] - 15} y={540} color={C.accent} dir={-1} p={ap(f, 160 + i * 15, 20)} label="padre" />
            ) : null}
          </React.Fragment>
        );
      })}
      <Caption text={T.registro.caption} at={110} top={820} color={C.text} />
      <Caption text={T.registro.caption2} at={175} top={900} />
    </Fade>
  );
};

const Detector: React.FC = () => {
  const f = useCurrentFrame();
  const packetX = interpolate(f, [30, 75], [560, 800], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  const st = (at: number, bad = false): "pending" | "ok" | "bad" => (f < at ? "pending" : bad ? "bad" : "ok");
  const fuenteBad = f >= 250;
  const rows: {k: string; d: React.ReactNode; s: "pending" | "ok" | "bad"}[] = [
    {k: "Contrato", d: "campos y tipos", s: st(100)},
    {k: "Invariante", d: "suma 180 + 70 + 50 = total 300", s: st(150)},
    {k: "Invariante", d: "ventas >= 0", s: st(190)},
    {
      k: "Fuente",
      d: fuenteBad ? (
        <span>
          dice <b style={{color: C.bad}}>200</b>, el agente dijo <b style={{color: C.bad}}>300</b>
        </span>
      ) : (
        "vuelve a pedir el dato por otro camino"
      ),
      s: st(250, true),
    },
  ];
  const finding: [string, string][] = [
    ["paso_id", '"ventas-1"'],
    ["afirmacion", '"total = 300"'],
    ["veredicto", '"falso"'],
    ["evidencia", '"la fuente dice total = 200"'],
    ["metodo", '"fuente"'],
    ["confianza", "0.98"],
  ];
  const gateColor = fuenteBad ? C.bad : C.accent;
  return (
    <Fade dur={ESCENAS.detector * FPS}>
      <Header text={T.detector.titulo} />
      <Node x={110} y={190} w={440} h={160} name="ventas-1" sub="norte 180 · sur 70 · centro 50" subSize={32} />
      {/* control */}
      <div
        style={{
          position: "absolute",
          left: 800,
          top: 190,
          width: 320,
          height: 160,
          borderRadius: 24,
          border: `5px dashed ${gateColor}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: SANS,
          fontSize: 48,
          fontWeight: 700,
          color: gateColor,
          boxSizing: "border-box",
        }}
      >
        {fuenteBad ? "frenado" : "control"}
      </div>
      <Node x={1370} y={190} w={440} h={160} name="finanzas-2" sub="esperando" opacity={0.55} />
      <Arrow x1={1130} x2={1360} y={270} p={fuenteBad ? 0 : ap(f, 230)} />
      {/* paquete */}
      <div
        style={{
          position: "absolute",
          left: packetX,
          top: 380,
          transform: "translateX(-50%)",
          padding: "10px 26px",
          borderRadius: 30,
          background: fuenteBad ? C.bad : C.accent,
          color: C.bg,
          fontFamily: MONO,
          fontWeight: 700,
          fontSize: 34,
          opacity: ap(f, 25, 8),
          whiteSpace: "nowrap",
        }}
      >
        total: 300
      </div>
      {/* chequeos */}
      <div style={{position: "absolute", left: 110, top: 480, width: 1000}}>
        <div style={{fontFamily: SANS, fontSize: 34, color: C.muted, marginBottom: 14, opacity: ap(f, 80)}}>{T.detector.sinLLM}</div>
        {rows.map((r, i) => (
          <div
            key={i}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 28,
              height: 92,
              opacity: ap(f, 80 + i * 8),
              borderBottom: `2px solid ${C.line}`,
            }}
          >
            <Check state={r.s} />
            <div style={{fontFamily: SANS, fontSize: 42, fontWeight: 700, width: 240, flexShrink: 0, color: r.s === "bad" ? C.bad : C.text}}>{r.k}</div>
            <div style={{fontFamily: SANS, fontSize: 36, color: C.muted, whiteSpace: "nowrap"}}>{r.d}</div>
          </div>
        ))}
      </div>
      {/* hallazgo */}
      <div
        style={{
          position: "absolute",
          left: 1140,
          top: 480,
          width: 700,
          padding: "24px 30px",
          boxSizing: "border-box",
          borderRadius: 20,
          background: "#1A1220",
          border: `3px solid ${C.bad}`,
          fontFamily: MONO,
          fontSize: 26,
          lineHeight: 1.6,
          color: C.text,
          opacity: ap(f, 300),
          transform: `translateY(${(1 - ap(f, 300)) * 40}px)`,
        }}
      >
        <div style={{fontFamily: SANS, fontSize: 32, fontWeight: 700, color: C.bad, marginBottom: 8}}>hallazgo</div>
        {finding.map(([k, v]) => (
          <div key={k} style={{whiteSpace: "nowrap"}}>
            <span style={{color: C.muted}}>{k}:</span> {v}
          </div>
        ))}
      </div>
      <Caption text={T.detector.caption} at={360} top={960} color={C.text} />
    </Fade>
  );
};

const Chain: React.FC<{
  vals: React.ReactNode[];
  borders: string[];
  glows?: number[];
  arrowColors?: string[];
  arrowP?: number[];
  arrowDir?: 1 | -1;
  y?: number;
}> = ({vals, borders, glows = [0, 0, 0], arrowColors = [C.line, C.line], arrowP = [1, 1], arrowDir = 1, y = 330}) => {
  const names = ["ventas-1", "finanzas-2", "dashboard-3"];
  return (
    <>
      {names.map((n, i) => (
        <Node key={n} x={CX[i]} y={y} w={NW} h={230} name={n} sub={vals[i]} border={borders[i]} glow={glows[i]} />
      ))}
      {[0, 1].map((i) => (
        <Arrow key={i} x1={CX[i] + NW + 15} x2={CX[i + 1] - 15} y={y + 115} color={arrowColors[i]} p={arrowP[i]} dir={arrowDir} />
      ))}
    </>
  );
};

const Volver: React.FC = () => {
  const f = useCurrentFrame();
  const p2 = ap(f, 60, 30); // dashboard -> finanzas
  const p1 = ap(f, 100, 30); // finanzas -> ventas
  const lit3 = f >= 40;
  const lit2 = f >= 90;
  const lit1 = f >= 130;
  const pulse = lit1 ? 0.6 + 0.4 * Math.sin((f - 130) / 6) : 0;
  return (
    <Fade dur={ESCENAS.volver * FPS}>
      <Header text={T.volver.titulo} />
      <Chain
        vals={["total 300", "total 300", "Récord: 300 ventas"]}
        borders={[lit1 ? C.bad : C.line, lit2 ? C.bad : C.line, lit3 ? C.bad : C.line]}
        glows={[pulse, 0, 0]}
        arrowColors={[p1 > 0 ? C.bad : C.line, p2 > 0 ? C.bad : C.line]}
        arrowP={[p1 > 0 ? p1 : 1, p2 > 0 ? p2 : 1]}
        arrowDir={-1}
      />
      <In at={20} style={{position: "absolute", left: CX[2], width: NW, top: 260, textAlign: "center", fontFamily: SANS, fontSize: 34, color: C.bad}}>
        acá se vio el error
      </In>
      {lit2 ? (
        <div style={{position: "absolute", left: CX[1], width: NW, top: 580, textAlign: "center", fontFamily: SANS, fontSize: 34, color: C.muted}}>
          ya venía así
        </div>
      ) : null}
      <In at={140} style={{position: "absolute", left: CX[0] - 40, width: NW + 80, top: 590, textAlign: "center"}}>
        <div style={{fontSize: 60, color: C.bad, lineHeight: 1}}>▲</div>
        <div style={{fontFamily: SANS, fontSize: 52, fontWeight: 800, color: C.bad}}>{T.volver.marca}</div>
      </In>
      <Caption text={T.volver.caption} at={170} top={860} color={C.text} />
    </Fade>
  );
};

const Reejecutar: React.FC = () => {
  const f = useCurrentFrame();
  const fixed1 = f >= 90;
  const fixed2 = f >= 170;
  const fixed3 = f >= 250;
  const run = (start: number, end: number) => ap(f, start, end - start);
  const Bar: React.FC<{i: number; s: number; e: number}> = ({i, s, e}) =>
    f >= s ? (
      <div style={{position: "absolute", left: CX[i] + 40, top: 600, width: NW - 80}}>
        <div style={{height: 14, borderRadius: 7, background: C.line}}>
          <div style={{width: `${run(s, e) * 100}%`, height: 14, borderRadius: 7, background: f >= e ? C.ok : C.accent}} />
        </div>
        <div style={{fontFamily: SANS, fontSize: 32, color: f >= e ? C.ok : C.accent, textAlign: "center", marginTop: 14}}>
          {f >= e ? "re-ejecutado" : "re-ejecutando"}
        </div>
      </div>
    ) : null;
  const v = (bad: string, good: string, isFixed: boolean) => (
    <span style={{color: isFixed ? C.ok : C.text, fontWeight: isFixed ? 700 : 400}}>{isFixed ? good : bad}</span>
  );
  return (
    <Fade dur={ESCENAS.reejecutar * FPS}>
      <Header text={T.reejecutar.titulo} />
      <Chain
        vals={[
          v("total 300", "total 200", fixed1),
          v("ingresos 7.500.000", "ingresos 5.000.000", fixed2),
          v("Récord: 300 ventas", "200 ventas", fixed3),
        ]}
        borders={[fixed1 ? C.ok : C.bad, fixed2 ? C.ok : C.line, fixed3 ? C.ok : C.line]}
        arrowColors={[f >= 100 ? C.ok : C.line, f >= 180 ? C.ok : C.line]}
        arrowP={[f >= 100 ? ap(f, 100, 20) : 1, f >= 180 ? ap(f, 180, 20) : 1]}
      />
      <Bar i={0} s={20} e={90} />
      <Bar i={1} s={120} e={170} />
      <Bar i={2} s={200} e={250} />
      <Caption text={T.reejecutar.caption} at={260} top={860} color={C.text} />
    </Fade>
  );
};

const SO: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Fade dur={ESCENAS.so * FPS}>
      <In at={0} style={{position: "absolute", left: 0, right: 0, top: 100, textAlign: "center", fontFamily: SANS, fontSize: 72, fontWeight: 700, color: C.text}}>
        {T.so.titulo}
      </In>
      <In at={20} style={{position: "absolute", left: 0, right: 0, top: 210, textAlign: "center", fontFamily: SANS, fontSize: 44, color: C.muted}}>
        {T.so.sub}
      </In>
      <div style={{position: "absolute", left: 160, right: 160, top: 340}}>
        <div style={{display: "flex", fontFamily: SANS, fontSize: 34, color: C.muted, marginBottom: 20, opacity: ap(f, 40)}}>
          <div style={{width: 640}}>{T.so.colIzq}</div>
          <div style={{width: 120}} />
          <div>{T.so.colDer}</div>
        </div>
        {T.so.pares.map(([a, b], i) => {
          const at = 60 + i * 45;
          return (
            <div key={a} style={{display: "flex", alignItems: "center", height: 150, opacity: ap(f, at), transform: `translateX(${(1 - ap(f, at)) * -40}px)`}}>
              <div
                style={{
                  width: 640,
                  padding: "26px 36px",
                  boxSizing: "border-box",
                  borderRadius: 20,
                  background: C.card,
                  border: `3px solid ${C.line}`,
                  fontFamily: MONO,
                  fontSize: 44,
                  color: C.text,
                }}
              >
                {a}
              </div>
              <div style={{width: 120, textAlign: "center", fontSize: 56, color: C.accent}}>→</div>
              <div style={{fontFamily: SANS, fontSize: 48, fontWeight: 600, color: C.text}}>{b}</div>
            </div>
          );
        })}
      </div>
    </Fade>
  );
};

const Sigue: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <Fade dur={ESCENAS.sigue * FPS}>
      <In at={0} style={{position: "absolute", left: 160, top: 150, fontFamily: SANS, fontSize: 80, fontWeight: 700, color: C.text}}>
        {T.sigue.titulo}
      </In>
      <div style={{position: "absolute", left: 160, right: 160, top: 340}}>
        {T.sigue.items.map((it, i) => (
          <div key={it} style={{display: "flex", alignItems: "center", gap: 36, height: 150, opacity: ap(f, 30 + i * 30)}}>
            <div style={{width: 24, height: 24, borderRadius: 12, background: C.accent, flexShrink: 0}} />
            <div style={{fontFamily: SANS, fontSize: 54, color: C.text}}>{it}</div>
          </div>
        ))}
      </div>
    </Fade>
  );
};

const Cierre: React.FC = () => {
  const f = useCurrentFrame();
  const {fps} = useVideoConfig();
  const s = spring({frame: f - 50, fps, config: {damping: 200}});
  return (
    <Frase
      dur={ESCENAS.cierre * FPS}
      extra={
        <div style={{marginTop: 70, opacity: s, display: "flex", flexDirection: "column", alignItems: "center", gap: 16}}>
          {PRODUCT_NAME ? <div style={{fontFamily: SANS, fontSize: 72, fontWeight: 800, color: C.text}}>{PRODUCT_NAME}</div> : null}
          <div style={{fontFamily: SANS, fontSize: 60, fontWeight: 600, color: C.text, letterSpacing: 2}}>{TEAM_NAME}</div>
        </div>
      }
    />
  );
};

export const Video: React.FC = () => {
  const d = (s: number) => s * FPS;
  return (
    <AbsoluteFill style={{backgroundColor: C.bg}}>
      <Series>
        <Series.Sequence durationInFrames={d(ESCENAS.gancho)}><Gancho /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.problema)}><Problema /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.modelos)}><Modelos /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.solucion)}><Frase dur={d(ESCENAS.solucion)} /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.registro)}><Registro /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.detector)}><Detector /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.volver)}><Volver /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.reejecutar)}><Reejecutar /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.so)}><SO /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.sigue)}><Sigue /></Series.Sequence>
        <Series.Sequence durationInFrames={d(ESCENAS.cierre)}><Cierre /></Series.Sequence>
      </Series>
    </AbsoluteFill>
  );
};
