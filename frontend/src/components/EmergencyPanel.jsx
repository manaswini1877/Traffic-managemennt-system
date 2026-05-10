import { motion } from "framer-motion";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Siren } from "lucide-react";
import { cn } from "../lib/utils";

const LANES = ["lane1", "lane2", "lane3", "lane4"];

/**
 * Simplified junction schematic with ambulance path and cross-traffic hold.
 */
export function EmergencyPanel({ live, highlight }) {
  const emerg = live?.emergency;
  const ambLane = emerg?.ambulance_lane;
  const countdown = emerg?.corridor_clear_countdown ?? 0;
  const saved = emerg?.response_time_saved_total ?? 0;
  const active = emerg?.emergency_active;

  return (
    <Card className={cn(highlight && "ring-2 ring-red-500/70")}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Siren className="h-4 w-4 text-red-400" />
          Emergency corridor
        </CardTitle>
        <CardDescription>Priority routing and cross-traffic suppression</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="relative mx-auto aspect-square max-w-sm rounded-xl border border-slate-800 bg-slate-950 p-6">
          <svg viewBox="0 0 200 200" className="h-full w-full">
            <rect x="85" y="0" width="30" height="85" fill="#1e293b" />
            <rect x="85" y="115" width="30" height="85" fill="#1e293b" />
            <rect x="0" y="85" width="85" height="30" fill="#1e293b" />
            <rect x="115" y="85" width="85" height="30" fill="#1e293b" />
            <rect x="85" y="85" width="30" height="30" fill="#0f172a" stroke="#334155" />

            {LANES.map((lane, i) => {
              const red = active && lane !== ambLane;
              const stroke = red ? "#ef4444" : "#22c55e";
              const paths = [
                "M100 10 L100 85",
                "M190 100 L115 100",
                "M100 190 L100 115",
                "M10 100 L85 100",
              ];
              return (
                <motion.path
                  key={lane}
                  d={paths[i]}
                  stroke={stroke}
                  strokeWidth={lane === ambLane && active ? 6 : 3}
                  strokeLinecap="round"
                  animate={{ opacity: red ? [1, 0.4, 1] : 1 }}
                  transition={{ duration: 1.2, repeat: red ? Infinity : 0 }}
                />
              );
            })}

            {active && ambLane && (
              <motion.path
                d={
                  {
                    lane1: "M100 190 L100 85",
                    lane2: "M190 100 L115 100",
                    lane3: "M100 10 L100 115",
                    lane4: "M10 100 L85 100",
                  }[ambLane] || "M100 190 L100 10"
                }
                stroke="#ef4444"
                strokeWidth={6}
                strokeDasharray="6 6"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.8 }}
              />
            )}
          </svg>
        </div>

        <div className="grid grid-cols-2 gap-3 text-sm">
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
            <p className="text-xs text-muted">Corridor countdown</p>
            <p className="text-xl font-semibold text-red-200">{countdown.toFixed(1)}s</p>
          </div>
          <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3">
            <p className="text-xs text-muted">Response time saved (total)</p>
            <p className="text-xl font-semibold text-emerald-300">{saved.toFixed(1)}s</p>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
