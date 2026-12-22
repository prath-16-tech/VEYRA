import { useEffect, useRef } from 'react';

/** Rotating 3D DNA helix drawn on a 2D canvas, with no extra dependencies. */
export function Helix3D() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let frame = 0;

    const draw = (time: number) => {
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      const ratio = window.devicePixelRatio || 1;
      if (canvas.width !== Math.round(w * ratio) || canvas.height !== Math.round(h * ratio)) {
        canvas.width = Math.round(w * ratio);
        canvas.height = Math.round(h * ratio);
      }
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      ctx.clearRect(0, 0, w, h);

      const count = 22;
      const radius = Math.min(w * 0.17, 70);
      const spheres: { x: number; y: number; z: number; color: string }[] = [];
      for (let i = 0; i < count; i++) {
        const angle = i * 0.55 + time * 0.0009;
        const y = h * 0.07 + (i / (count - 1)) * h * 0.86;
        const pair = [0, Math.PI].map((offset, strand) => ({
          x: w / 2 + Math.cos(angle + offset) * radius,
          y,
          z: Math.sin(angle + offset),
          color: strand ? '#38bdf8' : '#1d4ed8',
        }));
        ctx.beginPath();
        ctx.moveTo(pair[0].x, y);
        ctx.lineTo(pair[1].x, y);
        ctx.strokeStyle = 'rgba(37,99,235,.22)';
        ctx.lineWidth = 2;
        ctx.stroke();
        spheres.push(...pair);
      }

      // Far spheres first, so near ones overlap them.
      spheres.sort((a, b) => a.z - b.z).forEach(({ x, y, z, color }) => {
        const size = 6 + z * 2.8;
        const fill = ctx.createRadialGradient(x - size / 3, y - size / 3, 1, x, y, size);
        fill.addColorStop(0, '#ffffff');
        fill.addColorStop(1, color);
        ctx.globalAlpha = 0.7 + z * 0.3;
        ctx.fillStyle = fill;
        ctx.beginPath();
        ctx.arc(x, y, size, 0, Math.PI * 2);
        ctx.fill();
      });
      ctx.globalAlpha = 1;
      if (!still) frame = requestAnimationFrame(draw);
    };

    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, []);

  return <canvas ref={ref} className="veyra-helix" aria-hidden="true" />;
}
