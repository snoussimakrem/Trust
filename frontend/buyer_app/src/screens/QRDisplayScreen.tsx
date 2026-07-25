import React, { useCallback, useEffect, useRef, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import QRCode from "react-native-qrcode-svg";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { QRCodeResponse } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";
import { useSocket } from "@/context/SocketContext";

type Props = NativeStackScreenProps<RootStackParamList, "QRDisplay">;

export default function QRDisplayScreen({ route, navigation }: Props) {
  const { orderId } = route.params;
  const socket = useSocket();
  const [qr, setQr] = useState<QRCodeResponse | null>(null);
  const [secondsLeft, setSecondsLeft] = useState(0);
  const countdownRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const refreshRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const fetchQr = useCallback(async () => {
    const { data } = await apiClient.get<QRCodeResponse>(`/api/orders/${orderId}/qr`);
    setQr(data);
    setSecondsLeft(data.expires_in_seconds);
  }, [orderId]);

  useEffect(() => {
    fetchQr();
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current);
      if (refreshRef.current) clearTimeout(refreshRef.current);
    };
  }, [fetchQr]);

  // Local 1s countdown; re-fetches a fresh rotating code from the server
  // right as the current window expires, keeping the display in lockstep
  // with the server-side TOTP window rather than guessing client-side.
  useEffect(() => {
    if (countdownRef.current) clearInterval(countdownRef.current);
    countdownRef.current = setInterval(() => {
      setSecondsLeft((s) => Math.max(s - 1, 0));
    }, 1000);
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current);
    };
  }, [qr?.payload]);

  useEffect(() => {
    if (secondsLeft === 0 && qr) {
      fetchQr();
    }
  }, [secondsLeft, qr, fetchQr]);

  useEffect(() => {
    if (!socket) return;
    socket.emit("subscribe_order", { order_id: orderId });
    const onHandoff = () => navigation.replace("OrderDetail", { orderId });
    socket.on("handoff_confirmed", onHandoff);
    return () => {
      socket.emit("unsubscribe_order", { order_id: orderId });
      socket.off("handoff_confirmed", onHandoff);
    };
  }, [socket, orderId, navigation]);

  return (
    <View style={styles.container}>
      {qr ? (
        <>
          <View style={styles.qrWrapper}>
            <QRCode value={qr.payload} size={260} backgroundColor="#fff" color="#000" />
          </View>
          <Text style={styles.timer}>Valid for {secondsLeft} second{secondsLeft === 1 ? "" : "s"}</Text>
          <Text style={styles.hint}>Show this screen to your delivery agent</Text>
        </>
      ) : (
        <Text style={styles.hint}>Loading…</Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#000", alignItems: "center", justifyContent: "center" },
  qrWrapper: { padding: 24, backgroundColor: "#fff", borderRadius: 24 },
  timer: { color: "#fff", fontSize: 20, fontWeight: "700", marginTop: 28 },
  hint: { color: "#8A93A3", fontSize: 14, marginTop: 8 },
});
