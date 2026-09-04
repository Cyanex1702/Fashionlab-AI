import { SparkIcon } from "./icons";

export function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="brand">
      <span className="brand-mark"><SparkIcon /></span>
      {!compact && (
        <span className="brand-copy">
          <strong>FashionLab</strong>
          <small>Open AI Fashion Studio</small>
        </span>
      )}
    </div>
  );
}
