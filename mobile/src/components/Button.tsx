import React from "react";
import { ActivityIndicator, Pressable, Text } from "react-native";

import { colors } from "../theme/tokens";

interface ButtonProps {
  label: string;
  onPress: () => void;
  variant?: "primary" | "secondary" | "outline" | "danger";
  loading?: boolean;
  disabled?: boolean;
  fullWidth?: boolean;
  icon?: React.ReactNode;
}

export function Button({
  label,
  onPress,
  variant = "primary",
  loading = false,
  disabled = false,
  fullWidth = false,
  icon,
}: ButtonProps) {
  const isDisabled = disabled || loading;

  const containerClass = {
    primary: "bg-ink border border-ink",
    secondary: "bg-accent-soft border border-border-subtle",
    outline: "bg-surface border border-border-strong",
    danger: "bg-status-discardedBg border border-[#E6C3C3]",
  }[variant];

  const textClass = {
    primary: "text-white",
    secondary: "text-ink",
    outline: "text-ink",
    danger: "text-status-discarded",
  }[variant];

  const spinnerColor = variant === "primary" ? "#FFFFFF" : colors.ink;

  return (
    <Pressable
      onPress={onPress}
      disabled={isDisabled}
      className={`flex-row items-center justify-center rounded-control px-5 py-3.5 ${containerClass} ${
        fullWidth ? "w-full" : ""
      } ${isDisabled ? "opacity-50" : "active:opacity-80"}`}
    >
      {loading ? (
        <ActivityIndicator size="small" color={spinnerColor} />
      ) : (
        <>
          {icon ? <>{icon}</> : null}
          <Text
            className={`text-sm font-semibold tracking-wide ${textClass} ${
              icon ? "ml-2" : ""
            }`}
          >
            {label}
          </Text>
        </>
      )}
    </Pressable>
  );
}
