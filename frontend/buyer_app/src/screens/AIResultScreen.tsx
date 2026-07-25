import React, { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { AIAnalysisResult, Dispute } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "AIResult">;

const RELEASE_THRESHOLD = 85;

function gaugeColor(pct: number) {
  if (pct >= RELEASE_THRESHOLD) return "#3FB950";
  if (pct >= 60) return "#D29922";
  return "#F85149";
}

export default function AIResultScreen({ route, navigation }: Props) {
  const { orderId } = route.params;
  const [result, setResult] = useState<AIAnalysisResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [complaint, setComplaint] = useState("");
  const [dispute, setDispute] = useState<Dispute | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await apiClient.get(`/api/orders/${orderId}/verification-result`);
      setResult(data.ai_analysis_result);
    } catch {
      // no verification recorded yet
    } finally {
      setLoading(false);
    }
  }, [orderId]);

  useEffect(() => {
    load();
  }, [load]);

  const requestSolution = async () => {
    if (!complaint.trim()) return;
    setSubmitting(true);
    setError(null);
    try {
      const { data } = await apiClient.post<Dispute>(`/api/orders/${orderId}/dispute-ai`, {
        order_id: orderId,
        complaint_description: complaint.trim(),
      });
      setDispute(data);
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not reach the AI negotiation service.");
    } finally {
      setSubmitting(false);
    }
  };

  const acceptSolution = async () => {
    if (!dispute) return;
    setSubmitting(true);
    try {
      await apiClient.put(`/api/orders/${orderId}/dispute/accept-solution`, { dispute_id: dispute.id });
      navigation.replace("OrderDetail", { orderId });
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Could not finalize the settlement.");
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <SafeAreaView style={styles.centered}>
        <ActivityIndicator color="#2F81F7" />
      </SafeAreaView>
    );
  }

  if (!result) {
    return (
      <SafeAreaView style={styles.centered}>
        <Text style={styles.hint}>No verification result yet.</Text>
      </SafeAreaView>
    );
  }

  const passed = result.match_percentage >= RELEASE_THRESHOLD;

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.gaugeTrack}>
          <View
            style={[
              styles.gaugeFill,
              { width: `${result.match_percentage}%`, backgroundColor: gaugeColor(result.match_percentage) },
            ]}
          />
        </View>
        <Text style={[styles.matchPercent, { color: gaugeColor(result.match_percentage) }]}>
          {result.match_percentage}% Match
        </Text>

        {passed ? (
          <Text style={styles.successText}>✅ Verified — funds have been released to the seller.</Text>
        ) : (
          <>
            <Text style={styles.warningText}>⚠️ The AI flagged a possible mismatch.</Text>
            {result.discrepancy_notes.map((note, i) => (
              <Text key={i} style={styles.note}>• {note}</Text>
            ))}

            {!dispute ? (
              <>
                <TextInput
                  style={styles.input}
                  placeholder="Describe what's wrong with the item…"
                  placeholderTextColor="#5B6470"
                  value={complaint}
                  onChangeText={setComplaint}
                  multiline
                />
                <Pressable style={styles.primaryButton} onPress={requestSolution} disabled={submitting}>
                  {submitting ? (
                    <ActivityIndicator color="#fff" />
                  ) : (
                    <Text style={styles.primaryButtonText}>Get AI-Suggested Resolution</Text>
                  )}
                </Pressable>
              </>
            ) : (
              <View style={styles.proposalCard}>
                <Text style={styles.proposalTitle}>AI-Suggested Resolution</Text>
                <Text style={styles.proposalSummary}>{dispute.proposed_solution?.summary}</Text>
                {dispute.proposed_solution?.suggested_partial_refund != null && (
                  <Text style={styles.proposalDetail}>
                    Suggested refund: {dispute.proposed_solution.suggested_partial_refund}%
                  </Text>
                )}
                {dispute.proposed_solution?.return_required && (
                  <Text style={styles.proposalDetail}>Return required</Text>
                )}
                {dispute.proposed_solution?.replacement_offered && (
                  <Text style={styles.proposalDetail}>Replacement offered</Text>
                )}

                <View style={styles.actionsRow}>
                  <Pressable style={styles.secondaryButton} onPress={() => setDispute(null)} disabled={submitting}>
                    <Text style={styles.secondaryButtonText}>Reject</Text>
                  </Pressable>
                  <Pressable style={styles.primaryButton} onPress={acceptSolution} disabled={submitting}>
                    {submitting ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>Accept</Text>}
                  </Pressable>
                </View>
              </View>
            )}
          </>
        )}

        {error && <Text style={styles.errorText}>{error}</Text>}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#0B0F14" },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: "#0B0F14" },
  scroll: { padding: 20 },
  hint: { color: "#8A93A3" },
  gaugeTrack: { height: 14, borderRadius: 7, backgroundColor: "#161B22", overflow: "hidden", marginTop: 12 },
  gaugeFill: { height: "100%", borderRadius: 7 },
  matchPercent: { fontSize: 32, fontWeight: "800", textAlign: "center", marginTop: 16 },
  successText: { color: "#3FB950", fontSize: 16, textAlign: "center", marginTop: 24 },
  warningText: { color: "#D29922", fontSize: 16, fontWeight: "600", marginTop: 24 },
  note: { color: "#8A93A3", marginTop: 6 },
  input: {
    backgroundColor: "#161B22",
    color: "#fff",
    borderRadius: 12,
    padding: 14,
    marginTop: 20,
    minHeight: 90,
    textAlignVertical: "top",
  },
  primaryButton: { flex: 1, backgroundColor: "#2F81F7", borderRadius: 14, paddingVertical: 16, alignItems: "center", marginTop: 12 },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
  secondaryButton: { flex: 1, backgroundColor: "#1F2733", borderRadius: 14, paddingVertical: 16, alignItems: "center", marginTop: 12 },
  secondaryButtonText: { color: "#8A93A3", fontWeight: "600" },
  proposalCard: { backgroundColor: "#161B22", borderRadius: 16, padding: 16, marginTop: 20 },
  proposalTitle: { color: "#fff", fontWeight: "700", fontSize: 16 },
  proposalSummary: { color: "#C9D1D9", marginTop: 8 },
  proposalDetail: { color: "#8A93A3", marginTop: 6 },
  actionsRow: { flexDirection: "row", gap: 12 },
  errorText: { color: "#FF6B6B", textAlign: "center", marginTop: 16 },
});
