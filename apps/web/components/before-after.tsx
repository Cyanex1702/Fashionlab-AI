"use client";

import { useState } from "react";

export function BeforeAfter({ before, after }: { before: string; after: string }) {
  const [position, setPosition] = useState(50);
  return (
    <div className="compare-frame">
      <img className="compare-image" src={before} alt="Original person" />
      <div className="compare-after" style={{ clipPath: `inset(0 0 0 ${position}%)` }}>
        <img className="compare-image" src={after} alt="Generated try-on" />
      </div>
      <div className="compare-divider" style={{ left: `${position}%` }}><span /></div>
      <span className="compare-tag before">Before</span>
      <span className="compare-tag after">After</span>
      <input aria-label="Before and after comparison" type="range" min="0" max="100" value={position} onChange={(event) => setPosition(Number(event.target.value))} />
    </div>
  );
}
