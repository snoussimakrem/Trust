import React from "react";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";

import { useAuth } from "@/context/AuthContext";
import LoginScreen from "@/screens/LoginScreen";
import RouteViewScreen from "@/screens/RouteViewScreen";
import ScanQRScreen from "@/screens/ScanQRScreen";
import HandoffConfirmationScreen from "@/screens/HandoffConfirmationScreen";

export type RootStackParamList = {
  Login: undefined;
  RouteView: undefined;
  ScanQR: { orderId: string };
  HandoffConfirmation: { orderId: string; buyerName: string };
};

const Stack = createNativeStackNavigator<RootStackParamList>();

export default function RootNavigator() {
  const { user, isLoading } = useAuth();

  if (isLoading) return null;

  return (
    <NavigationContainer>
      <Stack.Navigator screenOptions={{ headerBackTitle: "" }}>
        {!user ? (
          <Stack.Screen name="Login" component={LoginScreen} options={{ headerShown: false }} />
        ) : (
          <>
            <Stack.Screen name="RouteView" component={RouteViewScreen} options={{ title: "My Route" }} />
            <Stack.Screen name="ScanQR" component={ScanQRScreen} options={{ title: "Scan Handoff QR" }} />
            <Stack.Screen
              name="HandoffConfirmation"
              component={HandoffConfirmationScreen}
              options={{ title: "Handoff Confirmed", headerBackVisible: false }}
            />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}
