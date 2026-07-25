import React, { useCallback, useState } from "react";
import { ActivityIndicator, FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect } from "@react-navigation/native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { Order } from "@/api/types";
import { useAuth } from "@/context/AuthContext";
import { RootStackParamList } from "@/navigation/RootNavigator";
import { useLocationTracking } from "@/hooks/useLocationTracking";

type Props = NativeStackScreenProps<RootStackParamList, "RouteView">;

export default function RouteViewScreen({ navigation }: Props) {
  const { user, logout } = useAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(false);
  const [startingId, setStartingId] = useState<string | null>(null);

  const activeRouteOrderId = orders.find((o) => o.status === "out_for_delivery")?.id ?? null;
  useLocationTracking(activeRouteOrderId, activeRouteOrderId != null);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await apiClient.get<Order[]>("/api/orders");
      setOrders(data.filter((o) => ["shipped", "out_for_delivery"].includes(o.status)));
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      loadOrders();
    }, [loadOrders])
  );

  const startRoute = async (orderId: string) => {
    setStartingId(orderId);
    try {
      await apiClient.patch(`/api/orders/${orderId}/out-for-delivery`);
      await loadOrders();
    } finally {
      setStartingId(null);
    }
  };

  return (
    <SafeAreaView style={styles.container} edges={["bottom"]}>
      <View style={styles.header}>
        <Text style={styles.greeting}>Hi, {user?.full_name.split(" ")[0]}</Text>
        <Pressable onPress={logout}>
          <Text style={styles.logout}>Log out</Text>
        </Pressable>
      </View>

      {activeRouteOrderId && (
        <View style={styles.trackingBanner}>
          <Text style={styles.trackingBannerText}>Live location sharing active</Text>
        </View>
      )}

      <FlatList
        data={orders}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={loadOrders} />}
        contentContainerStyle={styles.listContent}
        ListEmptyComponent={!loading ? <Text style={styles.empty}>No deliveries in your route.</Text> : null}
        renderItem={({ item }) => (
          <View style={styles.card}>
            <Text style={styles.cardTitle}>{item.product_title}</Text>
            <Text style={styles.cardAddress}>{item.shipping_address}</Text>

            {item.status === "shipped" ? (
              <Pressable style={styles.primaryButton} onPress={() => startRoute(item.id)} disabled={startingId === item.id}>
                {startingId === item.id ? (
                  <ActivityIndicator color="#fff" />
                ) : (
                  <Text style={styles.primaryButtonText}>Start Route (Pick Up)</Text>
                )}
              </Pressable>
            ) : (
              <Pressable style={styles.primaryButton} onPress={() => navigation.navigate("ScanQR", { orderId: item.id })}>
                <Text style={styles.primaryButtonText}>Scan for Handoff</Text>
              </Pressable>
            )}
          </View>
        )}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14" },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingHorizontal: 20, paddingVertical: 16 },
  greeting: { color: "#fff", fontSize: 22, fontWeight: "700" },
  logout: { color: "#8A93A3" },
  trackingBanner: { marginHorizontal: 20, backgroundColor: "#123524", borderRadius: 10, padding: 10, marginBottom: 12 },
  trackingBannerText: { color: "#3FB950", fontSize: 12, fontWeight: "600", textAlign: "center" },
  listContent: { paddingHorizontal: 20, paddingBottom: 32 },
  empty: { color: "#8A93A3", textAlign: "center", marginTop: 60 },
  card: { backgroundColor: "#161B22", borderRadius: 16, padding: 16, marginBottom: 12 },
  cardTitle: { color: "#fff", fontSize: 16, fontWeight: "600" },
  cardAddress: { color: "#8A93A3", marginTop: 4, marginBottom: 12 },
  primaryButton: { backgroundColor: "#2F81F7", borderRadius: 12, paddingVertical: 12, alignItems: "center" },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
});
