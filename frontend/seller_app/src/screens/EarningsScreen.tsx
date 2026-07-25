import React, { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { apiClient } from "@/api/client";
import { EscrowBalance } from "@/api/types";
import { useAuth } from "@/context/AuthContext";

export default function EarningsScreen() {
  const { user } = useAuth();
  const [balance, setBalance] = useState<EscrowBalance | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await apiClient.get<EscrowBalance>("/api/escrow/balance");
        setBalance(data);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  if (loading) {
    return (
      <SafeAreaView style={styles.centered}>
        <ActivityIndicator color="#2F81F7" />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.card}>
        <Text style={styles.label}>Funds Secured by Escrow</Text>
        <Text style={styles.amountSecured}>${balance?.funds_secured_in_escrow ?? "0.00"}</Text>
        <Text style={styles.hint}>{balance?.pending_orders_count ?? 0} order(s) awaiting verification</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>Funds Released to You</Text>
        <Text style={styles.amountReleased}>${balance?.funds_released_to_date ?? "0.00"}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>Trust Score</Text>
        <Text style={styles.trustValue}>{user?.trust_score} / 1000</Text>
        <Text style={styles.hint}>Reputation rank #{user?.reputation_rank}</Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14", padding: 20 },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#0B0F14" },
  card: { backgroundColor: "#161B22", borderRadius: 16, padding: 20, marginBottom: 16 },
  label: { color: "#8A93A3", fontSize: 14 },
  amountSecured: { color: "#D29922", fontSize: 32, fontWeight: "800", marginTop: 8 },
  amountReleased: { color: "#3FB950", fontSize: 32, fontWeight: "800", marginTop: 8 },
  trustValue: { color: "#fff", fontSize: 28, fontWeight: "800", marginTop: 8 },
  hint: { color: "#5B6470", fontSize: 12, marginTop: 6 },
});
