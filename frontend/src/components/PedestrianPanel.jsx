import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Pedestrian awareness panel with demand and safety metrics.
 */
export function PedestrianPanel({ counts = {}, safetyScore = 100, nearMissCount = 0 }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Pedestrian Intelligence</CardTitle>
        <CardDescription>Crossing demand and near-miss monitoring</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-2 gap-2 text-xs">
          {Object.entries(counts).map(([k, v]) => (
            <div key={k} className="rounded border border-slate-800 bg-slate-900/50 p-2">
              {k}: {v}
            </div>
          ))}
        </div>
        <p className="text-sm text-emerald-300">Pedestrian safety score: {safetyScore.toFixed(1)}%</p>
        <p className="text-sm text-red-300">Near miss incidents: {nearMissCount}</p>
      </CardContent>
    </Card>
  );
}
