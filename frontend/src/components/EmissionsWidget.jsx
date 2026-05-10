import { AreaChart, Area, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";

/**
 * Real-time emissions and fuel savings panel.
 */
export function EmissionsWidget({ emissions = {} }) {
  const history = (emissions.history || []).map((x, i) => ({ t: i, ...x }));
  return (
    <Card>
      <CardHeader>
        <CardTitle>Fuel & Emissions</CardTitle>
        <CardDescription>AI vs fixed cumulative CO2 footprint</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="rounded border border-slate-800 bg-slate-900/50 p-2">CO2 saved: {emissions.co2_saved_kg ?? 0} kg</div>
          <div className="rounded border border-slate-800 bg-slate-900/50 p-2">Fuel saved: {emissions.fuel_saved_liters ?? 0} L</div>
          <div className="rounded border border-slate-800 bg-slate-900/50 p-2">Trees eqv: {emissions.trees_equivalent ?? 0}</div>
          <div className="rounded border border-slate-800 bg-slate-900/50 p-2">Money saved: Rs {emissions.money_saved ?? 0}</div>
        </div>
        <div className="h-44">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={history}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="t" stroke="#64748b" fontSize={10} />
              <YAxis stroke="#64748b" fontSize={10} />
              <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
              <Area type="monotone" dataKey="fixed_co2" stroke="#f87171" fillOpacity={0} />
              <Area type="monotone" dataKey="ai_co2" stroke="#34d399" fillOpacity={0} />
              <Area type="monotone" dataKey="saved_co2" stroke="#22c55e" fill="rgba(34,197,94,0.2)" />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}
