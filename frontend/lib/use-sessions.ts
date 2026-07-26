"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { RiskResult, Session, SessionRun } from "./types";

const STORAGE_KEY = "argus.sessions.v1";

function newSession(index: number): Session {
  return {
    id: crypto.randomUUID(),
    name: `Session ${index}`,
    createdAt: Date.now(),
    runs: [],
  };
}

function load(): { sessions: Session[]; activeId: string } {
  if (typeof window !== "undefined") {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as { sessions: Session[]; activeId: string };
        if (parsed.sessions?.length) return parsed;
      }
    } catch {
      /* corrupt storage — fall through to a fresh session */
    }
  }
  const s = newSession(1);
  return { sessions: [s], activeId: s.id };
}

export function useSessions() {
  // start empty on the server; hydrate from storage after mount (avoids SSR mismatch)
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>("");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const hydrated = useRef(false);

  useEffect(() => {
    const { sessions, activeId } = load();
    setSessions(sessions);
    setActiveSessionId(activeId);
    hydrated.current = true;
  }, []);

  // persist on change (only after hydration, so we never overwrite with empty)
  useEffect(() => {
    if (!hydrated.current) return;
    try {
      window.localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ sessions, activeId: activeSessionId }),
      );
    } catch {
      /* storage full / disabled — non-fatal */
    }
  }, [sessions, activeSessionId]);

  const activeSession = sessions.find((s) => s.id === activeSessionId) ?? null;
  const activeRun =
    activeSession?.runs.find((r) => r.id === activeRunId) ?? null;

  const startNewSession = useCallback(() => {
    setSessions((prev) => {
      const s = newSession(prev.length + 1);
      setActiveSessionId(s.id);
      setActiveRunId(null);
      return [s, ...prev];
    });
  }, []);

  const addRun = useCallback(
    (query: string, result: RiskResult) => {
      const run: SessionRun = {
        id: result.run_id,
        query,
        startedAt: Date.now(),
        result,
      };
      setSessions((prev) =>
        prev.map((s) =>
          s.id === activeSessionId ? { ...s, runs: [run, ...s.runs] } : s,
        ),
      );
      setActiveRunId(run.id);
    },
    [activeSessionId],
  );

  const selectRun = useCallback((sessionId: string, runId: string) => {
    setActiveSessionId(sessionId);
    setActiveRunId(runId);
  }, []);

  return {
    sessions,
    activeSession,
    activeSessionId,
    activeRun,
    activeRunId,
    startNewSession,
    addRun,
    selectRun,
    setActiveSessionId,
  };
}
