import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Shows two-wheeler specific ratios and advance green behavior.
 */
export function TwoWheelerPanel({ ratio = {}, advanceLanes = [], advanceCountdown = 0, stats = {} }) {
  const rows = Object.entries(ratio || {});
  return (
    <Card>
      <CardHeader>
        <CardTitle>Two-Wheeler Intelligence</CardTitle>
        <CardDescription>Advance green and filtering-aware behavior</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-2 gap-2 text-xs">
          {rows.map(([lane, v]) => (
            <div key={lane} className="rounded border border-slate-800 bg-slate-900/50 p-2">
              {lane}: {(v * 100).toFixed(0)}%
            </div>
          ))}
        </div>
        <p className="text-sm text-emerald-300">
          2W Advance: {advanceLanes.length ? `${advanceCountdown.toFixed(0)}s (${advanceLanes.join(", ")})` : "inactive"}
        </p>
        <p className="text-xs text-muted">Session 2W share: {stats.two_wheeler_percentage ?? 0}%</p>
        <p className="text-xs text-muted">Advance events: {stats.two_wheeler_advance_events ?? 0}</p>
      </CardContent>
    </Card>
  );
}
