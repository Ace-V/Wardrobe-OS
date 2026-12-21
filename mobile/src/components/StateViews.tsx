import React from "react";
import { ActivityIndicator, Pressable, Text, View } from "react-native";
import { AlertCircle, Shirt, WifiOff } from "lucide-react-native";

import { colors } from "../theme/tokens";
import { Button } from "./Button";

export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <View className="flex-1 items-center justify-center bg-canvas px-8 py-16">
      <ActivityIndicator size="small" color={colors.ink} />
      <Text className="mt-3 text-sm text-ink-secondary">{message}</Text>
    </View>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  onRetry,
  actionLabel = "Try Again",
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
  actionLabel?: string;
}) {
  return (
    <View className="flex-1 items-center justify-center bg-canvas px-8 py-16">
      <View className="mb-4 h-12 w-12 items-center justify-center rounded-pill bg-status-discardedBg">
        <AlertCircle size={22} color={colors.danger} />
      </View>
      <Text className="text-center text-base font-semibold text-ink">{title}</Text>
      <Text className="mt-1.5 text-center text-sm leading-5 text-ink-secondary">
        {message}
      </Text>
      {onRetry ? (
        <View className="mt-5">
          <Button label={actionLabel} onPress={onRetry} variant="outline" />
        </View>
      ) : null}
    </View>
  );
}

export function EmptyState({
  title,
  message,
  actionLabel,
  onAction,
  icon,
}: {
  title: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
}) {
  return (
    <View className="items-center justify-center px-8 py-14">
      <View className="mb-4 h-12 w-12 items-center justify-center rounded-pill bg-accent-soft">
        {icon ?? <Shirt size={22} color={colors.inkSecondary} />}
      </View>
      <Text className="text-center text-base font-semibold text-ink">{title}</Text>
      <Text className="mt-1.5 text-center text-sm leading-5 text-ink-secondary">
        {message}
      </Text>
      {actionLabel && onAction ? (
        <View className="mt-5">
          <Button label={actionLabel} onPress={onAction} />
        </View>
      ) : null}
    </View>
  );
}

export function ConnectionBanner({
  status,
  onPress,
}: {
  status: "unconfigured" | "unreachable";
  onPress: () => void;
}) {
  const isUnconfigured = status === "unconfigured";
  return (
    <Pressable
      onPress={onPress}
      className="mx-5 mb-4 flex-row items-center rounded-control border border-border-subtle bg-accent-soft px-4 py-3 active:opacity-80"
    >
      <WifiOff size={18} color={colors.inkSecondary} />
      <View className="ml-3 flex-1">
        <Text className="text-xs font-semibold text-ink">
          {isUnconfigured
            ? "Connect your laptop backend"
            : "Laptop backend unreachable"}
        </Text>
        <Text className="mt-0.5 text-xs text-ink-secondary">
          {isUnconfigured
            ? "Tap to enter your laptop's Wi-Fi URL in Settings."
            : "Check Wi-Fi & server status, or tap to reconfigure."}
        </Text>
      </View>
    </Pressable>
  );
}
