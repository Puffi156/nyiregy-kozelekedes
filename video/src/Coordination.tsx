// One continuous scene with a moving camera: title, network drawing itself, zoom into the
// example segment, the timeline morph, zoom out to the gain map, three numbers, logo.
// Every number comes from data.json (scripts/export_video_data.py), nothing is typed in here.
import React from 'react';
import {AbsoluteFill, Easing, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import data from './data.json';
import {BODY, C, DISPLAY, MONO} from './theme';

export const DURATION = 900;

// scene timings in frames (30 fps)
const T = {
  titleOut: [78, 100],
  netDraw: [70, 150],
  sharedDraw: [120, 195],
  zoomIn: [222, 276],
  mapOut: [300, 322],
  tlIn: [310, 338],
  sawDraw: [320, 372],
  morph: [400, 500],
  tlOut: [566, 590],
  mapBack: [578, 640],
  recolour: [600, 690],
  mapEnd: [712, 736],
  stats: [728, 820],
  statsOut: [826, 846],
  logo: [838, 900],
} as const;

const W = 1080;
const H = 1350;
const MAP_X = 40; // the 1000 x 1000 map box sits at (40, 210)
const MAP_Y = 210;
const ZOOM = 5.5;
const ex = data.example;
const st = data.stats;

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const ease = Easing.bezier(0.22, 1, 0.36, 1); // --ease-out on optifindlabs.com
const inOut = Easing.bezier(0.65, 0, 0.35, 1); // --ease-draw
const r = (f: number, [a, b]: readonly [number, number], e = ease) =>
  interpolate(f, [a, b], [0, 1], {...clamp, easing: e});
const comma = (x: number, d = 1) => x.toFixed(d).replace('.', ',');
const thousands = (x: number) => Math.round(x).toLocaleString('en-US').replace(/,/g, '\u00a0');
const hhmm = (m: number) =>
  `${String(Math.floor(Math.round(m) / 60)).padStart(2, '0')}:${String(Math.round(m) % 60).padStart(2, '0')}`;

function mixHex(a: string, b: string, t: number): string {
  const pa = [1, 3, 5].map((i) => parseInt(a.slice(i, i + 2), 16));
  const pb = [1, 3, 5].map((i) => parseInt(b.slice(i, i + 2), 16));
  return `rgb(${pa.map((v, i) => Math.round(v + (pb[i] - v) * t)).join(',')})`;
}

// ---------------------------------------------------------------- shared bits
const Grid: React.FC<{o: number}> = ({o}) => {
  const step = 54;
  const lines = [];
  for (let x = step; x < W; x += step) lines.push(<line key={`x${x}`} x1={x} x2={x} y1={0} y2={H} />);
  for (let y = step; y < H; y += step) lines.push(<line key={`y${y}`} x1={0} x2={W} y1={y} y2={y} />);
  return (
    <svg width={W} height={H} style={{position: 'absolute', opacity: o}}>
      <g stroke={C.muted} strokeOpacity={0.07} strokeWidth={1}>{lines}</g>
    </svg>
  );
};

const Label: React.FC<{children: React.ReactNode; color?: string; size?: number; style?: React.CSSProperties}> = ({
  children, color = C.muted, size = 22, style,
}) => (
  <div style={{fontFamily: MONO, fontSize: size, letterSpacing: '0.08em', textTransform: 'uppercase', color, ...style}}>
    {children}
  </div>
);

const Logo: React.FC<{size: number; draw: number}> = ({size, draw}) => {
  // wordmark with a green arc and two dots above it, after the logo on optifindlabs.com
  const arcW = size * 0.62;
  const arcH = size * 0.34;
  const dot = interpolate(draw, [0.7, 1], [0, 1], clamp);
  return (
    <div style={{position: 'relative', display: 'inline-block'}}>
      <svg width={arcW + 20} height={arcH + 16}
        style={{position: 'absolute', left: size * 1.22, top: -arcH * 0.95, overflow: 'visible'}}>
        <path d={`M10,${arcH + 6} Q${arcW / 2 + 10},${-arcH * 0.55} ${arcW + 10},${arcH + 6}`}
          fill="none" stroke={C.green} strokeWidth={size * 0.075} strokeLinecap="round"
          pathLength={1} strokeDasharray={1} strokeDashoffset={1 - draw} />
        <circle cx={10} cy={arcH + 6} r={size * 0.075 * dot} fill={C.green} />
        <circle cx={arcW + 10} cy={arcH + 6} r={size * 0.075 * dot} fill={C.green} />
      </svg>
      <span style={{fontFamily: BODY, fontWeight: 500, fontSize: size, color: C.white, letterSpacing: '-0.02em'}}>
        optifind
      </span>
    </div>
  );
};

// ---------------------------------------------------------------- map
const gainColour = (g: number | null) => {
  if (g === null) return C.slate;
  if (g >= 1) return C.green;
  if (g >= 0.25) return C.greenMid;
  if (g > -0.25) return C.slate;
  if (g > -1) return '#a8584a';
  return C.worse;
};

const midpoint = (d: string): [number, number] => {
  const pts = d.slice(1).split('L').map((p) => p.split(',').map(Number));
  return [pts.reduce((s, p) => s + p[0], 0) / pts.length, pts.reduce((s, p) => s + p[1], 0) / pts.length];
};
const FEAT_DIST = data.features.map((ft) => {
  const [mx, my] = midpoint(ft.d);
  return Math.hypot(mx - ex.x, my - ex.y);
});
const R_NET = Math.max(...data.network.map((n) => n.r)) + 1;
const R_FEAT = Math.max(...data.features.map((n) => n.r)) + 1;
const D_FEAT = Math.max(...FEAT_DIST) + 1;

// staggered reveal: items near the centre (small rr) go first
const stagger = (p: number, rr: number, max: number, spread = 0.3) =>
  interpolate(p * (1 + spread) - rr / max, [0, spread], [0, 1], {...clamp, easing: ease});

const MapLayer: React.FC<{f: number}> = ({f}) => {
  const back = f >= T.mapBack[0];
  // camera: zoom into the example, out again for the gain map
  const zt = back ? 1 - r(f, T.mapBack, inOut) : r(f, T.zoomIn, inOut);
  const drift = back ? 1 : interpolate(f, [60, 230], [0.94, 1.0], clamp);
  const zoom = (1 + (ZOOM - 1) * zt) * drift;
  const cx = 500 + (ex.x - 500) * zt;
  const cy = 500 + (ex.y - 500) * zt;

  const vis = back
    ? r(f, [T.mapBack[0], T.mapBack[0] + 18]) * (1 - r(f, T.mapEnd))
    : r(f, [60, 80]) * (1 - r(f, T.mapOut));
  if (vis <= 0) return null;

  const netP = r(f, T.netDraw, Easing.inOut(Easing.quad));
  const shP = r(f, T.sharedDraw, Easing.inOut(Easing.quad));
  const dim = back ? 0 : r(f, [T.zoomIn[0], T.zoomIn[0] + 30]);
  const rec = back ? r(f, T.recolour, Easing.linear) : 0;
  const pulse = 0.5 + 0.5 * Math.sin((f - T.zoomIn[0]) / 5);

  const feats = data.features.map((ft, i) => {
    const isEx = i === ex.feature;
    const draw = back ? 1 : stagger(shP, ft.r, R_FEAT);
    let colour = C.green;
    let op = 1;
    if (back) {
      // recolour wave spreading out from the example segment
      const k = interpolate(rec * 1.3 - FEAT_DIST[i] / D_FEAT, [0, 0.15], [0, 1], clamp);
      colour = mixHex(C.green, gainColour(ft.gain), k);
      op = ft.gain === null ? 1 - 0.65 * k : 1;
    } else if (!isEx) {
      op = 1 - 0.8 * dim;
    }
    return {ft, isEx, draw, colour, op};
  });

  return (
    <svg width={W} height={H} viewBox={`${-MAP_X} ${-MAP_Y} ${W} ${H}`} style={{position: 'absolute', opacity: vis}}>
      <defs>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation={7} />
        </filter>
      </defs>
      <g transform={`translate(500 500) scale(${zoom}) translate(${-cx} ${-cy})`}>
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          {data.network.map((n, i) => {
            const p = stagger(netP, n.r, R_NET, 0.25);
            if (p <= 0) return null;
            return (
              <path key={i} d={n.d} stroke={C.navyLine} vectorEffect="non-scaling-stroke"
                strokeWidth={1.4 + 3.2 * (n.t / data.map.tmax)} pathLength={1}
                strokeDasharray={p < 1 ? 1 : undefined} strokeDashoffset={p < 1 ? 1 - p : undefined} />
            );
          })}
        </g>
        <g fill="none" strokeLinecap="round" strokeLinejoin="round" filter="url(#glow)" opacity={0.6}>
          {feats.map(({ft, draw, colour, op}, i) =>
            draw > 0 ? (
              <path key={i} d={ft.d} stroke={colour} strokeOpacity={op} strokeWidth={10}
                vectorEffect="non-scaling-stroke" pathLength={1} strokeDasharray={draw < 1 ? 1 : undefined}
                strokeDashoffset={draw < 1 ? 1 - draw : undefined} />
            ) : null,
          )}
        </g>
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          {feats.map(({ft, isEx, draw, colour, op}, i) => {
            if (draw <= 0) return null;
            const hi = isEx && dim > 0;
            return (
              <path key={i} d={ft.d} stroke={hi ? mixHex(C.green, C.white, dim) : colour} strokeOpacity={op}
                strokeWidth={hi ? 4.5 + 4 * pulse * dim : 4.5} vectorEffect="non-scaling-stroke"
                pathLength={1} strokeDasharray={draw < 1 ? 1 : undefined}
                strokeDashoffset={draw < 1 ? 1 - draw : undefined} />
            );
          })}
        </g>
        {dim > 0 && (
          <g fill="none" strokeLinecap="round" strokeLinejoin="round" opacity={dim}>
            <path d={data.features[ex.feature].d} stroke={C.green} strokeWidth={26 + 10 * pulse}
              vectorEffect="non-scaling-stroke" filter="url(#glow)" opacity={0.8} />
            <path d={data.features[ex.feature].d} stroke={C.white} strokeWidth={9}
              vectorEffect="non-scaling-stroke" />
          </g>
        )}
      </g>
    </svg>
  );
};

// ---------------------------------------------------------------- timeline
const TL = {x0: 120, x1: 1010, base: 780, hmax: 30, hpx: 380};
const tx = (m: number) => TL.x0 + ((m - ex.w0) / (ex.w1 - ex.w0)) * (TL.x1 - TL.x0);
const ty = (wait: number) => TL.base - (wait / TL.hmax) * TL.hpx;

function sawPath(deps: number[]): string {
  const d = [...deps].sort((a, b) => a - b);
  const inside = d.filter((t) => t > ex.w0 && t < ex.w1);
  const after = d.find((t) => t >= ex.w1) ?? ex.w1;
  let s = `M${tx(ex.w0)},${TL.base}`;
  let prev = ex.w0;
  [...inside, after].forEach((n, i) => {
    const end = i < inside.length ? inside[i] : ex.w1;
    s += `L${tx(prev)},${ty(n - prev)}L${tx(end)},${ty(n - end)}`;
    prev = end;
  });
  return `${s}L${tx(ex.w1)},${TL.base}Z`;
}

const Timeline: React.FC<{f: number}> = ({f}) => {
  const {fps} = useVideoConfig();
  const vis = r(f, T.tlIn) * (1 - r(f, T.tlOut));
  if (vis <= 0) return null;
  const rise = (1 - r(f, T.tlIn)) * 60 - r(f, T.tlOut) * 40;
  const reveal = r(f, T.sawDraw, Easing.inOut(Easing.cubic));
  const p = r(f, T.morph, inOut);
  const before = ex.deps.map((d) => d.t);
  const now = ex.deps.map((d) => d.t + d.shift * p);
  // mean wait at this morph step, precomputed in Python with the analysis formula
  const mean = interpolate(p * (ex.morph.length - 1), ex.morph.map((_, i) => i), ex.morph);
  const ghost = r(f, [T.morph[0], T.morph[0] + 20]);
  const settle = spring({frame: f - T.morph[1], fps, config: {damping: 10, stiffness: 170}});
  const numIn = spring({frame: f - (T.sawDraw[0] + 25), fps, config: {damping: 200}});
  const green = r(f, [T.morph[0] + 20, T.morph[1]]);
  const ink = mixHex(C.white, C.green, green);

  return (
    <AbsoluteFill style={{opacity: vis, transform: `translateY(${rise}px)`}}>
      <div style={{position: 'absolute', left: 64, top: 150}}>
        <Label color={C.green} size={26}>{ex.from} → {ex.to}</Label>
        <Label size={26} style={{marginTop: 12}}>{hhmm(ex.w0)}-{hhmm(ex.w1)}</Label>
      </div>
      <svg width={W} height={H} style={{position: 'absolute'}}>
        <defs>
          <clipPath id="reveal">
            <rect x={0} y={0} width={TL.x0 + (TL.x1 - TL.x0 + 30) * reveal} height={H} />
          </clipPath>
          <linearGradient id="fillG" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={C.green} stopOpacity={0.55} />
            <stop offset="1" stopColor={C.green} stopOpacity={0.06} />
          </linearGradient>
          <linearGradient id="fillW" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={C.muted} stopOpacity={0.4} />
            <stop offset="1" stopColor={C.muted} stopOpacity={0.05} />
          </linearGradient>
        </defs>
        {[ex.w0, ex.w0 + 60, ex.w0 + 120, ex.w1].map((t) => (
          <g key={t} opacity={reveal}>
            <line x1={tx(t)} x2={tx(t)} y1={TL.base - TL.hpx - 10} y2={TL.base + 10} stroke={C.muted} strokeOpacity={0.12} />
            <text x={tx(t)} y={TL.base + 52} fill={C.slate} fontFamily={MONO} fontSize={22} textAnchor="middle">
              {hhmm(t)}
            </text>
          </g>
        ))}
        <g clipPath="url(#reveal)">
          {ghost > 0 && (
            <path d={sawPath(before)} fill="none" stroke={C.muted} strokeOpacity={0.4 * ghost} strokeWidth={2}
              strokeDasharray="6 6" />
          )}
          <path d={sawPath(now)} fill="url(#fillW)" stroke="none" opacity={1 - green} />
          <path d={sawPath(now)} fill="url(#fillG)" stroke="none" opacity={green} />
          <path d={sawPath(now)} fill="none" stroke={ink} strokeWidth={2.5} strokeLinejoin="round" />
          <line x1={tx(ex.w0)} x2={tx(ex.w1)} y1={ty(mean)} y2={ty(mean)} stroke={C.white} strokeWidth={2}
            strokeDasharray="10 8" opacity={0.85} />
          <line x1={TL.x0 - 10} x2={TL.x1 + 10} y1={TL.base} y2={TL.base} stroke={C.muted} strokeOpacity={0.4}
            strokeWidth={2} />
          {now.map((t, i) => {
            if (t < ex.w0 - 0.01 || t > ex.w1 + 0.01) return null;
            const moved = ex.deps[i].shift !== 0;
            const pop = spring({frame: f - T.sawDraw[0] - ((t - ex.w0) / (ex.w1 - ex.w0)) * 50, fps,
              config: {damping: 14}});
            const lift = moved ? Math.sin(Math.PI * p) * 26 : 0;
            const boing = moved && f >= T.morph[1] ? 1 + 0.35 * Math.max(0, 1 - settle) : 1;
            return (
              <g key={i}>
                {moved && p > 0 && p < 1 && (
                  <line x1={tx(before[i])} x2={tx(t)} y1={TL.base - lift} y2={TL.base - lift} stroke={C.green}
                    strokeWidth={5} strokeLinecap="round" opacity={0.55} />
                )}
                <circle cx={tx(t)} cy={TL.base - lift} r={11 * pop * boing}
                  fill={moved && p > 0 ? C.green : C.white} stroke={C.bg} strokeWidth={4} />
              </g>
            );
          })}
        </g>
      </svg>
      <div style={{position: 'absolute', left: 64, top: 920, opacity: numIn, transform: `translateY(${(1 - numIn) * 30}px)`}}>
        <div style={{display: 'flex', alignItems: 'baseline', gap: 26}}>
          <span style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 220, color: ink, letterSpacing: '-0.04em',
            fontVariantNumeric: 'tabular-nums', lineHeight: 1}}>
            {comma(mean)}
          </span>
          <span style={{fontFamily: DISPLAY, fontWeight: 600, fontSize: 64, color: C.muted}}>perc</span>
          <span style={{fontFamily: DISPLAY, fontWeight: 700, fontSize: 64, color: C.slate, opacity: ghost,
            textDecoration: 'line-through', marginLeft: 14}}>
            {comma(ex.before)}
          </span>
        </div>
        <Label size={24} style={{marginTop: 18}}>átlagos várakozás</Label>
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- title, map labels, stats, end
const Title: React.FC<{f: number}> = ({f}) => {
  const {fps} = useVideoConfig();
  const out = r(f, T.titleOut);
  if (out >= 1) return null;
  const words = ['Ugyanannyi', 'busz,', 'egyenletesebb', 'követés.'];
  const label = 'Nyíregyháza · helyi buszhálózat';
  const typed = Math.round(interpolate(f, [4, 34], [0, label.length], clamp));
  return (
    <AbsoluteFill style={{justifyContent: 'center', padding: '0 64px', opacity: 1 - out,
      transform: `translateY(${-out * 80}px)`}}>
      <Label color={C.green} size={26} style={{marginBottom: 36}}>
        {label.slice(0, typed)}
        <span style={{opacity: f % 16 < 8 ? 1 : 0}}>▍</span>
      </Label>
      <div style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 112, lineHeight: 1.0, letterSpacing: '-0.035em'}}>
        {[words.slice(0, 2), words.slice(2)].map((line, li) => (
          <div key={li} style={{overflow: 'hidden', paddingBottom: 12}}>
            {line.map((w, wi) => {
              const k = li * 2 + wi;
              const s = spring({frame: f - 14 - k * 6, fps, config: {damping: 200}});
              return (
                <span key={w} style={{display: 'inline-block', marginRight: 26, transform: `translateY(${(1 - s) * 150}px)`,
                  color: k === 3 ? C.green : C.white}}>
                  {w}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const MapLabels: React.FC<{f: number}> = ({f}) => {
  const {fps} = useVideoConfig();
  const inS = spring({frame: f - T.sharedDraw[0] - 10, fps, config: {damping: 200}});
  const out = r(f, [T.zoomIn[0] - 5, T.zoomIn[0] + 15]);
  const count = Math.round(
    interpolate(f, [T.sharedDraw[0] + 10, T.sharedDraw[1]], [0, st.shared_segments], {...clamp, easing: ease}),
  );
  const pill = spring({frame: f - (T.zoomIn[1] - 20), fps, config: {damping: 16, stiffness: 150}});
  const pillOut = r(f, T.mapOut);
  const legend = r(f, [T.recolour[0] + 40, T.recolour[1]]) * (1 - r(f, T.mapEnd));
  return (
    <>
      {f >= T.sharedDraw[0] && out < 1 && (
        <div style={{position: 'absolute', left: 64, top: 110, opacity: inS * (1 - out),
          transform: `translateY(${(1 - inS) * 24}px)`}}>
          <div style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 150, color: C.green, lineHeight: 1,
            letterSpacing: '-0.04em', fontVariantNumeric: 'tabular-nums'}}>{count}</div>
          <Label size={24} style={{marginTop: 8}}>közös szakasz</Label>
        </div>
      )}
      {f >= T.zoomIn[1] - 20 && pillOut < 1 && (
        <div style={{position: 'absolute', left: 0, right: 0, top: 880, display: 'flex', justifyContent: 'center',
          opacity: Math.min(1, pill) * (1 - pillOut), transform: `scale(${0.8 + 0.2 * pill})`}}>
          <div style={{background: C.navy, border: `1px solid ${C.navyLine}`, borderRadius: 4, padding: '16px 26px'}}>
            <Label color={C.white} size={24}>{ex.from} → {ex.to}</Label>
          </div>
        </div>
      )}
      {legend > 0 && (
        <div style={{position: 'absolute', left: 64, top: 120, opacity: legend, display: 'flex', flexDirection: 'column',
          gap: 18}}>
          {[[C.green, 'rövidebb várakozás'], [C.worse, 'hosszabb várakozás']].map(([c, t]) => (
            <div key={t} style={{display: 'flex', alignItems: 'center', gap: 18}}>
              <div style={{width: 56, height: 8, borderRadius: 4, background: c}} />
              <Label size={22}>{t}</Label>
            </div>
          ))}
        </div>
      )}
    </>
  );
};

const Stats: React.FC<{f: number}> = ({f}) => {
  const {fps} = useVideoConfig();
  const out = r(f, T.statsOut);
  if (f < T.stats[0] || out >= 1) return null;
  const items = [
    {v: st.excess_removed_pct, fmt: (x: number) => `${comma(x)}%`, k: 'kevesebb többletvárakozás'},
    {v: st.extra_buses, fmt: (x: number) => `${Math.round(x)}`, k: 'új busz'},
    {v: st.vehicle_km, fmt: (x: number) => thousands(x), k: 'km naponta, változatlan'},
  ];
  return (
    <AbsoluteFill style={{justifyContent: 'center', padding: '0 64px', gap: 64, opacity: 1 - out,
      transform: `translateY(${-out * 60}px)`}}>
      {items.map((it, i) => {
        const t0 = T.stats[0] + i * 9;
        const s = spring({frame: f - t0, fps, config: {damping: 200}});
        const n = interpolate(f, [t0, t0 + 40], [0, it.v], {...clamp, easing: ease});
        const bar = r(f, [t0 + 10, t0 + 50]);
        return (
          <div key={it.k} style={{opacity: s, transform: `translateX(${(1 - s) * -80}px)`}}>
            <div style={{fontFamily: DISPLAY, fontWeight: 800, fontSize: 170, color: C.green, lineHeight: 1,
              letterSpacing: '-0.04em', fontVariantNumeric: 'tabular-nums'}}>{it.fmt(n)}</div>
            <div style={{height: 3, width: 420 * bar, background: C.navyLine, margin: '18px 0 16px'}} />
            <Label size={24}>{it.k}</Label>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};

const End: React.FC<{f: number}> = ({f}) => {
  const {fps} = useVideoConfig();
  if (f < T.logo[0]) return null;
  const s = spring({frame: f - T.logo[0], fps, config: {damping: 200}});
  const draw = r(f, [T.logo[0] + 6, T.logo[0] + 36], inOut);
  return (
    <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center'}}>
      <div style={{opacity: s, transform: `translateY(${(1 - s) * 30}px)`}}>
        <Logo size={150} draw={draw} />
      </div>
    </AbsoluteFill>
  );
};

// ---------------------------------------------------------------- composition
export const Coordination: React.FC = () => {
  const f = useCurrentFrame();
  const corner = r(f, [20, 40]) * (1 - r(f, [T.logo[0] - 10, T.logo[0]]));
  return (
    <AbsoluteFill style={{background: `radial-gradient(120% 80% at 50% 35%, ${C.navy} 0%, ${C.bg} 70%)`}}>
      <Grid o={r(f, [0, 30])} />
      <MapLayer f={f} />
      <Title f={f} />
      <MapLabels f={f} />
      <Timeline f={f} />
      <Stats f={f} />
      <End f={f} />
      <div style={{position: 'absolute', left: 64, bottom: 48, opacity: r(f, [20, 40])}}>
        <Label size={17} color={C.slate}>Forrás: KTI GTFS (CC0), hétköznap {data.date.replace(/-/g, '.')}</Label>
      </div>
      <div style={{position: 'absolute', right: 64, bottom: 40, opacity: corner}}>
        <Logo size={40} draw={1} />
      </div>
    </AbsoluteFill>
  );
};
