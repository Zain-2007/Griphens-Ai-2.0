import { useEffect, useRef } from "react";
import { Flame } from "lucide-react";

export function EmberField() {
  const ref = useRef(null);
  useEffect(() => {
    const canvas = ref.current;
    const context = canvas.getContext("2d");
    if (!context) return;
    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    let frame, width, height, particles = [], previous = 0;
    function resize() {
      const bounds = canvas.getBoundingClientRect();
      width = bounds.width;
      height = bounds.height;
      const scale = Math.min(devicePixelRatio, 1.5);
      canvas.width = width * scale;
      canvas.height = height * scale;
      context.setTransform(scale, 0, 0, scale, 0, 0);
      particles = Array.from({ length: width < 640 ? 18 : 44 }, () => ({
        x: Math.random() * width, y: Math.random() * height, radius: Math.random() * 1.6 + .35,
        speed: 8 + Math.random() * 22, phase: Math.random() * Math.PI * 2,
      }));
    }
    function draw(now) {
      const dt = Math.min(.05, previous ? (now - previous) / 1000 : 0);
      previous = now;
      context.clearRect(0, 0, width, height);
      for (const item of particles) {
        item.y -= item.speed * dt;
        item.x += Math.sin(now * .0008 + item.phase) * dt * 13;
        if (item.y < -10) {
          item.x = Math.random() * width;
          item.y = height + 10;
        }
        const alpha = Math.max(.04, .24 + Math.sin(now * .002 + item.phase) * .15);
        context.fillStyle = `rgba(217, 69, 119, ${alpha})`;
        context.beginPath();
        context.arc(item.x, item.y, item.radius, 0, Math.PI * 2);
        context.fill();
      }
      if (!motion.matches) frame = requestAnimationFrame(draw);
    }
    function reset() {
      cancelAnimationFrame(frame);
      previous = 0;
      resize();
      draw(performance.now());
    }
    const observer = new ResizeObserver(reset);
    observer.observe(canvas);
    motion.addEventListener("change", reset);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      motion.removeEventListener("change", reset);
    };
  }, []);
  return <canvas ref={ref} className="embers" aria-hidden="true" />;
}

export function FireOrb({ small = false }) {
  return <div className={small ? "orb orb-small" : "orb"} aria-hidden="true">
    <span className="orb-surface" /><span className="orb-tongue first" /><span className="orb-tongue second" />
    <span className="orb-tongue third" /><span className="orb-mark"><Flame strokeWidth={1.4} /></span>
  </div>;
}

export function Brand({ navigate }) {
  return <a className="brand" href="/" onClick={(event) => { event.preventDefault(); navigate("/"); }}>
    <span className="brand-icon"><Flame size={19} /></span>
    <span><strong>GRIPHENS <em>AI 2.0</em></strong><small>License Sahulat</small></span>
  </a>;
}
