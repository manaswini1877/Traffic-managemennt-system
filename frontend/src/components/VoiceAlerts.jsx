import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Voice alert settings and speech synthesis trigger layer.
 */
export function VoiceAlerts({ live }) {
  const [enabled, setEnabled] = useState(false);
  const [volume, setVolume] = useState(1);
  const [rate, setRate] = useState(1);
  const [toasts, setToasts] = useState([]);

  /**
   * Speaks and queues toast notification for an alert.
   */
  const announce = (text) => {
    setToasts((t) => [...t.slice(-3), text]);
    if (!enabled || !("speechSynthesis" in window)) return;
    const u = new SpeechSynthesisUtterance(text);
    u.volume = volume;
    u.rate = rate;
    window.speechSynthesis.speak(u);
  };

  useEffect(() => {
    if (!live) return;
    if (live.ambulance_detected) announce(`Emergency vehicle detected. Corridor clearing on ${live.current_green_lane || "priority lane"}`);
    if (live.manual_control_mode) announce("Manual control detected. AI system paused");
    if ((live.chaos_score || 0) > 80) announce("High traffic chaos detected. Conservative mode activated");
    if (live.event_planner?.countdown_minutes === 10) announce("Event surge expected in 10 minutes. Pre-plan activating");
    if ((live.near_miss_count || 0) > 0) announce("Safety incident detected at junction");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [live?.ambulance_detected, live?.manual_control_mode, live?.chaos_score, live?.event_planner?.countdown_minutes, live?.near_miss_count]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Voice Alerts</CardTitle>
        <CardDescription>Web Speech API critical event announcements</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2 text-xs">
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} />
          Enable alerts
        </label>
        <label className="flex items-center gap-2">
          Volume
          <input type="range" min="0" max="1" step="0.1" value={volume} onChange={(e) => setVolume(Number(e.target.value))} />
        </label>
        <label className="flex items-center gap-2">
          Speed
          <select value={rate} onChange={(e) => setRate(Number(e.target.value))} className="rounded border border-slate-700 bg-slate-900 px-2 py-1">
            <option value={0.8}>slow</option>
            <option value={1}>normal</option>
            <option value={1.2}>fast</option>
          </select>
        </label>
        <div className="space-y-1">
          {toasts.map((t, i) => (
            <div key={i} className="rounded border border-slate-800 bg-slate-900/70 p-2">
              {t}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
