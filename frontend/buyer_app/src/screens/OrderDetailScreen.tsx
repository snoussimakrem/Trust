import React, { useCallback, useEffect, useRef, useState } from "react";
import { Animated, Easing, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect } from "@react-navigation/native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { Order, OrderStatus } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";
import LiveTrackingMap from "@/components/LiveTrackingMap";
import { useFocusTracking } from "@/hooks/useFocusTracking";

type Props = NativeStackScreenProps<RootStackParamList, "OrderDetail">;

const TIMELINE_STEPS: { status: OrderStatus; label: string }[] = [
  { status: "paid_escrow", label: "Paid" },
  { status: "shipped", label: "Shipped" },
  { status: "out_for_delivery", label: "Out for Delivery" },
  { status: "handed_off", label: "Handed Off" },
  { status: "completed_released", label: "Completed" },
];

function currentStepIndex(status: OrderStatus): number {
  const idx = TIMELINE_STEPS.findIndex((s) => s.status === status);
  if (idx !== -1) return idx;
  // Statuses that sit "after handoff, before completed" in the happy path.
  if (["ai_verifying", "awaiting_double_check", "disputed"].includes(status)) return 3;
  return 0;
}

export default function OrderDetailScreen({ route, navigation }: Props) {
  const { orderId } = route.params;
  const [order, setOrder] = useState<Order | null>(null);
  const pulse = useRef(new Animated.Value(1)).current;
  const cancelFocus = useFocusTracking("Cancel_Button", orderId);

  const load = useCallback(async () => {
    const { data } = await apiClient.get<Order>(`/api/orders/${orderId}`);
    setOrder(data);
  }, [orderId]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1.05, duration: 800, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 1, duration: 800, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [pulse]);

  if (!order) return null;

  const stepIndex = currentStepIndex(order.status);
  const canGenerateQR = ["paid_escrow", "shipped", "out_for_delivery"].includes(order.status);
  const canUnbox = order.status === "handed_off";
  const canViewResult = ["awaiting_double_check", "ai_verifying"].includes(order.status);
  const canViewRanking = order.status === "completed_released";

  return (
    <SafeAreaView style={styles.container} edges={["bottom"]}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <Text style={styles.title}>{order.product_title}</Text>
        <Text style={styles.price}>${order.product_price}</Text>

        <View style={styles.timeline}>
          {TIMELINE_STEPS.map((step, i) => (
            <View key={step.status} style={styles.timelineRow}>
              <View style={[styles.dot, i <= stepIndex && styles.dotActive]} />
              <Text style={[styles.timelineLabel, i <= stepIndex && styles.timelineLabelActive]}>
                {step.label}
              </Text>
            </View>
          ))}
        </View>

        {["shipped", "out_for_delivery", "handed_off"].includes(order.status) && (
          <LiveTrackingMap orderId={order.id} />
        )}

        {canViewResult && (
          <Pressable
            style={styles.secondaryButton}
            onPress={() => navigation.navigate("AIResult", { orderId: order.id })}
          >
            <Text style={styles.secondaryButtonText}>View AI Verification Result</Text>
          </Pressable>
        )}

        {canViewRanking && (
          <Pressable style={styles.secondaryButton} onPress={() => navigation.navigate("Ranking", { orderId: order.id })}>
            <Text style={styles.secondaryButtonText}>View Transaction Health Score</Text>
          </Pressable>
        )}

        {!["completed_released", "cancelled"].includes(order.status) && (
          <Pressable
            style={styles.cancelLink}
            onPressIn={cancelFocus.onFocusStart}
            onPressOut={cancelFocus.onFocusEnd}
            onPress={async () => {
              await apiClient.patch(`/api/orders/${order.id}/cancel`, {});
              load();
            }}
          >
            <Text style={styles.cancelLinkText}>Cancel Order</Text>
          </Pressable>
        )}
      </ScrollView>

      {canGenerateQR && (
        <Animated.View style={[styles.ctaWrapper, { transform: [{ scale: pulse }] }]}>
          <Pressable style={styles.cta} onPress={() => navigation.navigate("QRDisplay", { orderId: order.id })}>
            <Text style={styles.ctaText}>Generate QR for Handoff</Text>
          </Pressable>
        </Animated.View>
      )}

      {canUnbox && (
        <View style={styles.ctaWrapper}>
          <Pressable style={styles.cta} onPress={() => navigation.navigate("UnboxingCamera", { orderId: order.id })}>
            <Text style={styles.ctaText}>Start Unboxing Verification</Text>
          </Pressable>
        </View>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14" },
  scroll: { padding: 20, paddingBottom: 120 },
  title: { color: "#fff", fontSize: 22, fontWeight: "700" },
  price: { color: "#8A93A3", fontSize: 16, marginTop: 4 },
  timeline: { marginTop: 24 },
  timelineRow: { flexDirection: "row", alignItems: "center", marginBottom: 14 },
  dot: { width: 12, height: 12, borderRadius: 6, backgroundColor: "#2A3340", marginRight: 12 },
  dotActive: { backgroundColor: "#2F81F7" },
  timelineLabel: { color: "#5B6470", fontSize: 15 },
  timelineLabelActive: { color: "#fff", fontWeight: "600" },
  secondaryButton: {
    backgroundColor: "#161B22",
    borderRadius: 12,
    paddingVertical: 14,
    alignItems: "center",
    marginTop: 12,
  },
  secondaryButtonText: { color: "#2F81F7", fontWeight: "600" },
  cancelLink: { alignItems: "center", marginTop: 20, paddingVertical: 8 },
  cancelLinkText: { color: "#5B6470", fontSize: 14 },
  ctaWrapper: { position: "absolute", bottom: 24, left: 20, right: 20 },
  cta: {
    backgroundColor: "#2F81F7",
    borderRadius: 16,
    paddingVertical: 18,
    alignItems: "center",
    shadowColor: "#2F81F7",
    shadowOpacity: 0.5,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 4 },
  },
  ctaText: { color: "#fff", fontWeight: "700", fontSize: 16 },
});
