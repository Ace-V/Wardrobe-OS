import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";

import { ApiClientError, WardrobeApiClient } from "../api/client";
import type { HealthResponse } from "../types/api";
import { isValidServerUrl, normalizeBaseUrl } from "../utils/format";

const STORAGE_KEY_SERVER_URL = "@wardrobeos/server_url";
const STORAGE_KEY_CURRENCY = "@wardrobeos/default_currency";

export type ConnectionStatus =
  | "unconfigured"
  | "checking"
  | "connected"
  | "unreachable";

interface ServerContextValue {
  serverUrl: string;
  defaultCurrency: string;
  connectionStatus: ConnectionStatus;
  connectionError: string | null;
  serverInfo: HealthResponse | null;
  isHydrated: boolean;
  apiClient: WardrobeApiClient;
  saveServerUrl: (rawUrl: string) => Promise<void>;
  clearServerUrl: () => Promise<void>;
  saveDefaultCurrency: (currency: string) => Promise<void>;
  testConnection: (overrideUrl?: string) => Promise<boolean>;
}

const ServerContext = createContext<ServerContextValue | undefined>(undefined);

export function ServerProvider({ children }: { children: React.ReactNode }) {
  const [serverUrl, setServerUrl] = useState<string>("");
  const [defaultCurrency, setDefaultCurrency] = useState<string>("INR");
  const [connectionStatus, setConnectionStatus] =
    useState<ConnectionStatus>("unconfigured");
  const [connectionError, setConnectionError] = useState<string | null>(null);
  const [serverInfo, setServerInfo] = useState<HealthResponse | null>(null);
  const [isHydrated, setIsHydrated] = useState<boolean>(false);

  const testConnection = useCallback(
    async (overrideUrl?: string): Promise<boolean> => {
      const target = normalizeBaseUrl(overrideUrl ?? serverUrl);
      if (!target) {
        setConnectionStatus("unconfigured");
        setConnectionError(null);
        setServerInfo(null);
        return false;
      }
      if (!isValidServerUrl(target)) {
        setConnectionStatus("unreachable");
        setConnectionError(
          "Please enter a valid http:// or https:// address (e.g. http://192.168.1.42:8000)."
        );
        setServerInfo(null);
        return false;
      }

      setConnectionStatus("checking");
      setConnectionError(null);

      try {
        const probeClient = new WardrobeApiClient(target);
        const health = await probeClient.checkHealth();
        setServerInfo(health);
        if (health.status === "ok" && health.database === "ok") {
          setConnectionStatus("connected");
          return true;
        }
        setConnectionStatus("unreachable");
        setConnectionError("Backend responded, but database status is degraded.");
        return false;
      } catch (error) {
        setServerInfo(null);
        setConnectionStatus("unreachable");
        setConnectionError(
          error instanceof ApiClientError
            ? error.message
            : "Could not reach the laptop backend."
        );
        return false;
      }
    },
    [serverUrl]
  );

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const [savedUrl, savedCurrency] = await Promise.all([
          AsyncStorage.getItem(STORAGE_KEY_SERVER_URL),
          AsyncStorage.getItem(STORAGE_KEY_CURRENCY),
        ]);
        if (!mounted) {
          return;
        }
        if (savedCurrency) {
          setDefaultCurrency(savedCurrency);
        }
        if (savedUrl) {
          const normalized = normalizeBaseUrl(savedUrl);
          setServerUrl(normalized);
          void testConnection(normalized);
        }
      } finally {
        if (mounted) {
          setIsHydrated(true);
        }
      }
    })();
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const saveServerUrl = useCallback(
    async (rawUrl: string) => {
      const normalized = normalizeBaseUrl(rawUrl);
      if (!isValidServerUrl(normalized)) {
        throw new Error(
          "Enter a valid backend URL including port, e.g. http://192.168.1.42:8000"
        );
      }
      setServerUrl(normalized);
      await AsyncStorage.setItem(STORAGE_KEY_SERVER_URL, normalized);
      await testConnection(normalized);
    },
    [testConnection]
  );

  const clearServerUrl = useCallback(async () => {
    setServerUrl("");
    setServerInfo(null);
    setConnectionError(null);
    setConnectionStatus("unconfigured");
    await AsyncStorage.removeItem(STORAGE_KEY_SERVER_URL);
  }, []);

  const saveDefaultCurrency = useCallback(async (currency: string) => {
    const normalized = currency.trim().toUpperCase().slice(0, 3) || "INR";
    setDefaultCurrency(normalized);
    await AsyncStorage.setItem(STORAGE_KEY_CURRENCY, normalized);
  }, []);

  const apiClient = useMemo(() => new WardrobeApiClient(serverUrl), [serverUrl]);

  const value = useMemo<ServerContextValue>(
    () => ({
      serverUrl,
      defaultCurrency,
      connectionStatus,
      connectionError,
      serverInfo,
      isHydrated,
      apiClient,
      saveServerUrl,
      clearServerUrl,
      saveDefaultCurrency,
      testConnection,
    }),
    [
      serverUrl,
      defaultCurrency,
      connectionStatus,
      connectionError,
      serverInfo,
      isHydrated,
      apiClient,
      saveServerUrl,
      clearServerUrl,
      saveDefaultCurrency,
      testConnection,
    ]
  );

  return (
    <ServerContext.Provider value={value}>{children}</ServerContext.Provider>
  );
}

export function useServer(): ServerContextValue {
  const ctx = useContext(ServerContext);
  if (!ctx) {
    throw new Error("useServer must be used within a ServerProvider.");
  }
  return ctx;
}
