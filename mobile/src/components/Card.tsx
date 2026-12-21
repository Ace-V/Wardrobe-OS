import React from "react";
import { View, type ViewProps } from "react-native";

interface CardProps extends ViewProps {
  padded?: boolean;
}

export function Card({
  children,
  padded = true,
  className = "",
  ...rest
}: CardProps) {
  return (
    <View
      className={`rounded-card border border-border-subtle bg-surface ${
        padded ? "p-4" : ""
      } ${className}`}
      {...rest}
    >
      {children}
    </View>
  );
}
