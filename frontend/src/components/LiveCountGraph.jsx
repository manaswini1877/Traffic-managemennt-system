import { useMemo } from "react";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  ReferenceLine,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Activity } from "lucide-react";
import { cn } from "../lib/utils";

const COLORS = {
  lane1: "#22c55e",
  lane2: "#38bdf8",
  lane3: "#fbbf24",
  lane4: "#a78bfa",
};

/**
 * Rolling time-series of per-lane vehicle counts with current-time marker.
 */
export function LiveCountGraph({ history, currentTimeSec, highlight }) {
  const data = useMemo(() => history, [history]);

  return (
    <Card className={cn(highlight && "ring-2 ring-sky-500/60")}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-sky-400" />
          Live vehicle density
        </CardTitle>
        <CardDescription>Counts per lane vs. time (seconds)</CardDescription>
      </CardHeader>
      <CardContent className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
            <XAxis dataKey="t" stroke="#64748b" fontSize={11} label={{ value: "s", position: "insideBottomRight", fill: "#64748b" }} />
            <YAxis stroke="#64748b" fontSize={11} allowDecimals={false} />
            <Tooltip
              contentStyle={{ background: "#0f172a", border: "1px solid #334155" }}
              labelFormatter={(v) => `t = ${v}s`}
            />
            {Object.entries(COLORS).map(([k, c]) => (
              <Line key={k} type="monotone" dataKey={k} stroke={c} dot={false} strokeWidth={2} isAnimationActive={false} />
            ))}
            {currentTimeSec != null && (
              <ReferenceLine x={currentTimeSec} stroke="#f472b6" strokeDasharray="4 4" />
            )}
          </LineChart>
        </ResponsiveContainer>
      </CardContent>
    </Card>
  );
}
