import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Displays officer handover mode and latest timeline entries.
 */
export function OfficerDetection({ manualMode = false, officerDetected = false, events = [] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Officer Handover</CardTitle>
        <CardDescription>Manual override detection and AI resume state</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        {manualMode ? (
          <p className="rounded border border-yellow-500/60 bg-yellow-950/50 p-2 text-sm text-yellow-200">
            TRAFFIC OFFICER DETECTED — MANUAL CONTROL MODE (flashing yellow)
          </p>
        ) : (
          <p className="rounded border border-emerald-500/60 bg-emerald-950/40 p-2 text-sm text-emerald-200">
            AI CONTROL RESUMED
          </p>
        )}
        <p className="text-xs text-muted">Officer presence: {officerDetected ? "yes" : "no"}</p>
        <div className="max-h-32 space-y-1 overflow-auto text-xs">
          {events.map((e, i) => (
            <div key={i} className="rounded border border-slate-800 bg-slate-900/50 p-2">
              {e.detected_at} → {e.handed_back_at || "active"} ({e.duration_minutes} min)
            </div>
          ))}
          {!events.length ? <p className="text-muted">No officer timeline entries yet.</p> : null}
        </div>
      </CardContent>
    </Card>
  );
}
