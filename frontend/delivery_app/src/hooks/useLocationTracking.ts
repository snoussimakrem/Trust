import { useEffect, useRef } from "react";
import * as Location from "expo-location";

import { apiClient } from "@/api/client";

const PING_INTERVAL_MS = 5000;

/**
 * Real-time tracking feed (non-functional requirement: "delivery agents
 * update location every 5s"). Active only while `enabled` — i.e. while the
 * agent has an order out for delivery — to avoid draining battery/GPS
 * outside an active route.
 */
export function useLocationTracking(orderId: string | null, enabled: boolean) {
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (!enabled || !orderId) {
      if (intervalRef.current) clearInterval(intervalRef.current);
      return;
    }

    let cancelled = false;

    (async () => {
      const { status } = await Location.requestForegroundPermissionsAsync();
      if (status !== "granted" || cancelled) return;

      intervalRef.current = setInterval(async () => {
        try {
          const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
          await apiClient.post("/api/delivery/location-ping", {
            order_id: orderId,
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
          });
        } catch {
          /* best-effort; next tick retries */
        }
      }, PING_INTERVAL_MS);
    })();

    return () => {
      cancelled = true;
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [orderId, enabled]);
}
