import React, { useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { CameraView, useCameraPermissions } from "expo-camera";
import { SafeAreaView } from "react-native-safe-area-context";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient } from "@/api/client";
import { VerificationResponse } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "UnboxingCamera">;

export default function UnboxingCameraScreen({ route, navigation }: Props) {
  const { orderId } = route.params;
  const [permission, requestPermission] = useCameraPermissions();
  const cameraRef = useRef<CameraView>(null);
  const [photoUri, setPhotoUri] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!permission) return null;

  if (!permission.granted) {
    return (
      <SafeAreaView style={styles.centered}>
        <Text style={styles.permissionText}>We need camera access to verify your delivery.</Text>
        <Pressable style={styles.primaryButton} onPress={requestPermission}>
          <Text style={styles.primaryButtonText}>Grant Camera Access</Text>
        </Pressable>
      </SafeAreaView>
    );
  }

  const takePhoto = async () => {
    const photo = await cameraRef.current?.takePictureAsync({ quality: 0.85 });
    if (photo) setPhotoUri(photo.uri);
  };

  const analyze = async () => {
    if (!photoUri) return;
    setAnalyzing(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append("image", {
        uri: photoUri,
        name: "unboxing.jpg",
        type: "image/jpeg",
      } as any);

      await apiClient.post<VerificationResponse>(`/api/orders/${orderId}/verify`, formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });

      navigation.replace("AIResult", { orderId });
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "AI analysis failed. Please try again.");
    } finally {
      setAnalyzing(false);
    }
  };

  if (photoUri) {
    return (
      <SafeAreaView style={styles.container}>
        <View style={styles.previewWrapper}>
          <View style={styles.previewImage}>
            <Text style={styles.previewNote}>Photo captured — ready to analyze</Text>
          </View>
        </View>
        {error && <Text style={styles.error}>{error}</Text>}
        <View style={styles.actionsRow}>
          <Pressable style={styles.secondaryButton} onPress={() => setPhotoUri(null)} disabled={analyzing}>
            <Text style={styles.secondaryButtonText}>Retake</Text>
          </Pressable>
          <Pressable style={styles.primaryButton} onPress={analyze} disabled={analyzing}>
            {analyzing ? <ActivityIndicator color="#fff" /> : <Text style={styles.primaryButtonText}>AI Analyze</Text>}
          </Pressable>
        </View>
      </SafeAreaView>
    );
  }

  return (
    <View style={styles.container}>
      <CameraView ref={cameraRef} style={StyleSheet.absoluteFill} facing="back" />
      <View style={styles.overlay} pointerEvents="none">
        <View style={styles.guideBox} />
        <Text style={styles.guideText}>Center the unboxed product inside the frame</Text>
      </View>
      <SafeAreaView style={styles.captureRow} edges={["bottom"]}>
        <Pressable style={styles.captureButton} onPress={takePhoto} />
      </SafeAreaView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#000" },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, backgroundColor: "#0B0F14" },
  permissionText: { color: "#fff", textAlign: "center", marginBottom: 20, fontSize: 16 },
  overlay: { flex: 1, alignItems: "center", justifyContent: "center" },
  guideBox: {
    width: "78%",
    aspectRatio: 1,
    borderWidth: 3,
    borderColor: "#2F81F7",
    borderRadius: 20,
    borderStyle: "dashed",
  },
  guideText: { color: "#fff", marginTop: 16, fontSize: 14, backgroundColor: "#00000088", padding: 8, borderRadius: 8 },
  captureRow: { position: "absolute", bottom: 24, left: 0, right: 0, alignItems: "center" },
  captureButton: {
    width: 76,
    height: 76,
    borderRadius: 38,
    backgroundColor: "#fff",
    borderWidth: 4,
    borderColor: "#2F81F7",
  },
  previewWrapper: { flex: 1, alignItems: "center", justifyContent: "center" },
  previewImage: { width: "80%", aspectRatio: 1, backgroundColor: "#161B22", borderRadius: 16, alignItems: "center", justifyContent: "center" },
  previewNote: { color: "#8A93A3" },
  error: { color: "#FF6B6B", textAlign: "center", marginBottom: 12 },
  actionsRow: { flexDirection: "row", gap: 12, padding: 20 },
  primaryButton: { flex: 1, backgroundColor: "#2F81F7", borderRadius: 14, paddingVertical: 16, alignItems: "center" },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
  secondaryButton: { flex: 1, backgroundColor: "#161B22", borderRadius: 14, paddingVertical: 16, alignItems: "center" },
  secondaryButtonText: { color: "#8A93A3", fontWeight: "600" },
});
