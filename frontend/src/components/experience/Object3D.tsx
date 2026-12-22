import { useEffect, useRef } from 'react';

type P = [number, number, number];
const TAU = Math.PI * 2;
const path = (n: number, f: (t: number) => P): P[] => Array.from({ length: n + 1 }, (_, i) => f(i / n));
/** A flat outline repeated at two depths and joined, so it reads as a solid. */
const extrude = (pts: P[], d = 0.22): P[][] => [
  pts.map(([x, y]): P => [x, y, -d]),
  pts.map(([x, y]): P => [x, y, d]),
  ...pts.filter((_, i) => i % Math.ceil(pts.length / 10) === 0).map(([x, y]): P[] => [[x, y, -d], [x, y, d]]),
];
const box = (w: number, h: number, y = 0, z = 0): P[] => [[-w, y - h, z], [w, y - h, z], [w, y + h, z], [-w, y + h, z], [-w, y - h, z]];
const ring = (r: number, f: (x: number, y: number) => P) => path(36, (t) => f(r * Math.cos(t * TAU), r * Math.sin(t * TAU)));
const shield = () => [
  ...extrude([[-0.75, -0.8, 0], [0, -1, 0], [0.75, -0.8, 0], [0.7, 0.15, 0], [0, 1, 0], [-0.7, 0.15, 0], [-0.75, -0.8, 0]]),
  [[-0.32, -0.05, 0.24], [-0.05, 0.22, 0.24], [0.38, -0.3, 0.24]] as P[],
];
const sheets = () => [-0.45, 0, 0.45].flatMap((z) => [box(0.6, 0.85, 0, z), ...[-0.4, -0.1, 0.2].map((y): P[] => [[-0.35, y, z], [0.35, y, z]])]);

const SHAPES: Record<string, () => P[][]> = {
  atom: () => [0, 1, 2].map((i) => ring(1, (x, y): P => [x, y * 0.35 * Math.cos(i * 2.1) - x * 0.3 * Math.sin(i * 2.1), y * 0.9])).concat([ring(0.18, (x, y): P => [x, y, 0]), ring(0.18, (x, y): P => [0, x, y])]),
  documents: sheets,
  records: sheets,
  timeline: () => {
    const coil = path(90, (t): P => [0.7 * Math.cos(t * TAU * 3), t * 1.9 - 0.95, 0.7 * Math.sin(t * TAU * 3)]);
    return [coil, [[0, -1, 0], [0, 1, 0]], ...coil.filter((_, i) => i % 15 === 0).map((p): P[] => [[0, p[1], 0], p])];
  },
  safety: shield,
  // Globe
  summary: () => [-0.66, -0.33, 0, 0.33, 0.66].flatMap((k) => [
    ring(Math.sqrt(1 - k * k), (x, y): P => [x, k, y]),
    ring(1, (x, y): P => [x * Math.cos(k * 2.4), y, x * Math.sin(k * 2.4)]),
  ]),
  // Heart
  healthpass: () => extrude(path(40, (t): P => {
    const a = t * TAU;
    return [Math.sin(a) ** 3 * 0.95, -(13 * Math.cos(a) - 5 * Math.cos(2 * a) - 2 * Math.cos(3 * a) - Math.cos(4 * a)) / 17, 0];
  }), 0.3),
  // Capsule
  prescriptions: () => [
    ...Array.from({ length: 8 }, (_, i) => path(40, (t): P => {
      const a = t * TAU;
      const x = 0.45 * Math.cos(a);
      const y = 0.45 * Math.sin(a) + (Math.sin(a) >= 0 ? 0.5 : -0.5);
      return [x * Math.cos((i * Math.PI) / 8), y, x * Math.sin((i * Math.PI) / 8)];
    })),
    ring(0.45, (x, y): P => [x, 0, y]),
  ],
  // Padlock
  settings: () => [
    ...extrude(box(0.65, 0.48, 0.38)),
    ...extrude(path(20, (t): P => [-0.42 * Math.cos(t * Math.PI), -0.42 - 0.45 * Math.sin(t * Math.PI), 0]), 0.1),
    ring(0.13, (x, y): P => [x, y + 0.35, 0.24]),
  ],
  // Cube inside a cube
  overview: () => [0.8, 0.4].flatMap((s) => extrude(box(s, s), s)),
  // Torus
  patients: () => Array.from({ length: 16 }, (_, i) => ring(0.3, (x, y): P => {
    const a = (i / 16) * TAU;
    return [(0.7 + x) * Math.cos(a), y, (0.7 + x) * Math.sin(a)];
  })),
  // Wave surface
  consultations: () => [-0.6, -0.3, 0, 0.3, 0.6].map((z) => path(40, (t): P => [t * 2 - 1, 0.35 * Math.sin(t * TAU * 2 + z * 3), z])),
};

export function Object3D({ kind }: { kind: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    const lines = (SHAPES[kind] ?? shield)();
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let frame = 0;
    let mx = 0;
    let my = 0;
    const move = (e: PointerEvent) => {
      mx = e.clientX / window.innerWidth - 0.5;
      my = e.clientY / window.innerHeight - 0.5;
    };

    const draw = (time: number) => {
      const w = (canvas.width = canvas.clientWidth);
      const h = (canvas.height = canvas.clientHeight);
      const ry = still ? 0.6 : time * 0.0007 + mx * 3;
      const rx = -0.25 + (still ? 0 : my * 1.2);
      const project = ([x, y, z]: P) => {
        const x1 = x * Math.cos(ry) + z * Math.sin(ry);
        const z1 = z * Math.cos(ry) - x * Math.sin(ry);
        const y1 = y * Math.cos(rx) - z1 * Math.sin(rx);
        const z2 = y * Math.sin(rx) + z1 * Math.cos(rx);
        const s = (Math.min(w, h) * 0.34 * 3.5) / (3.5 - z2);
        return [w / 2 + x1 * s, h / 2 + y1 * s, z2];
      };
      ctx.shadowColor = '#38bdf8';
      ctx.shadowBlur = 10;
      lines.forEach((line) => {
        const pts = line.map(project);
        ctx.beginPath();
        pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
        ctx.strokeStyle = 'rgba(186,230,253,.8)';
        ctx.lineWidth = 1.6;
        ctx.stroke();
        ctx.fillStyle = '#fff';
        pts.filter((_, i) => i % 6 === 0).forEach(([x, y, z]) => {
          ctx.beginPath();
          ctx.arc(x, y, 2 + z, 0, TAU);
          ctx.fill();
        });
      });
      if (!still) frame = requestAnimationFrame(draw);
    };

    window.addEventListener('pointermove', move);
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('pointermove', move);
    };
  }, [kind]);

  return <canvas ref={ref} aria-hidden="true" className="absolute inset-0 h-full w-full" />;
}
