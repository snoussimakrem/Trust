import React from "react";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";

import { useAuth } from "@/context/AuthContext";
import LoginScreen from "@/screens/LoginScreen";
import DashboardScreen from "@/screens/DashboardScreen";
import OrderDetailScreen from "@/screens/OrderDetailScreen";
import QRDisplayScreen from "@/screens/QRDisplayScreen";
import UnboxingCameraScreen from "@/screens/UnboxingCameraScreen";
import AIResultScreen from "@/screens/AIResultScreen";
import RankingScreen from "@/screens/RankingScreen";

export type RootStackParamList = {
  Login: undefined;
  Dashboard: undefined;
  OrderDetail: { orderId: string };
  QRDisplay: { orderId: string };
  UnboxingCamera: { orderId: string };
  AIResult: { orderId: string };
  Ranking: { orderId: string };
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
            <Stack.Screen name="Dashboard" component={DashboardScreen} options={{ title: "My Orders" }} />
            <Stack.Screen name="OrderDetail" component={OrderDetailScreen} options={{ title: "Order" }} />
            <Stack.Screen
              name="QRDisplay"
              component={QRDisplayScreen}
              options={{ title: "Handoff QR", headerStyle: { backgroundColor: "#000" }, headerTintColor: "#fff" }}
            />
            <Stack.Screen name="UnboxingCamera" component={UnboxingCameraScreen} options={{ title: "Unboxing Check" }} />
            <Stack.Screen name="AIResult" component={AIResultScreen} options={{ title: "Verification Result" }} />
            <Stack.Screen name="Ranking" component={RankingScreen} options={{ title: "Transaction Health" }} />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}
