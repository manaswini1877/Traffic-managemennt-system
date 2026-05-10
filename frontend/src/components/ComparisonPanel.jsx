import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Scale } from "lucide-react";
import { cn } from "../lib/utils";

/**
 * Side-by-side comparison of fixed-time vs AI adaptive control metrics.
 */
export function ComparisonPanel({ live, highlight }) {
  const c = live?.comparison || {};
  const saved = c.time_saved_sec ?? 0;

  return (
    <Card className={cn(highlight && "ring-2 ring-amber-500/50")}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Scale className="h-4 w-4 text-amber-300" />
          Control strategy comparison
        </CardTitle>
        <CardDescription>Fixed 30s phases vs adaptive AI timing</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-4">
            <p className="text-xs uppercase tracking-wide text-red-300">Fixed timing</p>
            <p className="mt-2 text-3xl font-bold text-slate-100">
              {Number(c.fixed_avg_wait_sec ?? 0).toFixed(1)}s
            </p>
            <p className="text-xs text-muted">Average estimated wait (30s per lane)</p>
            <p className="mt-3 text-xs text-red-200/90">
              Ambulance delay (assumed): {Number(c.ambulance_delay_fixed_sec ?? 0).toFixed(0)}s
            </p>
          </div>
          <div className="rounded-lg border border-emerald-700/50 bg-emerald-950/30 p-4">
            <p className="text-xs uppercase tracking-wide text-emerald-300">AI adaptive</p>
            <p className="mt-2 text-3xl font-bold text-emerald-200">
              {Number(c.ai_avg_wait_sec ?? 0).toFixed(1)}s
            </p>
            <p className="text-xs text-muted">Average estimated wait (density weighted)</p>
            <p className="mt-3 text-xs text-emerald-200/90">
              Corridor clearance target: {Number(c.ambulance_clearance_ai_sec ?? 0).toFixed(0)}s
            </p>
          </div>
        </div>
        <div className="mt-4 rounded-lg border border-emerald-600/40 bg-emerald-900/20 p-3 text-center">
          <p className="text-xs text-emerald-200/80">Time saved by AI (this tick)</p>
          <p className="text-2xl font-semibold text-emerald-300">{saved.toFixed(2)}s</p>
        </div>
      </CardContent>
    </Card>
  );
}
