import { motion, AnimatePresence } from "framer-motion";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { TrafficCone } from "lucide-react";
import { cn } from "../lib/utils";

const LANES = ["lane1", "lane2", "lane3", "lane4"];

/**
 * Four-lane signal state with countdown and emergency banner.
 */
export function SignalPanel({ live, highlight }) {
  const greenLane = live?.current_green_lane;
  const remain = live?.signal_seconds_remaining ?? 0;
  const timings = live?.signal_timings || {};
  const emerg = live?.emergency_active;

  return (
    <Card
      className={cn(
        "relative overflow-hidden",
        highlight && "ring-2 ring-emerald-500/70"
      )}
    >
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <TrafficCone className="h-4 w-4 text-amber-400" />
          Adaptive signals
        </CardTitle>
        <CardDescription>AI-weighted green splits with emergency override</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <AnimatePresence>
          {emerg && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className="rounded-lg border border-red-500/60 bg-red-950/80 px-3 py-2 text-center text-sm font-bold uppercase tracking-widest text-red-100"
              style={{ animation: "pulse 1.2s infinite" }}
            >
              Emergency active — corridor clearance
            </motion.div>
          )}
        </AnimatePresence>

        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {LANES.map((lane) => {
            const isGreen = greenLane === lane;
            return (
              <motion.div
                key={lane}
                layout
                className="flex flex-col items-center gap-2 rounded-lg border border-slate-800 bg-slate-900/50 p-3"
              >
                <motion.div
                  animate={{
                    scale: isGreen ? [1, 1.06, 1] : 1,
                    boxShadow: isGreen
                      ? "0 0 24px rgba(34,197,94,0.45)"
                      : "0 0 0 rgba(0,0,0,0)",
                  }}
                  transition={{ duration: 1.2, repeat: isGreen ? Infinity : 0 }}
                  className={cn(
                    "flex h-14 w-14 items-center justify-center rounded-full border-4",
                    isGreen
                      ? "border-emerald-400 bg-emerald-500/30"
                      : "border-red-500 bg-red-500/20"
                  )}
                >
                  <span className="text-xs font-semibold text-slate-100">
                    {isGreen ? "GO" : "STOP"}
                  </span>
                </motion.div>
                <p className="text-xs uppercase tracking-wide text-muted">{lane}</p>
                <p className="text-[11px] text-slate-400">
                  next green ≈ {Number(timings[lane] ?? 0).toFixed(1)}s
                </p>
              </motion.div>
            );
          })}
        </div>

        <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3">
          <p className="text-xs text-muted">Current green phase</p>
          <p className="text-lg font-semibold text-emerald-300">
            {greenLane} · {remain.toFixed(1)}s remaining
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
