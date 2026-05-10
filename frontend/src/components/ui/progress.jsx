import { cn } from "../../lib/utils";

/**
 * Horizontal progress bar (0–100).
 */
export function Progress({ value = 0, className }) {
  const v = Math.min(100, Math.max(0, value));
  return (
    <div className={cn("h-2 w-full overflow-hidden rounded-full bg-slate-800", className)}>
      <div
        className="h-full rounded-full bg-gradient-to-r from-emerald-600 to-emerald-400 transition-all duration-300"
        style={{ width: `${v}%` }}
      />
    </div>
  );
}
