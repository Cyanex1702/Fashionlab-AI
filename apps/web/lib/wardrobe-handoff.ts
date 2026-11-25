import { API_BASE } from "./api";
export async function wardrobeFile(id: string): Promise<File> {
  const response = await fetch(`${API_BASE}/wardrobe/${encodeURIComponent(id)}/image`, {cache:"no-store"});
  if (!response.ok) throw new Error("Could not load selected wardrobe garment. Return to Wardrobe and try again.");
  return new File([await response.blob()], "wardrobe-garment.png", {type:"image/png"});
}
export function selectedWardrobe(): string | null { return new URLSearchParams(window.location.search).get("wardrobe"); }
