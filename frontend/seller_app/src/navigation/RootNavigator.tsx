import React from "react";
import { NavigationContainer } from "@react-navigation/native";
import { createNativeStackNavigator } from "@react-navigation/native-stack";

import { useAuth } from "@/context/AuthContext";
import LoginScreen from "@/screens/LoginScreen";
import DashboardScreen from "@/screens/DashboardScreen";
import ShipmentPrepScreen from "@/screens/ShipmentPrepScreen";
import EarningsScreen from "@/screens/EarningsScreen";
import RankingScreen from "@/screens/RankingScreen";

export type RootStackParamList = {
  Login: undefined;
  Dashboard: undefined;
  ShipmentPrep: { orderId: string };
  Earnings: undefined;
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
            <Stack.Screen name="ShipmentPrep" component={ShipmentPrepScreen} options={{ title: "Shipment Prep" }} />
            <Stack.Screen name="Earnings" component={EarningsScreen} options={{ title: "Earnings" }} />
            <Stack.Screen name="Ranking" component={RankingScreen} options={{ title: "Transaction Health" }} />
          </>
        )}
      </Stack.Navigator>
    </NavigationContainer>
  );
}
