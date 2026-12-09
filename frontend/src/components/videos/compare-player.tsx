"use client";

import { Pause, Play, RotateCcw } from "lucide-react";
import { useCallback, useRef, useState, type KeyboardEvent } from "react";

import { Button } from "@/components/ui/button";

type ComparePlayerProps = {
  originalSrc: string;
  enhancedSrc?: string;
};

function formatClock(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds <= 0) return "0:00";
  const minutes = Math.floor(seconds / 60);
  const rest = Math.floor(seconds % 60);
  return `${minutes}:${String(rest).padStart(2, "0")}`;
}

/** Two <video> elements kept in sync (play/pause/seek), keyboard scrubbable. */
export function ComparePlayer({ originalSrc, enhancedSrc }: ComparePlayerProps) {
  const originalRef = useRef<HTMLVideoElement>(null);
  const enhancedRef = useRef<HTMLVideoElement>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [duration, setDuration] = useState(0);
  const [currentTime, setCurrentTime] = useState(0);

  const togglePlay = useCallback(() => {
    const original = originalRef.current;
    if (!original) return;
    if (original.paused) {
      void original.play();
      void enhancedRef.current?.play();
    } else {
      original.pause();
      enhancedRef.current?.pause();
    }
  }, []);

  const seekTo = useCallback((time: number) => {
    for (const video of [originalRef.current, enhancedRef.current]) {
      if (video) video.currentTime = time;
    }
    setCurrentTime(time);
  }, []);

  const handleTimeUpdate = () => {
    const original = originalRef.current;
    if (!original) return;
    setCurrentTime(original.currentTime);
    setDuration(original.duration || 0);
    const enhanced = enhancedRef.current;
    if (enhanced && Math.abs(enhanced.currentTime - original.currentTime) > 0.3) {
      enhanced.currentTime = original.currentTime;
    }
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === " " || event.key === "k") {
      event.preventDefault();
      togglePlay();
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      seekTo(Math.min(duration, currentTime + 1));
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      seekTo(Math.max(0, currentTime - 1));
    }
  };

  return (
    <div
      className="glass flex flex-col gap-4 rounded-xl p-4"
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="group"
      aria-label="Side-by-side comparison player"
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <figure className="space-y-1">
          <figcaption className="text-xs uppercase tracking-widest text-muted-foreground">
            Original
          </figcaption>
          <video
            ref={originalRef}
            data-testid="compare-player-original"
            src={originalSrc}
            className="aspect-video w-full rounded-lg bg-black"
            muted
            playsInline
            preload="metadata"
            onTimeUpdate={handleTimeUpdate}
            onPlay={() => setIsPlaying(true)}
            onPause={() => setIsPlaying(false)}
          />
        </figure>
        <figure className="space-y-1">
          <figcaption className="text-xs uppercase tracking-widest text-muted-foreground">
            Enhanced
          </figcaption>
          {enhancedSrc ? (
            <video
              ref={enhancedRef}
              data-testid="compare-player-enhanced"
              src={enhancedSrc}
              className="aspect-video w-full rounded-lg bg-black"
              muted
              playsInline
              preload="metadata"
            />
          ) : (
            <div
              data-testid="compare-player-enhanced"
              className="grid aspect-video w-full place-items-center rounded-lg border border-dashed border-border/70 bg-muted/30 text-sm text-muted-foreground"
            >
              No enhanced output yet
            </div>
          )}
        </figure>
      </div>

      <div className="flex items-center gap-3">
        <Button
          size="icon"
          variant="outline"
          onClick={togglePlay}
          aria-label={isPlaying ? "Pause" : "Play"}
          data-testid="compare-toggle-play"
        >
          {isPlaying ? <Pause className="size-4" /> : <Play className="size-4" />}
        </Button>
        <Button
          size="icon"
          variant="ghost"
          onClick={() => seekTo(0)}
          aria-label="Restart"
          data-testid="compare-restart"
        >
          <RotateCcw className="size-4" />
        </Button>
        <input
          type="range"
          min={0}
          max={duration || 0}
          step={0.05}
          value={currentTime}
          onChange={(event) => seekTo(Number(event.target.value))}
          className="h-2 flex-1 accent-[var(--primary)]"
          aria-label="Seek"
          data-testid="compare-seek"
        />
        <span className="w-24 text-right font-mono text-xs text-muted-foreground">
          {formatClock(currentTime)} / {formatClock(duration)}
        </span>
      </div>
    </div>
  );
}
