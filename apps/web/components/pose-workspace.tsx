"use client";
import { useEffect, useState } from "react";
import { extractPoseReference, getPosePresets } from "@/lib/api";
import type { PosePresetResponse } from "@/lib/types";

export function PoseWorkspace(){
  const [data,setData]=useState<PosePresetResponse|null>(null);
  const [selected,setSelected]=useState("standing");
  const [image,setImage]=useState<File|null>(null);
  const [extracted,setExtracted]=useState<string|null>(null);
  const [error,setError]=useState<string|null>(null);
  useEffect(()=>{void getPosePresets().then(setData).catch(()=>undefined)},[]);
  const pose=data?.presets[selected];
  async function extract(){if(!image)return; const form=new FormData(); form.append("image",image); try{setExtracted((await extractPoseReference(form)).image);setError(null)}catch(err){setError(err instanceof Error?err.message:"Pose extraction failed")}}
  return <div><div className="page-heading"><div><span className="eyebrow">LAB · MILESTONE 14</span><h1>Pose Studio</h1><p>Choose an editable pose document, upload a pose reference, or extract a DWPose skeleton when the optional runtime is installed.</p></div></div>{error&&<div className="inline-alert error"><div><strong>Pose runtime</strong><span>{error}</span></div></div>}<div className="design-grid"><div className="card"><div className="card-header"><h2>Pose library</h2></div><div className="card-body form-stack"><div className="field"><label>Preset</label><select value={selected} onChange={(e)=>setSelected(e.target.value)}>{Object.keys(data?.presets??{standing:null}).map(name=><option value={name} key={name}>{name.replaceAll("_"," ")}</option>)}</select></div><div className="field"><label>Extract pose reference</label><input type="file" accept="image/*" onChange={(e)=>setImage(e.target.files?.[0]??null)}/></div><button className="button" disabled={!image} onClick={()=>void extract()}>Extract DWPose Reference</button><p className="field-hint">Joint coordinates in preset documents are normalized and editable. Automatic extraction uses an optional local DWPose runtime.</p>{extracted&&<img className="design-preview" src={extracted} alt="Extracted pose reference"/>}</div></div><div className="card"><div className="card-header"><h2>Pose document</h2></div><div className="card-body"><pre className="code-panel">{pose?JSON.stringify(pose,null,2):"Loading pose presets…"}</pre></div></div></div></div>
}
