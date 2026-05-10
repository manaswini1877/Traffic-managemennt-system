import { cn } from "../../lib/utils";

/**
 * Container panel matching shadcn Card semantics.
 */
export function Card({ className, ...props }) {
  return (
    <div
      className={cn(
        "rounded-xl border border-slate-800/80 bg-panel2/90 shadow-xl backdrop-blur",
        className
      )}
      {...props}
    />
  );
}

/**
 * Card header region.
 */
export function CardHeader({ className, ...props }) {
  return <div className={cn("flex flex-col gap-1 p-4 pb-2", className)} {...props} />;
}

/**
 * Card title text.
 */
export function CardTitle({ className, ...props }) {
  return <h3 className={cn("text-sm font-semibold tracking-wide text-slate-100", className)} {...props} />;
}

/**
 * Muted description under the title.
 */
export function CardDescription({ className, ...props }) {
  return <p className={cn("text-xs text-muted", className)} {...props} />;
}

/**
 * Card body padding.
 */
export function CardContent({ className, ...props }) {
  return <div className={cn("p-4 pt-2", className)} {...props} />;
}
