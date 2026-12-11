import { memo, useState } from "react";
import { Flame } from "lucide-react";

function makeEmber() {
  const duration = 6 + Math.random() * 10;
  return {
    style: {
      "--x": `${Math.random() * 100}%`,
      "--size": `${(1 + Math.random() * 2.5).toFixed(2)}px`,
      "--duration": `${duration.toFixed(2)}s`,
      "--delay": `${(-Math.random() * duration).toFixed(2)}s`,
      "--drift": `${(Math.random() * 100 - 50).toFixed(1)}px`,
      "--rise": `${(54 + Math.random() * 43).toFixed(1)}`,
    },
    spark: Math.random() < .22,
  };
}

export const FireEffects = memo(function FireEffects({ subtle = false }) {
  const [particles] = useState(() => Array.from({ length: subtle ? 20 : 36 }, makeEmber));
  return <div className={subtle ? "fire-effects fire-effects-subtle" : "fire-effects"} aria-hidden="true">
    {particles.map(({ style, spark }, index) => <span key={index} style={style}
      className={spark ? "ember ember-spark" : "ember"} />)}
  </div>;
});

export function CrimsonAurora({ small = false }) {
  return <div className={small ? "aurora aurora-small" : "aurora"} aria-hidden="true">
    <span className="aurora-light" />
    <span className="aurora-wave aurora-wave-one" />
    <span className="aurora-wave aurora-wave-two" />
    <span className="aurora-wave aurora-wave-three" />
  </div>;
}

export function Brand({ navigate }) {
  return <a className="brand" href="/" onClick={(event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate("/");
  }}>
    <span className="brand-icon"><Flame size={19} /></span>
    <span><strong>GRIPHENS <em>AI 2.0</em></strong><small>License Sahulat</small></span>
  </a>;
}
