"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ImageIcon, UploadIcon } from "./icons";

type Props = {
  label: string;
  title: string;
  hint: string;
  value: File | null;
  onChange: (file: File | null) => void;
};

export function UploadDropzone({ label, title, hint, value, onChange }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    if (!value) { setPreview(null); return; }
    const url = URL.createObjectURL(value);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [value]);

  const accept = useCallback((files: FileList | null) => {
    const file = files?.[0] ?? null;
    if (file && !file.type.startsWith("image/")) return;
    onChange(file);
  }, [onChange]);

  return (
    <div className="upload-block">
      <div className="upload-label"><span>{label}</span>{value && <button type="button" onClick={() => onChange(null)}>Remove</button>}</div>
      <button
        className={`dropzone ${dragging ? "dragging" : ""} ${preview ? "has-image" : ""}`}
        type="button"
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => { event.preventDefault(); setDragging(false); accept(event.dataTransfer.files); }}
      >
        {preview ? (
          <img src={preview} alt={`${label} preview`} />
        ) : (
          <div className="dropzone-empty">
            <span className="dropzone-icon"><ImageIcon /></span>
            <strong>{title}</strong>
            <small>{hint}</small>
            <span className="dropzone-cta"><UploadIcon /> Browse files</span>
          </div>
        )}
      </button>
      <input ref={inputRef} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(event) => accept(event.target.files)} />
    </div>
  );
}
