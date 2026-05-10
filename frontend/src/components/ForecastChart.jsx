import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { TrendingUp } from "lucide-react";
import { cn } from "../lib/utils";

/**
 * Prophet forecast with confidence bounds and capacity warning threshold.
 */
export function ForecastChart({ data, threshold, highlight }) {
  const chartData =
    data?.points?.map((p) => ({
      t: new Date(p.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      yhat: p.predicted_count,
      lo: p.lower_bound,
      hi: p.upper_bound,
    })) ?? [];

  return (
    <Card className={cn(highlight && "ring-2 ring-violet-500/60")}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <TrendingUp className="h-4 w-4 text-violet-300" />
          60-minute congestion forecast
        </CardTitle>
        <CardDescription>Prophet projection with confidence interval (lo/hi)</CardDescription>
      </CardHeader>
      <CardContent className="h-72">
        {chartData.length === 0 ? (
          <p className="text-sm text-muted">Collecting data… run a video session to populate Prophet.</p>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="t" stroke="#64748b" fontSize={10} interval={8} />
              <YAxis stroke="#64748b" fontSize={11} />
              <Tooltip
                contentStyle={{ background: "#0f172a", border: "1px solid #334155" }}
              />
              <Line type="monotone" dataKey="hi" stroke="#475569" dot={false} strokeWidth={1} strokeDasharray="4 4" isAnimationActive={false} />
              <Line type="monotone" dataKey="lo" stroke="#475569" dot={false} strokeWidth={1} strokeDasharray="4 4" isAnimationActive={false} />
              <Line type="monotone" dataKey="yhat" stroke="#a78bfa" dot={false} strokeWidth={2} isAnimationActive={false} />
              {threshold != null && (
                <ReferenceLine
                  y={threshold}
                  stroke="#f97316"
                  strokeDasharray="5 5"
                  label={{ value: "80% cap", fill: "#fb923c", fontSize: 10 }}
                />
              )}
            </LineChart>
          </ResponsiveContainer>
        )}
      </CardContent>
    </Card>
  );
}
