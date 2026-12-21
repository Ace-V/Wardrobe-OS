import React, { useEffect, useState } from "react";
import { Alert, ScrollView, Text, TouchableOpacity, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { CheckCircle2, HardDrive, Server, WifiOff } from "lucide-react-native";

import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";

const CURRENCIES = ["INR", "USD", "EUR", "GBP"];

export function SettingsScreen() {
  const {
    serverUrl,
    defaultCurrency,
    connectionStatus,
    connectionError,
    serverInfo,
    saveServerUrl,
    clearServerUrl,
    saveDefaultCurrency,
    testConnection,
  } = useServer();

  const [urlInput, setUrlInput] = useState<string>(serverUrl);
  const [saving, setSaving] = useState<boolean>(false);

  useEffect(() => {
    setUrlInput(serverUrl);
  }, [serverUrl]);

  const handleSaveAndTest = async () => {
    setSaving(true);
    try {
      await saveServerUrl(urlInput);
    } catch (err) {
      Alert.alert(
        "Invalid URL",
        err instanceof Error ? err.message : "Enter a valid backend address."
      );
    } finally {
      setSaving(false);
    }
  };

  const handleClear = () => {
    Alert.alert(
      "Disconnect backend?",
      "This removes the saved laptop server URL from this device.",
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Disconnect",
          style: "destructive",
          onPress: () => void clearServerUrl(),
        },
      ]
    );
  };

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <ScrollView className="flex-1" contentContainerClassName="gap-5 px-5 pb-12 pt-3">
        <View>
          <Text className="text-2xl font-bold tracking-tight text-ink">
            Settings
          </Text>
          <Text className="mt-1 text-sm text-ink-secondary">
            Configure your local laptop backend and preferences.
          </Text>
        </View>

        {/* Connection status card */}
        <Card className="gap-4">
          <View className="flex-row items-center justify-between">
            <View className="flex-row items-center gap-2">
              <Server size={18} color={colors.ink} />
              <Text className="text-base font-semibold text-ink">
                Laptop Backend
              </Text>
            </View>
            {connectionStatus === "connected" ? (
              <View className="flex-row items-center gap-1 rounded-pill bg-status-availableBg px-2.5 py-1">
                <CheckCircle2 size={13} color={colors.success} />
                <Text className="text-[11px] font-semibold text-status-available">
                  Connected
                </Text>
              </View>
            ) : connectionStatus === "checking" ? (
              <Text className="text-xs font-medium text-ink-muted">
                Checking...
              </Text>
            ) : (
              <View className="flex-row items-center gap-1 rounded-pill bg-accent-soft px-2.5 py-1">
                <WifiOff size={13} color={colors.inkSecondary} />
                <Text className="text-[11px] font-semibold text-ink-secondary">
                  {connectionStatus === "unconfigured"
                    ? "Not Set"
                    : "Unreachable"}
                </Text>
              </View>
            )}
          </View>

          <Input
            label="Backend Server URL"
            value={urlInput}
            onChangeText={setUrlInput}
            placeholder="http://192.168.1.42:8000"
            autoCapitalize="none"
            autoCorrect={false}
            keyboardType="url"
            helperText="Use your laptop's local Wi-Fi IP address and port (do not use localhost on a phone)."
          />

          {connectionError ? (
            <View className="rounded-control border border-[#E6C3C3] bg-status-discardedBg p-3">
              <Text className="text-xs leading-4 text-status-discarded">
                {connectionError}
              </Text>
            </View>
          ) : null}

          {serverInfo ? (
            <View className="rounded-control bg-accent-soft px-3.5 py-2.5">
              <Text className="text-xs text-ink-secondary">
                Service: <Text className="font-semibold text-ink">{serverInfo.service}</Text>
              </Text>
              <Text className="mt-0.5 text-xs text-ink-secondary">
                Version: <Text className="font-semibold text-ink">{serverInfo.version}</Text> · DB:{" "}
                <Text className="font-semibold text-ink">{serverInfo.database}</Text>
              </Text>
            </View>
          ) : null}

          <View className="flex-row gap-2.5">
            <View className="flex-1">
              <Button
                label="Save & Test"
                onPress={() => void handleSaveAndTest()}
                loading={saving || connectionStatus === "checking"}
                fullWidth
              />
            </View>
            {serverUrl ? (
              <Button
                label="Retry"
                variant="outline"
                onPress={() => void testConnection()}
              />
            ) : null}
          </View>

          {serverUrl ? (
            <TouchableOpacity onPress={handleClear} className="items-center py-1">
              <Text className="text-xs font-medium text-status-discarded">
                Disconnect server
              </Text>
            </TouchableOpacity>
          ) : null}
        </Card>

        {/* Preferences */}
        <Card className="gap-3">
          <Text className="text-base font-semibold text-ink">Preferences</Text>
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Default Currency
          </Text>
          <View className="flex-row flex-wrap gap-2">
            {CURRENCIES.map((code) => {
              const active = defaultCurrency === code;
              return (
                <TouchableOpacity
                  key={code}
                  onPress={() => void saveDefaultCurrency(code)}
                  className={`rounded-pill border px-4 py-2 ${
                    active
                      ? "border-ink bg-ink"
                      : "border-border-subtle bg-surface"
                  }`}
                >
                  <Text
                    className={`text-xs font-semibold ${
                      active ? "text-white" : "text-ink-secondary"
                    }`}
                  >
                    {code}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>
        </Card>

        {/* Future Backup Settings */}
        <Card className="gap-2">
          <View className="flex-row items-center gap-2">
            <HardDrive size={17} color={colors.inkSecondary} />
            <Text className="text-base font-semibold text-ink">
              Backup & Storage
            </Text>
          </View>
          <Text className="text-xs leading-5 text-ink-secondary">
            All original photos and your SQLite database live locally on your
            laptop. One-tap snapshot backups and export tools will be available
            in a future update.
          </Text>
        </Card>
      </ScrollView>
    </SafeAreaView>
  );
}
