import React, { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect } from "@react-navigation/native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { Order } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "ShipmentPrep">;

export default function ShipmentPrepScreen({ route }: Props) {
  const { orderId } = route.params;
  const [order, setOrder] = useState<Order | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const { data } = await apiClient.get<Order>(`/api/orders/${orderId}`);
    setOrder(data);
  }, [orderId]);

  useFocusEffect(
    useCallback(() => {
      load();
    }, [load])
  );

  const markShipped = async () => {
    setSubmitting(true);
    setError(null);
    try {
      await apiClient.patch(`/api/orders/${orderId}/ship`);
      await load();
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not mark this order as shipped.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!order) return null;

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <Text style={styles.title}>{order.product_title}</Text>
        <Text style={styles.description}>{order.product_description}</Text>

        <View style={styles.card}>
          <Text style={styles.label}>Ship to</Text>
          <Text style={styles.value}>{order.shipping_address}</Text>
        </View>

        <View style={styles.card}>
          <Text style={styles.label}>Sale price</Text>
          <Text style={styles.value}>${order.product_price}</Text>
          <Text style={styles.hint}>Held securely in escrow until delivery is verified.</Text>
        </View>

        {order.status === "paid_escrow" ? (
          <>
            {error && <Text style={styles.error}>{error}</Text>}
            <Pressable style={styles.primaryButton} onPress={markShipped} disabled={submitting}>
              {submitting ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>Mark as Shipped</Text>}
            </Pressable>
          </>
        ) : (
          <View style={styles.statusBanner}>
            <Text style={styles.statusBannerText}>Current status: {order.status.replace(/_/g, " ")}</Text>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14" },
  scroll: { padding: 20 },
  title: { color: "#fff", fontSize: 22, fontWeight: "700" },
  description: { color: "#8A93A3", marginTop: 8, lineHeight: 20 },
  card: { backgroundColor: "#161B22", borderRadius: 16, padding: 16, marginTop: 16 },
  label: { color: "#8A93A3", fontSize: 13 },
  value: { color: "#fff", fontSize: 16, fontWeight: "600", marginTop: 4 },
  hint: { color: "#5B6470", fontSize: 12, marginTop: 8 },
  primaryButton: { backgroundColor: "#2F81F7", borderRadius: 14, paddingVertical: 16, alignItems: "center", marginTop: 24 },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
  error: { color: "#FF6B6B", textAlign: "center", marginTop: 16 },
  statusBanner: { backgroundColor: "#161B22", borderRadius: 14, padding: 16, marginTop: 24, alignItems: "center" },
  statusBannerText: { color: "#2F81F7", fontWeight: "600", textTransform: "capitalize" },
});
