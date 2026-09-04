import type { Metadata } from "next";
import { CampaignWorkspace } from "@/components/campaign-workspace";
export const metadata: Metadata = { title: "Campaign Generator" };
export default function CampaignPage(){ return <CampaignWorkspace/>; }
