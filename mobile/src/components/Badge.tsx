import React from "react";
import { Text, View } from "react-native";

import { availabilityMeta } from "../theme/tokens";

interface BadgeProps {
  label: string;
  color?: string;
  backgroundColor?: string;
}

export function Badge({
  label,
  color = "#141413",
  backgroundColor = "#F1F0EC",
}: BadgeProps) {
  return (
    <View
      className="self-start rounded-pill px-2.5 py-1"
      style={{ backgroundColor }}
    >
      <Text className="text-[11px] font-medium tracking-wide" style={{ color }}>
        {label}
      </Text>
    </View>
  );
}

export function AvailabilityBadge({ status }: { status: string }) {
  const meta = availabilityMeta[status] ?? {
    label: status,
    color: "#57554F",
    bg: "#F1F0EC",
  };
  return <Badge label={meta.label} color={meta.color} backgroundColor={meta.bg} />;
}
