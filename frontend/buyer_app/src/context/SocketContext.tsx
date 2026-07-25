import React, { createContext, useContext, useEffect, useRef } from "react";
import { Alert } from "react-native";
import { io, Socket } from "socket.io-client";

import { API_BASE_URL, tokenStorage } from "@/api/client";
import { useAuth } from "@/context/AuthContext";

const SocketContext = createContext<Socket | null>(null);

export function SocketProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const socketRef = useRef<Socket | null>(null);

  useEffect(() => {
    if (!user) {
      socketRef.current?.disconnect();
      socketRef.current = null;
      return;
    }

    let cancelled = false;

    (async () => {
      const token = await tokenStorage.getAccessToken();
      if (cancelled || !token) return;

      const socket = io(API_BASE_URL, {
        transports: ["websocket"],
        auth: { token },
      });

      // Flow E: server-side dwell-time detection (Cancel button, Return
      // Policy) surfaces here as a proactive nudge rather than the app
      // polling for it.
      socket.on("proactive_support_popup", (payload: { message: string }) => {
        Alert.alert("Need a hand?", payload.message);
      });
      socket.on("faq_bubble", (payload: { message: string }) => {
        Alert.alert("Quick answer", payload.message);
      });

      socketRef.current = socket;
    })();

    return () => {
      cancelled = true;
      socketRef.current?.disconnect();
      socketRef.current = null;
    };
  }, [user?.id]);

  return <SocketContext.Provider value={socketRef.current}>{children}</SocketContext.Provider>;
}

export function useSocket(): Socket | null {
  return useContext(SocketContext);
}
