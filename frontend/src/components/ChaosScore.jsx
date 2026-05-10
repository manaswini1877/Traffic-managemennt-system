import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Gauge-like chaos score panel for unstructured traffic severity.
 */
export function ChaosScore({ score = 0, wrongWayAlert = false, stoppedVehicleAlert = false }) {
  const pct = Math.max(0, Math.min(100, score));
  const color = pct > 60 ? "bg-red-500" : pct > 30 ? "bg-yellow-500" : "bg-emerald-500";
  return (
    <Card>
      <CardHeader>
        <CardTitle>Chaos Score</CardTitle>
        <CardDescription>Unstructured traffic level (0-100)</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="h-3 w-full rounded-full bg-slate-800">
          <div className={`h-3 rounded-full ${color}`} style={{ width: `${pct}%` }} />
        </div>
        <p className="text-2xl font-semibold">{pct.toFixed(1)}</p>
        {wrongWayAlert ? (
          <p className="rounded border border-red-500/60 bg-red-950/60 p-2 text-xs text-red-200">
            Wrong-way vehicle detected
          </p>
        ) : null}
        {stoppedVehicleAlert ? (
          <p className="rounded border border-amber-500/60 bg-amber-950/40 p-2 text-xs text-amber-200">
            Vehicle stopped &gt; 30s (incident candidate)
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
