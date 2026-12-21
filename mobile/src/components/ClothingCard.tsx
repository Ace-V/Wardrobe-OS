import React from "react";
import { Pressable, Text, View } from "react-native";

import type { ClothingItemSummary } from "../types/api";
import { formatPrice } from "../utils/format";
import { AvailabilityBadge } from "./Badge";
import { WardrobeImage } from "./WardrobeImage";

interface ClothingCardProps {
  item: ClothingItemSummary;
  serverUrl: string;
  onPress: () => void;
  compact?: boolean;
}

export function ClothingCard({
  item,
  serverUrl,
  onPress,
  compact = false,
}: ClothingCardProps) {
  return (
    <Pressable
      onPress={onPress}
      className={`overflow-hidden rounded-card border border-border-subtle bg-surface active:opacity-90 ${
        compact ? "w-44" : "flex-1"
      }`}
    >
      <View
        className={`w-full items-center justify-center bg-[#F3F2EE] ${
          compact ? "h-52" : "aspect-[3/4]"
        }`}
      >
        <WardrobeImage
          imageId={item.primary_image?.id}
          serverUrl={serverUrl}
          mediaPath={item.primary_image?.thumbnail_url}
          version={item.primary_image?.uploaded_at}
          resizeMode="cover"
          fallbackIconSize={30}
        />
      </View>

      <View className="gap-1 p-3">
        <Text
          numberOfLines={1}
          className="text-[10px] font-semibold uppercase tracking-wider text-ink-muted"
        >
          {item.category.name}
          {item.brand ? ` · ${item.brand.name}` : ""}
        </Text>

        <Text numberOfLines={1} className="text-sm font-semibold text-ink">
          {item.name}
        </Text>

        {item.primary_color ? (
          <Text numberOfLines={1} className="text-[11px] text-ink-secondary">
            {item.primary_color}
            {item.secondary_color ? ` / ${item.secondary_color}` : ""}
          </Text>
        ) : null}

        <View className="mt-1 flex-row items-center justify-between gap-2">
          <AvailabilityBadge status={item.availability_status} />
          {item.purchase_price ? (
            <Text className="text-xs font-medium text-ink-secondary">
              {formatPrice(item.purchase_price, item.currency)}
            </Text>
          ) : null}
        </View>
      </View>
    </Pressable>
  );
}
