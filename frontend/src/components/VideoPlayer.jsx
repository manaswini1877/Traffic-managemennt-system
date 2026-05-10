import { useEffect, useRef } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Video } from "lucide-react";

/**
 * HTML5 video with canvas overlay for YOLO boxes; ambulance boxes flash red.
 */
export function VideoPlayer({ videoUrl, live, isPlaying, videoRef: externalRef }) {
  const internalRef = useRef(null);
  const videoRef = externalRef ?? internalRef;
  const canvasRef = useRef(null);
  const flashRef = useRef(0);

  useEffect(() => {
    const v = videoRef.current;
    if (!v) return;
    if (isPlaying) void v.play().catch(() => {});
    else v.pause();
  }, [isPlaying, videoUrl]);

  useEffect(() => {
    let raf;
    const draw = () => {
      const video = videoRef.current;
      const canvas = canvasRef.current;
      if (!video || !canvas || !live) {
        raf = requestAnimationFrame(draw);
        return;
      }
      const w = video.clientWidth;
      const h = video.clientHeight;
      if (w === 0 || h === 0) {
        raf = requestAnimationFrame(draw);
        return;
      }
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, w, h);

      const vw = live.video_width || video.videoWidth || 1;
      const vh = live.video_height || video.videoHeight || 1;
      const sx = w / vw;
      const sy = h / vh;

      flashRef.current += 0.08;
      const flash = (Math.sin(flashRef.current) + 1) / 2;

      const dets = live.detections || [];
      for (const d of dets) {
        const [x1, y1, x2, y2] = d.bbox;
        const isAmb = d.label === "ambulance";
        ctx.strokeStyle = isAmb ? `rgba(239,68,68,${0.55 + flash * 0.45})` : "rgba(34,197,94,0.9)";
        ctx.lineWidth = isAmb ? 4 : 2;
        if (isAmb) {
          ctx.shadowColor = "rgba(239,68,68,0.9)";
          ctx.shadowBlur = 12 + flash * 8;
        } else {
          ctx.shadowBlur = 0;
        }
        ctx.strokeRect(x1 * sx, y1 * sy, (x2 - x1) * sx, (y2 - y1) * sy);
        ctx.shadowBlur = 0;
        ctx.fillStyle = isAmb ? "rgba(127,29,29,0.85)" : "rgba(6,78,59,0.85)";
        const label = `${d.label} ${(d.confidence * 100).toFixed(0)}%`;
        ctx.font = "12px Inter, sans-serif";
        const tw = ctx.measureText(label).width;
        ctx.fillRect(x1 * sx, y1 * sy - 18, tw + 8, 18);
        ctx.fillStyle = "#ecfdf5";
        ctx.fillText(label, x1 * sx + 4, y1 * sy - 5);
      }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [live, videoUrl]);

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Video className="h-4 w-4 text-emerald-400" />
          Live detection view
        </CardTitle>
        <CardDescription>Canvas overlays synchronized with telemetry</CardDescription>
      </CardHeader>
      <CardContent>
        <div className="relative aspect-video w-full overflow-hidden rounded-lg border border-slate-800 bg-black">
          {videoUrl ? (
            <video
              ref={videoRef}
              src={videoUrl}
              className="absolute inset-0 h-full w-full object-contain"
              muted
              playsInline
            />
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-muted">
              Upload a video to begin live overlay
            </div>
          )}
          <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
        </div>
      </CardContent>
    </Card>
  );
}
