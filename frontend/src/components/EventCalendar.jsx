import { useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Button } from "./ui/button";

/**
 * Event intake form and surge-plan countdown/status.
 */
export function EventCalendar({ token, planner, events = [], onCreated, onSurgeSimulator }) {
  const [form, setForm] = useState({
    name: "Cricket Match",
    event_date: "2026-05-10",
    event_time: "20:00:00",
    expected_crowd: 5000,
    direction: "south",
  });

  /**
   * Submits event to backend planner.
   */
  const submit = async (e) => {
    e.preventDefault();
    const r = await fetch("/api/events", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
      body: JSON.stringify(form),
    });
    if (r.ok) onCreated?.();
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Event Calendar</CardTitle>
        <CardDescription>Pre-plan directional surge traffic before events end</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <form className="grid grid-cols-2 gap-2 text-xs" onSubmit={submit}>
          <input className="rounded border border-slate-700 bg-slate-900 px-2 py-1" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input className="rounded border border-slate-700 bg-slate-900 px-2 py-1" value={form.event_date} onChange={(e) => setForm({ ...form, event_date: e.target.value })} />
          <input className="rounded border border-slate-700 bg-slate-900 px-2 py-1" value={form.event_time} onChange={(e) => setForm({ ...form, event_time: e.target.value })} />
          <input className="rounded border border-slate-700 bg-slate-900 px-2 py-1" value={form.expected_crowd} onChange={(e) => setForm({ ...form, expected_crowd: Number(e.target.value) })} />
          <select className="rounded border border-slate-700 bg-slate-900 px-2 py-1" value={form.direction} onChange={(e) => setForm({ ...form, direction: e.target.value })}>
            <option value="north">north</option>
            <option value="south">south</option>
            <option value="east">east</option>
            <option value="west">west</option>
          </select>
          <Button className="h-8">Add event</Button>
        </form>
        <p className="text-xs text-amber-200">
          {planner?.countdown_minutes > 0 ? `Surge starts in ${planner.countdown_minutes} min` : planner?.active ? "Surge plan active" : "No surge window"}
        </p>
        <Button variant="outline" onClick={onSurgeSimulator}>
          Surge Simulator (3x)
        </Button>
        <div className="max-h-28 space-y-1 overflow-auto text-xs">
          {events.map((e) => (
            <div key={e.id} className="rounded border border-slate-800 bg-slate-900/50 p-2">
              {e.name} · {e.direction} · crowd {e.expected_crowd}
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
