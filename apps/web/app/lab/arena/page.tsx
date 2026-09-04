import type { Metadata } from "next";
import { ArenaWorkspace } from "@/components/arena-workspace";

export const metadata: Metadata = { title: "Model Arena" };

export default function ArenaPage() {
  return <div><div className="page-heading"><div><span className="eyebrow">Lab · Model Arena</span><h1>Compare models on the same job.</h1><p>Run the same person and garment through multiple providers, inspect timing/VRAM and assistive quality signals, then rank results blind before revealing the model names.</p></div><span className="badge">Milestone 19</span></div><ArenaWorkspace /></div>;
}
