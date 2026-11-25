"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { getHardware, getHealth, getJobs } from "@/lib/api";
import type { HardwareResponse, Health, Job } from "@/lib/types";
import { Brand } from "./brand";
import { CameraIcon, CpuIcon, FlaskIcon, FolderIcon, HangerIcon, QueueIcon, SettingsIcon, ShirtIcon, WandIcon } from "./icons";

const primary = [
  { href: "/try-on", label: "Try On", icon: ShirtIcon, enabled: true },
  { href: "/create", label: "Create", icon: WandIcon, enabled: true },
  { href: "/studio", label: "Studio", icon: CameraIcon, enabled: true },
  { href: "/campaigns", label: "Campaigns", icon: CameraIcon, enabled: true },
  { href: "/wardrobe", label: "Wardrobe", icon: HangerIcon, enabled: true },
  { href: "/outfits", label: "Outfits", icon: HangerIcon, enabled: true },
  { href: "/accessories", label: "Accessories", icon: HangerIcon, enabled: true },
  { href: "/projects", label: "Projects", icon: FolderIcon, enabled: true },
];

const lab = [
  { href: "/lab/hardware", label: "Hardware", icon: CpuIcon },
  { href: "/lab/models", label: "Models", icon: FlaskIcon },
  { href: "/lab/plugins", label: "Plugins", icon: FlaskIcon },
  { href: "/lab/controls", label: "Controls", icon: WandIcon },
  { href: "/lab/pose", label: "Pose Studio", icon: CameraIcon },
  { href: "/lab/arena", label: "Model Arena", icon: FlaskIcon },
  { href: "/lab/batch", label: "Batch / Ecommerce", icon: QueueIcon },
  { href: "/lab/try-off", label: "Try-Off · Experimental", icon: FlaskIcon },
];

function inferDevice(hardware: HardwareResponse | null): string {
  const raw = hardware?.hardware ?? {};
  const preferred = raw.preferred_backend ?? raw.preferred_device ?? raw.backend ?? raw.device;
  if (typeof preferred === "string" && preferred) return preferred.toUpperCase();
  return "DEVICE";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [health, setHealth] = useState<Health | null>(null);
  const [hardware, setHardware] = useState<HardwareResponse | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    let active = true;
    const refresh = async () => {
      try {
        const [nextHealth, nextHardware, nextJobs] = await Promise.all([getHealth(), getHardware(), getJobs(12)]);
        if (!active) return;
        setHealth(nextHealth);
        setHardware(nextHardware);
        setJobs(nextJobs.jobs);
        setConnected(true);
      } catch {
        if (active) setConnected(false);
      }
    };
    void refresh();
    const timer = window.setInterval(refresh, 5000);
    return () => { active = false; window.clearInterval(timer); };
  }, []);

  const activeJobs = useMemo(() => jobs.filter((job) => !["completed", "failed", "cancelled"].includes(job.status)), [jobs]);
  const device = inferDevice(hardware);

  return (
    <div className="app-frame">
      <aside className="sidebar">
        <div className="sidebar-top"><Brand /></div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          <div className="nav-group">
            {primary.map((item) => {
              const Icon = item.icon;
              const selected = pathname === item.href || (pathname === "/" && item.href === "/try-on");
              return item.enabled ? (
                <Link className={`nav-item ${selected ? "selected" : ""}`} href={item.href} key={item.href}>
                  <Icon /><span>{item.label}</span>
                </Link>
              ) : (
                <div className="nav-item disabled" key={item.href} title="Scheduled for a later milestone">
                  <Icon /><span>{item.label}</span><em>Soon</em>
                </div>
              );
            })}
          </div>
          <div className="nav-divider" />
          <div className="nav-section-label">Lab</div>
          <div className="nav-group">
            {lab.map((item) => {
              const Icon = item.icon;
              const selected = pathname === item.href;
              return (
                <Link className={`nav-item ${selected ? "selected" : ""}`} href={item.href} key={item.href}>
                  <Icon /><span>{item.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>
        <div className="sidebar-footer">
          <div className="connection-card">
            <span className={`connection-dot ${connected ? "online" : "offline"}`} />
            <div><strong>{connected ? "Local API connected" : "API offline"}</strong><small>{health ? `FashionLab ${health.version}` : "Start fashionlab serve"}</small></div>
          </div>
        </div>
      </aside>
      <div className="main-column">
        <header className="topbar">
          <details className="compact-navigation"><summary>Menu</summary><nav aria-label="Compact navigation">{[...primary, ...lab].map((item) => <Link key={item.href} href={item.href} onClick={(e) => e.currentTarget.closest("details")?.removeAttribute("open")}>{item.label}</Link>)}</nav></details>
          <div className="topbar-spacer" />
          <div className="topbar-actions">
            <div className={`status-pill ${connected ? "" : "muted"}`} title="Hardware backend">
              <CpuIcon /><span>{device}</span><b>{connected ? "Ready" : "Offline"}</b>
            </div>
            <div className="queue-pill" title="Current generation queue">
              <QueueIcon /><span>Queue</span><b>{activeJobs.length}</b>
            </div>
            <button className="icon-button" type="button" aria-label="Settings" title="Settings arrives in a later milestone"><SettingsIcon /></button>
          </div>
        </header>
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
