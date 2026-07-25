import React, { useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { CameraView, useCameraPermissions, BarcodeScanningResult } from "expo-camera";
import * as Location from "expo-location";
import { SafeAreaView } from "react-native-safe-area-context";
import type { NativeStackScreenProps } from "@react-navigation/native-stack";

import { apiClient, newIdempotencyKey } from "@/api/client";
import { OrderDetail, QRScanResult } from "@/api/types";
import { RootStackParamList } from "@/navigation/RootNavigator";

type Props = NativeStackScreenProps<RootStackParamList, "ScanQR">;

export default function ScanQRScreen({ route, navigation }: Props) {
  const { orderId } = route.params;
  const [cameraPermission, requestCameraPermission] = useCameraPermissions();
  const [locationGranted, setLocationGranted] = useState<boolean | null>(null);
  const [order, setOrder] = useState<OrderDetail | null>(null);
  const [processing, setProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scannedRef = useRef(false);

  useEffect(() => {
    (async () => {
      const { status } = await Location.requestForegroundPermissionsAsync();
      setLocationGranted(status === "granted");
    })();
  }, []);

  useEffect(() => {
    apiClient.get<OrderDetail>(`/api/orders/${orderId}`).then(({ data }) => setOrder(data));
  }, [orderId]);

  if (!cameraPermission || locationGranted === null) return null;

  if (!cameraPermission.granted || !locationGranted) {
    return (
      <SafeAreaView style={styles.centered}>
        <Text style={styles.permissionText}>Camera and GPS access are both required to confirm a handoff.</Text>
        {!cameraPermission.granted && (
          <Pressable style={styles.primaryButton} onPress={requestCameraPermission}>
            <Text style={styles.primaryButtonText}>Grant Camera Access</Text>
          </Pressable>
        )}
      </SafeAreaView>
    );
  }

  const onBarcodeScanned = async (result: BarcodeScanningResult) => {
    if (scannedRef.current || processing) return;
    scannedRef.current = true;
    setProcessing(true);
    setError(null);

    try {
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });

      const { data } = await apiClient.put<QRScanResult>(
        "/api/delivery/scan-qr",
        {
          order_id: orderId,
          scanned_payload: result.data,
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        },
        { headers: { "Idempotency-Key": newIdempotencyKey() } }
      );

      if (data.success) {
        navigation.replace("HandoffConfirmation", { orderId, buyerName: order?.buyer?.full_name ?? "Buyer" });
      } else {
        setError(data.message);
        scannedRef.current = false;
      }
    } catch (err: any) {
      setError(err?.response?.data?.detail ?? "Scan failed. Please try again.");
      scannedRef.current = false;
    } finally {
      setProcessing(false);
    }
  };

  return (
    <View style={styles.container}>
      <CameraView
        style={StyleSheet.absoluteFill}
        facing="back"
        barcodeScannerSettings={{ barcodeTypes: ["qr"] }}
        onBarcodeScanned={onBarcodeScanned}
      />
      <View style={styles.overlay} pointerEvents="none">
        <View style={styles.frame} />
        <Text style={styles.hint}>
          {order ? `Scanning QR for ${order.product_title}` : "Point the camera at the buyer's QR code"}
        </Text>
      </View>

      {processing && (
        <View style={styles.processingOverlay}>
          <ActivityIndicator color="#fff" size="large" />
        </View>
      )}

      {error && (
        <View style={styles.errorBanner}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#000" },
  centered: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, backgroundColor: "#0B0F14" },
  permissionText: { color: "#fff", textAlign: "center", marginBottom: 20, fontSize: 16 },
  overlay: { flex: 1, alignItems: "center", justifyContent: "center" },
  frame: { width: "72%", aspectRatio: 1, borderWidth: 3, borderColor: "#2F81F7", borderRadius: 16 },
  hint: { color: "#fff", marginTop: 16, backgroundColor: "#00000088", padding: 8, borderRadius: 8, fontSize: 13 },
  processingOverlay: { ...StyleSheet.absoluteFillObject, backgroundColor: "#00000099", alignItems: "center", justifyContent: "center" },
  errorBanner: { position: "absolute", bottom: 32, left: 20, right: 20, backgroundColor: "#3B1414", borderRadius: 12, padding: 14 },
  errorText: { color: "#FF6B6B", textAlign: "center" },
  primaryButton: { backgroundColor: "#2F81F7", borderRadius: 12, paddingVertical: 14, paddingHorizontal: 20, marginTop: 12 },
  primaryButtonText: { color: "#fff", fontWeight: "700" },
});
