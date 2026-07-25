import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "HandoffConfirmation">;

export default function HandoffConfirmationScreen({ route, navigation }: Props) {
  const { orderId, buyerName } = route.params;

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.checkCircle}>
        <Text style={styles.checkMark}>✓</Text>
      </View>
      <Text style={styles.title}>Handoff Confirmed</Text>
      <Text style={styles.buyerName}>{buyerName}</Text>
      <Text style={styles.orderId}>Order #{orderId.slice(0, 8)}</Text>

      <Pressable style={styles.primaryButton} onPress={() => navigation.popToTop()}>
        <Text style={styles.primaryButtonText}>Back to Route</Text>
      </Pressable>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14", alignItems: "center", justifyContent: "center", padding: 24 },
  checkCircle: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: "#123524",
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 24,
  },
  checkMark: { color: "#3FB950", fontSize: 48, fontWeight: "800" },
  title: { color: "#fff", fontSize: 24, fontWeight: "800" },
  buyerName: { color: "#C9D1D9", fontSize: 18, marginTop: 12 },
  orderId: { color: "#8A93A3", fontSize: 14, marginTop: 4 },
  primaryButton: { backgroundColor: "#2F81F7", borderRadius: 14, paddingVertical: 16, paddingHorizontal: 32, marginTop: 40 },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
});
