import type { Metadata } from "next";
import { TryOnWorkspace } from "@/components/try-on-workspace";

export const metadata: Metadata = { title: "Try On" };

export default function TryOnPage() {
  return (
    <div>
      <div className="page-heading">
        <div><span className="eyebrow">Try On</span><h1>See the garment on you.</h1><p>Upload a person photo and a garment. AUTO chooses compatible settings from your hardware and installed model runtimes.</p></div>
        <span className="badge good">Local-first</span>
      </div>
      <TryOnWorkspace />
    </div>
  );
}
