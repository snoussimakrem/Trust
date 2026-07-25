import React, { useEffect, useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { RankingFile } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "Ranking">;

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.statRow}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={styles.statValue}>{value}</Text>
    </View>
  );
}

export default function RankingScreen({ route }: Props) {
  const { orderId } = route.params;
  const [ranking, setRanking] = useState<RankingFile | null>(null);
  const [loading, setLoading] = useState(true);
  const [notReady, setNotReady] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const { data } = await apiClient.get<RankingFile>(`/api/analytics/ranking/${orderId}`);
        setRanking(data);
      } catch {
        setNotReady(true);
      } finally {
        setLoading(false);
      }
    })();
  }, [orderId]);

  if (loading) {
    return (
      <SafeAreaView style={styles.centered}>
        <ActivityIndicator color="#2F81F7" />
      </SafeAreaView>
    );
  }

  if (notReady || !ranking) {
    return (
      <SafeAreaView style={styles.centered}>
        <Text style={styles.hint}>
          Your Transaction Health Score is computed 24 hours after completion. Check back soon.
        </Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.percentile}>Top {100 - ranking.compared_to_peers_percentile}%</Text>
      <Text style={styles.percentileCaption}>of comparable transactions from this seller</Text>

      <View style={styles.card}>
        <Stat label="Product Match Score" value={ranking.product_rank_score.toFixed(1)} />
        <Stat label="Seller Reliability" value={`${ranking.seller_reliability_score.toFixed(1)}%`} />
        <Stat label="Your Trust Score" value={ranking.buyer_trust_score.toFixed(1)} />
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14", padding: 20 },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#0B0F14", padding: 24 },
  hint: { color: "#8A93A3", textAlign: "center" },
  percentile: { color: "#fff", fontSize: 40, fontWeight: "800", textAlign: "center", marginTop: 24 },
  percentileCaption: { color: "#8A93A3", textAlign: "center", marginTop: 4 },
  card: { backgroundColor: "#161B22", borderRadius: 16, padding: 20, marginTop: 32 },
  statRow: { flexDirection: "row", justifyContent: "space-between", paddingVertical: 10 },
  statLabel: { color: "#8A93A3" },
  statValue: { color: "#fff", fontWeight: "700" },
});
