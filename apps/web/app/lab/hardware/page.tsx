import type { Metadata } from "next";
import { HardwareDashboard } from "@/components/hardware-dashboard";
export const metadata: Metadata = { title: "Hardware" };
export default function HardwarePage() { return <div><div className="page-heading"><div><span className="eyebrow">Lab · Hardware</span><h1>Your local runtime, understood.</h1><p>See what FashionLab can actually use—not just what hardware is physically present—and the baseline AUTO settings derived from it.</p></div></div><HardwareDashboard /></div>; }
