"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { updateWardrobeItem, addWardrobeItem, deleteWardrobeItem, duplicateWardrobeItem, getWardrobe, wardrobeAsset, wardrobeStylist } from "@/lib/api";
import type { StylingSuggestion, WardrobeItem } from "@/lib/types";

const categories = ["unknown", "top", "bottom", "dress", "one_piece", "jacket", "coat", "shoes", "bag", "accessory", "other"];

export function WardrobeWorkspace() {
  const [items, setItems] = useState<WardrobeItem[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [stylistText, setStylistText] = useState("Build me a smart casual outfit");
  const [suggestion, setSuggestion] = useState<StylingSuggestion | null>(null);

  const refresh = useCallback(async (search = query) => {
    try { setLoading(true); setError(null); setItems((await getWardrobe(search)).items); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not load wardrobe"); }
    finally { setLoading(false); }
  }, [query]);

  useEffect(() => { void refresh(""); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const selected = useMemo(() => new Set(suggestion?.item_ids ?? []), [suggestion]);

  async function perform(action: () => Promise<unknown>) {
    try { setError(null); await action(); }
    catch (e) { setError(e instanceof Error ? e.message : "Wardrobe action failed"); }
  }

  async function editItem(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await perform(async () => {
      await updateWardrobeItem(id, Object.fromEntries(data.entries()));
      await refresh(query);
    });
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    try { setError(null); await addWardrobeItem(data); form.reset(); await refresh(""); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not add garment"); }
  }

  return <div className="wardrobe-layout">
    <section className="wardrobe-main">
      <div className="page-heading"><div><span className="eyebrow">WARDROBE · MILESTONE 16</span><h1>Digital Wardrobe</h1><p>Keep garments local, searchable and ready for Try On or Create.</p></div></div>
      {error && <div className="inline-alert error"><div><strong>Wardrobe error</strong><span>{error}</span></div></div>}
      <div className="card wardrobe-toolbar">
        <div className="field"><label>Natural-language search</label><div className="inline-form"><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Show black jackets"/><button className="button" onClick={() => void refresh(query)}>Search</button></div></div>
      </div>
      {loading ? <div className="loading-panel"><div className="spinner"/></div> : items.length === 0 ? <div className="card empty-panel">No garments match this wardrobe view.</div> : <div className="wardrobe-grid">
        {items.map((item) => <article className={`card wardrobe-card ${selected.has(item.id) ? "suggested" : ""}`} key={item.id}>
          <img src={wardrobeAsset(item.thumbnail_url)} alt={item.name}/>
          <div className="wardrobe-card-body"><div className="wardrobe-title"><strong>{item.name}</strong><span className="badge">{item.category.replaceAll("_", " ")}</span></div><p>{[item.color, item.material, item.pattern].filter(Boolean).join(" · ")}</p><div className="tag-row">{item.tags.map((tag) => <span className="badge" key={tag}>{tag}</span>)}</div><div className="wardrobe-actions"><a className="button primary" href={`/try-on?wardrobe=${item.id}`}>Try On</a><a className="button" href={`/outfits?wardrobe=${item.id}`}>Create Outfit</a><a className="button" href={`/create?wardrobe=${item.id}`}>Edit Garment</a><button className="button" onClick={() => void perform(async () => { await duplicateWardrobeItem(item.id); await refresh(""); })}>Duplicate</button><button className="button danger" onClick={() => void perform(async () => { await deleteWardrobeItem(item.id); await refresh(""); })}>Remove</button></div><details><summary>Edit details</summary><form className="form-stack" onSubmit={(e) => void editItem(e,item.id)}><label>Name<input name="name" required defaultValue={item.name}/></label><label>Category<select name="category" defaultValue={item.category}>{categories.map((category) => <option key={category}>{category}</option>)}</select></label><label>Brand<input name="brand" defaultValue={item.brand}/></label><label>Notes<textarea name="notes" defaultValue={item.notes}/></label><button type="submit" className="button">Save details</button></form></details></div>
        </article>)}
      </div>}
    </section>
    <aside className="wardrobe-side">
      <form className="card" onSubmit={upload}><div className="card-header"><div><h2>Add garment</h2><p>Metadata remains editable; analysis is only an estimate.</p></div></div><div className="card-body form-stack">
        <div className="field"><label>Image</label><input name="image" type="file" accept="image/png,image/jpeg,image/webp" required/></div>
        <div className="field"><label>Name</label><input name="name" type="text" required placeholder="Cream varsity jacket"/></div>
        <div className="field"><label>Category</label><select name="category" defaultValue="unknown">{categories.map((value) => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}</select></div>
        <div className="field"><label>Brand</label><input name="brand" type="text"/></div>
        <div className="field"><label>Tags</label><input name="tags" type="text" placeholder="summer, favorite, office"/></div>
        <button className="button primary" type="submit">Add to Wardrobe</button>
      </div></form>
      <div className="card"><div className="card-header"><div><h2>AI Stylist</h2><p>Local heuristic styling suggestions — not objective fashion scores.</p></div></div><div className="card-body form-stack"><div className="field"><label>Request</label><input value={stylistText} onChange={(e) => setStylistText(e.target.value)} type="text"/></div><button className="button primary" onClick={() => void perform(async () => setSuggestion(await wardrobeStylist(stylistText)))}>Build suggestion</button>{suggestion && <div className="stylist-result"><strong>Styling suggestion</strong><p>{suggestion.rationale.join(" ")}</p><small>Color harmony estimate: {suggestion.color_harmony_estimate}</small><small>Style compatibility estimate: {suggestion.style_compatibility_estimate}</small></div>}</div></div>
    </aside>
  </div>;
}
