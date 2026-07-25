import React, { useCallback, useState } from "react";
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect } from "@react-navigation/native";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { Order } from "@/api/types";
import { useAuth } from "@/context/AuthContext";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "Dashboard">;

const STATUS_LABEL: Record<string, string> = {
  draft: "Draft",
  pending_payment: "Pending Payment",
  paid_escrow: "Paid — In Escrow",
  shipped: "Shipped",
  out_for_delivery: "Out for Delivery",
  handed_off: "Handed Off",
  ai_verifying: "AI Verifying",
  awaiting_double_check: "Needs Your Review",
  completed_released: "Completed",
  cancelled: "Cancelled",
  disputed: "Disputed",
};

export default function DashboardScreen({ navigation }: Props) {
  const { user, logout } = useAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await apiClient.get<Order[]>("/api/orders");
      setOrders(data);
    } finally {
      setLoading(false);
    }
  }, []);

  useFocusEffect(
    useCallback(() => {
      loadOrders();
    }, [loadOrders])
  );

  return (
    <SafeAreaView style={styles.container} edges={["bottom"]}>
      <View style={styles.header}>
        <Text style={styles.greeting}>Hi, {user?.full_name.split(" ")[0]}</Text>
        <Pressable onPress={logout}>
          <Text style={styles.logout}>Log out</Text>
        </Pressable>
      </View>

      <FlatList
        data={orders}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={loadOrders} />}
        contentContainerStyle={styles.listContent}
        ListEmptyComponent={
          !loading ? <Text style={styles.empty}>No orders yet.</Text> : null
        }
        renderItem={({ item }) => (
          <Pressable
            style={styles.card}
            onPress={() => navigation.navigate("OrderDetail", { orderId: item.id })}
          >
            <Text style={styles.cardTitle}>{item.product_title}</Text>
            <Text style={styles.cardPrice}>${item.product_price}</Text>
            <View style={styles.statusPill}>
              <Text style={styles.statusText}>{STATUS_LABEL[item.status] ?? item.status}</Text>
            </View>
          </Pressable>
        )}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14" },
  header: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    paddingHorizontal: 20,
    paddingVertical: 16,
  },
  greeting: { color: "#fff", fontSize: 22, fontWeight: "700" },
  logout: { color: "#8A93A3" },
  listContent: { paddingHorizontal: 20, paddingBottom: 32 },
  empty: { color: "#8A93A3", textAlign: "center", marginTop: 60 },
  card: {
    backgroundColor: "#161B22",
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
  },
  cardTitle: { color: "#fff", fontSize: 16, fontWeight: "600" },
  cardPrice: { color: "#8A93A3", marginTop: 4 },
  statusPill: {
    alignSelf: "flex-start",
    backgroundColor: "#1F2733",
    borderRadius: 999,
    paddingHorizontal: 10,
    paddingVertical: 4,
    marginTop: 10,
  },
  statusText: { color: "#2F81F7", fontSize: 12, fontWeight: "600" },
});
