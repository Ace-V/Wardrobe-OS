import React from "react";
import { Text, TextInput, View, type TextInputProps } from "react-native";

import { colors } from "../theme/tokens";

interface InputProps extends TextInputProps {
  label?: string;
  helperText?: string;
  error?: string;
}

export function Input({
  label,
  helperText,
  error,
  className = "",
  ...rest
}: InputProps) {
  return (
    <View className="gap-1.5">
      {label ? (
        <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
          {label}
        </Text>
      ) : null}
      <TextInput
        placeholderTextColor={colors.inkMuted}
        className={`rounded-control border bg-surface px-3.5 py-3 text-sm text-ink ${
          error ? "border-status-discarded" : "border-border-subtle"
        } ${className}`}
        {...rest}
      />
      {error ? (
        <Text className="text-xs text-status-discarded">{error}</Text>
      ) : helperText ? (
        <Text className="text-xs text-ink-muted">{helperText}</Text>
      ) : null}
    </View>
  );
}
