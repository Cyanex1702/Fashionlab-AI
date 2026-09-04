import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function IconBase({ children, ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>
      {children}
    </svg>
  );
}

export function SparkIcon(props: IconProps) { return <IconBase {...props}><path d="M12 2.8 13.7 8l5.2 1.7-5.2 1.7L12 16.6l-1.7-5.2-5.2-1.7L10.3 8 12 2.8Z"/><path d="m18.5 15 .8 2.3 2.2.7-2.2.8-.8 2.2-.7-2.2-2.3-.8 2.3-.7.7-2.3Z"/></IconBase>; }
export function ShirtIcon(props: IconProps) { return <IconBase {...props}><path d="m8.5 4 3.5 2 3.5-2 4 2.5-2 4-2-1V20h-7V9.5l-2 1-2-4 4-2.5Z"/></IconBase>; }
export function WandIcon(props: IconProps) { return <IconBase {...props}><path d="m4 20 11.5-11.5"/><path d="m14 4 1-2 1 2 2 1-2 1-1 2-1-2-2-1 2-1Z"/><path d="m18 11 .7-1.5.8 1.5 1.5.8-1.5.7-.8 1.5-.7-1.5-1.5-.7 1.5-.8Z"/></IconBase>; }
export function CameraIcon(props: IconProps) { return <IconBase {...props}><path d="M4 7.5h3l1.4-2h7.2l1.4 2h3v11H4v-11Z"/><circle cx="12" cy="13" r="3.2"/></IconBase>; }
export function HangerIcon(props: IconProps) { return <IconBase {...props}><path d="M12 7.2V5.5a2 2 0 1 1 2-2"/><path d="m12 7.2-9 6.3v2h18v-2l-9-6.3Z"/></IconBase>; }
export function FolderIcon(props: IconProps) { return <IconBase {...props}><path d="M3.5 6h6l2 2h9v11h-17V6Z"/></IconBase>; }
export function FlaskIcon(props: IconProps) { return <IconBase {...props}><path d="M9 3h6"/><path d="M10 3v5l-5.5 9.5A2.2 2.2 0 0 0 6.4 21h11.2a2.2 2.2 0 0 0 1.9-3.5L14 8V3"/><path d="M7.5 16h9"/></IconBase>; }
export function SettingsIcon(props: IconProps) { return <IconBase {...props}><circle cx="12" cy="12" r="3"/><path d="M19 12a7.2 7.2 0 0 0-.1-1.2l2-1.5-2-3.4-2.4 1a8 8 0 0 0-2-1.2L14.2 3h-4.1l-.3 2.7a8 8 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.5A7.2 7.2 0 0 0 5.3 12c0 .4 0 .8.1 1.2l-2 1.5 2 3.4 2.4-1a8 8 0 0 0 2 1.2l.3 2.7h4.1l.3-2.7a8 8 0 0 0 2-1.2l2.4 1 2-3.4-2-1.5c.1-.4.1-.8.1-1.2Z"/></IconBase>; }
export function CpuIcon(props: IconProps) { return <IconBase {...props}><rect x="6" y="6" width="12" height="12" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/></IconBase>; }
export function QueueIcon(props: IconProps) { return <IconBase {...props}><path d="M7 6h14M7 12h14M7 18h14"/><circle cx="3.5" cy="6" r=".7" fill="currentColor"/><circle cx="3.5" cy="12" r=".7" fill="currentColor"/><circle cx="3.5" cy="18" r=".7" fill="currentColor"/></IconBase>; }
export function UploadIcon(props: IconProps) { return <IconBase {...props}><path d="M12 16V4"/><path d="m8 8 4-4 4 4"/><path d="M5 14v6h14v-6"/></IconBase>; }
export function ImageIcon(props: IconProps) { return <IconBase {...props}><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="m5 18 5-5 3 3 2-2 4 4"/></IconBase>; }
export function ChevronIcon(props: IconProps) { return <IconBase {...props}><path d="m9 6 6 6-6 6"/></IconBase>; }
export function CheckIcon(props: IconProps) { return <IconBase {...props}><path d="m5 12 4 4L19 6"/></IconBase>; }
export function AlertIcon(props: IconProps) { return <IconBase {...props}><path d="M12 3 2.7 20h18.6L12 3Z"/><path d="M12 9v4M12 17h.01"/></IconBase>; }
export function CloseIcon(props: IconProps) { return <IconBase {...props}><path d="m6 6 12 12M18 6 6 18"/></IconBase>; }
export function DownloadIcon(props: IconProps) { return <IconBase {...props}><path d="M12 4v11"/><path d="m8 11 4 4 4-4"/><path d="M5 20h14"/></IconBase>; }
export function RefreshIcon(props: IconProps) { return <IconBase {...props}><path d="M20 7v5h-5"/><path d="M18.5 15A7.5 7.5 0 1 1 19 8l1 4"/></IconBase>; }
export function ArrowLeftIcon(props: IconProps) { return <IconBase {...props}><path d="m15 18-6-6 6-6"/></IconBase>; }
export function ArrowRightIcon(props: IconProps) { return <IconBase {...props}><path d="m9 18 6-6-6-6"/></IconBase>; }
export function ServerIcon(props: IconProps) { return <IconBase {...props}><rect x="4" y="4" width="16" height="6" rx="2"/><rect x="4" y="14" width="16" height="6" rx="2"/><path d="M8 7h.01M8 17h.01"/></IconBase>; }
export function MemoryIcon(props: IconProps) { return <IconBase {...props}><rect x="4" y="7" width="16" height="10" rx="2"/><path d="M7 10v4M11 10v4M15 10v4M19 10v4M8 4v3M12 4v3M16 4v3M8 17v3M12 17v3M16 17v3"/></IconBase>; }
export function DatabaseIcon(props: IconProps) { return <IconBase {...props}><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12v7c0 1.7 3.6 3 8 3s8-1.3 8-3v-7"/></IconBase>; }
export function ShieldIcon(props: IconProps) { return <IconBase {...props}><path d="M12 3 19 6v5c0 4.8-3 8.2-7 10-4-1.8-7-5.2-7-10V6l7-3Z"/><path d="m9 12 2 2 4-5"/></IconBase>; }
export function ClockIcon(props: IconProps) { return <IconBase {...props}><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></IconBase>; }
