import { useRef } from "react";

import { apiClient } from "@/api/client";

const FOCUS_TRIGGER_MS = 5000;

/**
 * Flow E. Call onPressIn/onPressOut (or onFocus/onBlur) on any element we
 * want to treat as a friction point (Cancel button, Return Policy link).
 * Reports dwell time to the backend on release; the server decides whether
 * >=5s of focus warrants a proactive nudge and pushes it back over the
 * socket the buyer app is already subscribed to.
 */
export function useFocusTracking(elementName: string, sessionId: string) {
  const focusedAt = useRef<number | null>(null);

  const onFocusStart = () => {
    focusedAt.current = Date.now();
  };

  const onFocusEnd = () => {
    if (focusedAt.current == null) return;
    const durationMs = Date.now() - focusedAt.current;
    focusedAt.current = null;

    if (durationMs >= 500) {
      apiClient
        .post("/api/analytics/scroll-focus", {
          session_id: sessionId,
          element_focused: elementName,
          duration_ms: durationMs,
        })
        .catch(() => {
          /* best-effort telemetry */
        });
    }
  };

  return { onFocusStart, onFocusEnd, FOCUS_TRIGGER_MS };
}
