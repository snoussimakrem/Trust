import React, { useEffect, useState } from "react";
import { StyleSheet, Text, View } from "react-native";

import { useSocket } from "@/context/SocketContext";

interface Props {
  orderId: string;
}

interface LocationUpdate {
  agent_id: string;
  latitude: number;
  longitude: number;
}

/**
 * Placeholder live-tracking surface. Subscribes to the order's WebSocket
 * room and renders the latest courier ping. Swap the inner View for a
 * react-native-maps <MapView> (or Mapbox SDK) marker once map API keys are
 * provisioned — the subscription/data plumbing here doesn't change.
 */
export default function LiveTrackingMap({ orderId }: Props) {
  const socket = useSocket();
  const [location, setLocation] = useState<LocationUpdate | null>(null);

  useEffect(() => {
    if (!socket) return;

    socket.emit("subscribe_order", { order_id: orderId });
    const onUpdate = (data: LocationUpdate) => setLocation(data);
    socket.on("delivery_location_update", onUpdate);

    return () => {
      socket.emit("unsubscribe_order", { order_id: orderId });
      socket.off("delivery_location_update", onUpdate);
    };
  }, [socket, orderId]);

  return (
    <View style={styles.mapPlaceholder}>
      {location ? (
        <>
          <Text style={styles.pin}>📍</Text>
          <Text style={styles.coords}>
            {location.latitude.toFixed(5)}, {location.longitude.toFixed(5)}
          </Text>
          <Text style={styles.caption}>Courier live location</Text>
        </>
      ) : (
        <Text style={styles.caption}>Waiting for courier location updates…</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  mapPlaceholder: {
    height: 180,
    borderRadius: 16,
    backgroundColor: "#161B22",
    alignItems: "center",
    justifyContent: "center",
    marginVertical: 16,
  },
  pin: { fontSize: 28 },
  coords: { color: "#fff", fontSize: 16, fontWeight: "600", marginTop: 4 },
  caption: { color: "#8A93A3", fontSize: 13, marginTop: 4 },
});
