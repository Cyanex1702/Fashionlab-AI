import type { Metadata } from "next";
import { PluginsWorkspace } from "@/components/plugins-workspace";
export const metadata: Metadata = { title: "Plugin SDK" };
export default function PluginsPage(){ return <PluginsWorkspace/>; }
