import { useCallback, useRef, useState } from "react";
import { Upload, Film } from "lucide-react";
import { Button } from "./ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Progress } from "./ui/progress";
import { cn } from "../lib/utils";

const ACCEPT = [".mp4", ".avi", ".mov"];

/**
 * Drag-and-drop uploader with preview thumbnail and upload progress.
 */
export function VideoUpload({
  videoUrl,
  token,
  onUploaded,
  onPlay,
  onPause,
  onReset,
  isPlaying,
  processing,
}) {
  const [dragOver, setDragOver] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const fileRef = useRef(null);

  const uploadFile = useCallback(
    (file) => {
      if (!file) return;
      const ext = "." + file.name.split(".").pop().toLowerCase();
      if (!ACCEPT.includes(ext)) {
        setError("Only .mp4, .avi, .mov files are supported.");
        return;
      }
      setError("");
      setBusy(true);
      setUploadPct(0);
      const xhr = new XMLHttpRequest();
      const apiUrl = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/api/video/upload` : "/api/video/upload";
      xhr.open("POST", apiUrl);
      if (token) xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) setUploadPct(Math.round((e.loaded / e.total) * 100));
      };
      xhr.onload = () => {
        setBusy(false);
        if (xhr.status < 200 || xhr.status >= 300) {
          setError(`Upload failed (Code ${xhr.status}): ${xhr.responseText || xhr.statusText}`);
          return;
        }
        setUploadPct(100);
        try {
          const data = JSON.parse(xhr.responseText);
          onUploaded?.(data);
        } catch {
          setError("Upload failed — invalid server response.");
        }
      };
      xhr.onerror = () => {
        setBusy(false);
        setError("Network error: The API server could not be reached. Check proxy or CORS.");
      };
      const fd = new FormData();
      fd.append("file", file);
      xhr.send(fd);
    },
    [onUploaded, token]
  );

  const onDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    const f = e.dataTransfer.files?.[0];
    uploadFile(f);
  };

  return (
    <Card
      className={cn(
        "transition-shadow",
        dragOver && "ring-2 ring-emerald-500/60"
      )}
    >
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Film className="h-4 w-4 text-emerald-400" />
          Video intake
        </CardTitle>
        <CardDescription>Upload traffic footage for live YOLOv8 analysis</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
          className={cn(
            "flex min-h-[140px] cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-slate-700 bg-slate-900/40 p-6 text-center hover:border-emerald-600/50",
            dragOver && "border-emerald-500"
          )}
          onClick={() => fileRef.current?.click()}
        >
          <Upload className="mb-2 h-8 w-8 text-slate-500" />
          <p className="text-sm text-slate-300">Drag & drop or click to select</p>
          <p className="text-xs text-muted">.mp4, .avi, .mov</p>
          <input
            ref={fileRef}
            type="file"
            accept={ACCEPT.join(",")}
            className="hidden"
            onChange={(e) => uploadFile(e.target.files?.[0])}
          />
        </div>

        {(busy || processing) && (
          <div className="space-y-2">
            <div className="flex justify-between text-xs text-muted">
              <span>{busy ? "Uploading…" : "Processing on server…"}</span>
              <span>{busy ? `${uploadPct}%` : "live"}</span>
            </div>
            <Progress value={busy ? uploadPct : 100} />
          </div>
        )}

        {error && <p className="text-xs text-red-400">{error}</p>}

        {videoUrl && (
          <div className="overflow-hidden rounded-lg border border-slate-800">
            <video src={videoUrl} className="aspect-video w-full object-cover opacity-90" muted />
          </div>
        )}

        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={onPlay} disabled={!videoUrl}>
            Play
          </Button>
          <Button type="button" variant="outline" onClick={onPause} disabled={!videoUrl}>
            Pause
          </Button>
          <Button type="button" variant="ghost" onClick={onReset} disabled={!videoUrl}>
            Reset
          </Button>
        </div>
        {isPlaying && (
          <p className="text-xs text-emerald-400/90">Playback synced to WebSocket telemetry</p>
        )}
      </CardContent>
    </Card>
  );
}
