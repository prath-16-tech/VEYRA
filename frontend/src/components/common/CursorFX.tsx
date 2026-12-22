import { useEffect, useRef } from 'react';
import './CursorFX.css';

/** Site-wide mouse effects: a glowing blue particle trail and 3D card tilt. */
export function CursorFX() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce), (pointer: coarse)').matches) return;

    let dots: { x: number; y: number; vx: number; vy: number; life: number; hue: number }[] = [];
    let card: HTMLElement | null = null;
    let frame = 0;

    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };

    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      dots = dots.filter((d) => (d.life -= 0.02) > 0);
      dots.forEach((d, i) => {
        d.x += d.vx;
        d.y += d.vy;
        ctx.fillStyle = `hsla(${d.hue}, 95%, 58%, ${d.life * 0.7})`;
        ctx.beginPath();
        ctx.arc(d.x, d.y, 1 + d.life * 4, 0, Math.PI * 2);
        ctx.fill();
        const next = dots[i + 1];
        if (next && Math.hypot(next.x - d.x, next.y - d.y) < 80) {
          ctx.strokeStyle = `rgba(37, 130, 246, ${d.life * 0.35})`;
          ctx.beginPath();
          ctx.moveTo(d.x, d.y);
          ctx.lineTo(next.x, next.y);
          ctx.stroke();
        }
      });
      frame = dots.length ? requestAnimationFrame(draw) : 0;
    };

    const reset = () => {
      if (card) card.style.transform = '';
      card = null;
    };

    const move = (e: PointerEvent) => {
      dots.push({ x: e.clientX, y: e.clientY, vx: Math.random() - 0.5, vy: Math.random() - 0.5, life: 1, hue: 195 + Math.random() * 30 });
      if (dots.length > 70) dots.shift();
      if (!frame) frame = requestAnimationFrame(draw);

      const found = (e.target as Element).closest<HTMLElement>('.rounded-2xl:not(button, a, input)');
      // Large panels and forms stay flat so they remain easy to use.
      const next = found && found.offsetWidth < 620 && found.offsetHeight < 420 ? found : null;
      if (next !== card) reset();
      if (!next) return;
      card = next;
      const box = next.getBoundingClientRect();
      const x = (e.clientX - box.left) / box.width - 0.5;
      const y = (e.clientY - box.top) / box.height - 0.5;
      next.style.transform = `perspective(800px) rotateX(${-y * 7}deg) rotateY(${x * 7}deg) translateY(-3px)`;
    };

    resize();
    window.addEventListener('resize', resize);
    window.addEventListener('pointermove', move);
    return () => {
      cancelAnimationFrame(frame);
      reset();
      window.removeEventListener('resize', resize);
      window.removeEventListener('pointermove', move);
    };
  }, []);

  return <canvas ref={ref} className="veyra-cursor" aria-hidden="true" />;
}
