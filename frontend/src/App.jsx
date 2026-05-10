import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { LayoutDashboard } from "lucide-react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { VideoUpload } from "./components/VideoUpload";
import { VideoPlayer } from "./components/VideoPlayer";
import { SignalPanel } from "./components/SignalPanel";
import { LiveCountGraph } from "./components/LiveCountGraph";
import { ComparisonPanel } from "./components/ComparisonPanel";
import { EmergencyPanel } from "./components/EmergencyPanel";
import { ForecastChart } from "./components/ForecastChart";
import { ChaosScore } from "./components/ChaosScore";
import { OfficerDetection } from "./components/OfficerDetection";
import { TwoWheelerPanel } from "./components/TwoWheelerPanel";
import { PedestrianPanel } from "./components/PedestrianPanel";
import { EventCalendar } from "./components/EventCalendar";
import { EmissionsWidget } from "./components/EmissionsWidget";
import { VoiceAlerts } from "./components/VoiceAlerts";
import { Button } from "./components/ui/button";
import { Card, CardContent } from "./components/ui/card";

/**
 * Root dashboard with auth gating and all unique feature panels.
 */
export default function App() {
  const [token, setToken] = useState("demo-token");
  const [live, setLive] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [history, setHistory] = useState([]);
  const [forecast, setForecast] = useState(null);
  const [scenario, setScenario] = useState("normal");
  const [isPlaying, setPlaying] = useState(false);
  const [showSummary, setShowSummary] = useState(false);
  const [stats, setStats] = useState({});
  const [events, setEvents] = useState([]);
  const videoRef = useRef(null);

  /**
   * Performs token-authenticated fetch requests.
   */
  const authFetch = useCallback(
    async (url, options = {}) => {
      const baseUrl = import.meta.env.VITE_API_URL || "";
      if (!token) throw new Error("Not authenticated");
      const headers = { ...(options.headers || {}), Authorization: `Bearer ${token}` };
      return fetch(`${baseUrl}${url}`, { ...options, headers });
    },
    [token]
  );

  /**
   * Opens authenticated WebSocket stream.
   */
  const connectWs = useCallback(() => {
    if (!token) return null;
    let proto = window.location.protocol === "https:" ? "wss" : "ws";
    let host = window.location.host;
    let baseUrl = "";
    
    if (import.meta.env.VITE_API_URL) {
       try {
         const parsed = new URL(import.meta.env.VITE_API_URL);
         proto = parsed.protocol === "https:" ? "wss" : "ws";
         host = parsed.host;
       } catch {}
    }
    
    const ws = new WebSocket(`${proto}://${host}/ws/junction?token=${encodeURIComponent(token)}`);
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (!msg.ping) setLive(msg);
      } catch {
        // ignore malformed frames
      }
    };
    return ws;
  }, [token]);

  useEffect(() => {
    if (!token) return undefined;
    const ws = connectWs();
    return () => ws?.close();
  }, [connectWs, token]);

  const currentTimeSec = useMemo(() => Math.round((live?.timestamp_ms ?? 0) / 1000), [live?.timestamp_ms]);

  useEffect(() => {
    if (!live?.lane_counts) return;
    setHistory((h) => {
      const row = { t: currentTimeSec, ...live.lane_counts };
      const last = h[h.length - 1];
      if (last && last.t === row.t) return [...h.slice(0, -1), row].slice(-360);
      return [...h, row].slice(-360);
    });
  }, [live?.lane_counts, currentTimeSec]);

  /**
   * Refreshes forecast and stats data.
   */
  const refreshData = useCallback(async () => {
    if (!token) return;
    const [f, s, e] = await Promise.all([
      authFetch("/api/forecast"),
      authFetch("/api/stats"),
      authFetch("/api/events"),
    ]);
    if (f.ok) setForecast(await f.json());
    if (s.ok) setStats(await s.json());
    if (e.ok) setEvents(await e.json());
  }, [authFetch, token]);

  useEffect(() => {
    if (!token) return undefined;
    void refreshData();
    const id = setInterval(refreshData, 30000);
    return () => clearInterval(id);
  }, [refreshData, token]);

  useEffect(() => {
    if (live?.session_summary && !live.processing) setShowSummary(true);
  }, [live?.session_summary, live?.processing]);

  useEffect(() => {
    const v = videoRef.current;
    if (!v || !live?.processing) return;
    const fps = Math.max(1, live.video_fps || 30);
    const target = (live.frame_number || 0) / fps;
    if (Math.abs(v.currentTime - target) > 0.25) v.currentTime = target;
  }, [live?.frame_number, live?.video_fps, live?.processing]);

  return (
    <div className="min-h-screen pb-16 text-slate-100">
      <header className="border-b border-slate-800/80 bg-panel2/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/15 text-emerald-300">
              <LayoutDashboard className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">Traffic Junction AI</h1>
              <p className="text-xs text-muted">Secure control room with unstructured traffic intelligence</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={scenario}
              onChange={async (e) => {
                const v = e.target.value;
                setScenario(v);
                await authFetch("/api/scenario", {
                  method: "POST",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ scenario: v }),
                });
              }}
              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm"
            >
              <option value="normal">Normal traffic</option>
              <option value="heavy">Heavy traffic</option>
              <option value="ambulance">Ambulance emergency</option>
              <option value="peak">Peak hour forecast</option>
              <option value="surge">Event surge simulator</option>
            </select>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl gap-4 px-4 py-6 lg:grid-cols-2">
        <VideoUpload
          videoUrl={videoUrl}
          token={token}
          onUploaded={(meta) => {
            setVideoUrl(`/api/video/file/${meta.filename}?token=${encodeURIComponent(token)}`);
            setPlaying(true);
            setHistory([]);
            setShowSummary(false);
          }}
          onPlay={() => {
            setPlaying(true);
            videoRef.current?.play();
          }}
          onPause={() => {
            setPlaying(false);
            videoRef.current?.pause();
          }}
          onReset={() => {
            if (videoRef.current) videoRef.current.currentTime = 0;
          }}
          isPlaying={isPlaying}
          processing={live?.processing}
        />
        <VideoPlayer videoUrl={videoUrl} live={live} isPlaying={isPlaying} videoRef={videoRef} />
        <SignalPanel live={live} highlight={live?.highlight_section === "signals"} />
        <ComparisonPanel live={live} highlight={live?.highlight_section === "comparison"} />
        <LiveCountGraph history={history} currentTimeSec={currentTimeSec} highlight={live?.highlight_section === "graph"} />
        <EmergencyPanel live={live} highlight={live?.highlight_section === "emergency"} />
        <ChaosScore score={live?.chaos_score || 0} wrongWayAlert={live?.wrong_way_alert} stoppedVehicleAlert={live?.stopped_vehicle_alert} />
        <OfficerDetection manualMode={live?.manual_control_mode} officerDetected={live?.officer_detected} events={stats.officer_events || []} />
        <TwoWheelerPanel ratio={live?.two_wheeler_ratio} advanceLanes={live?.two_wheeler_advance_lanes} advanceCountdown={live?.two_wheeler_advance_countdown || 0} stats={stats} />
        <PedestrianPanel counts={live?.pedestrian_counts || {}} safetyScore={live?.pedestrian_safety_score || 100} nearMissCount={live?.near_miss_count || 0} />
        <EventCalendar
          token={token}
          planner={live?.event_planner}
          events={events}
          onCreated={refreshData}
          onSurgeSimulator={async () => {
            await authFetch("/api/demo/trigger?kind=surge", { method: "POST" });
          }}
        />
        <EmissionsWidget emissions={live?.emissions || stats.emissions || {}} />
        <VoiceAlerts live={live} />
        <div className="lg:col-span-2">
          <ForecastChart data={forecast} threshold={forecast?.warning_threshold} highlight={live?.highlight_section === "forecast"} />
        </div>
      </main>

      {/* Session summary removed as per user request */}
    </div>
  );
}
