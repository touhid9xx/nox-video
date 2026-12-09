"use client";

import { useEffect, useState } from "react";

import { jobStreamUrl } from "@/lib/api/jobs";
import { jobStreamEventSchema, type JobStreamEvent } from "@/lib/schemas/jobs";

export type JobStream = {
  connected: boolean;
  done: boolean;
  events: JobStreamEvent[];
  lastEvent: JobStreamEvent | null;
};

const TERMINAL_EVENTS = new Set(["done", "error"]);

/** Subscribes to the backend SSE stream (`text/event-stream`) for one job. */
export function useJobStream(jobId: string): JobStream {
  const [connected, setConnected] = useState(false);
  const [done, setDone] = useState(false);
  const [events, setEvents] = useState<JobStreamEvent[]>([]);

  useEffect(() => {
    if (!jobId) return;
    const source = new EventSource(jobStreamUrl(jobId));

    const handleEvent = (rawEvent: Event) => {
      const message = rawEvent as MessageEvent<string>;
      const parsed = jobStreamEventSchema.safeParse(JSON.parse(message.data));
      if (!parsed.success) return;
      const event = parsed.data;
      setEvents((previous) => [...previous, event]);
      if (TERMINAL_EVENTS.has(event.event)) {
        setDone(true);
        setConnected(false);
        source.close();
      }
    };

    source.onopen = () => setConnected(true);
    source.onerror = () => setConnected(false);
    for (const name of ["status", "progress", "done", "error"]) {
      source.addEventListener(name, handleEvent);
    }

    return () => {
      source.close();
    };
  }, [jobId]);

  return {
    connected,
    done,
    events,
    lastEvent: events.length > 0 ? events[events.length - 1] : null,
  };
}
