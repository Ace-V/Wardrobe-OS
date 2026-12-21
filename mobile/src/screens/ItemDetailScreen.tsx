import React, { useCallback, useState } from "react";
import {
  Alert,
  Dimensions,
  ScrollView,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { useFocusEffect, useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Pencil, Shirt, Trash2 } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { AvailabilityBadge, Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { ErrorState, LoadingState } from "../components/StateViews";
import { WardrobeImage } from "../components/WardrobeImage";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type { AvailabilityStatus, ClothingItem } from "../types/api";
import type { RootStackParamList } from "../types/navigation";
import { formatDate, formatPrice } from "../utils/format";

const SCREEN_WIDTH = Dimensions.get("window").width;
const STATUS_LIST: AvailabilityStatus[] = [
  "AVAILABLE",
  "IN_LAUNDRY",
  "STORED_AWAY",
  "DONATED",
  "DISCARDED",
];

function AttributeRow({ label, value }: { label: string; value?: string | null }) {
  if (!value) {
    return null;
  }
  return (
    <View className="flex-row items-center justify-between border-b border-border-subtle py-2.5 last:border-b-0">
      <Text className="text-xs font-medium uppercase tracking-wider text-ink-muted">
        {label}
      </Text>
      <Text className="text-sm font-medium text-ink">{value}</Text>
    </View>
  );
}

export function ItemDetailScreen() {
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const route = useRoute<RouteProp<RootStackParamList, "ItemDetail">>();
  const { apiClient, serverUrl } = useServer();

  const [item, setItem] = useState<ClothingItem | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingStatus, setUpdatingStatus] = useState<boolean>(false);

  const loadItem = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getClothingItem(route.params.itemId);
      setItem(data);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load item."
      );
    } finally {
      setLoading(false);
    }
  }, [apiClient, route.params.itemId]);

  useFocusEffect(
    useCallback(() => {
      void loadItem();
    }, [loadItem])
  );

  const handleStatusChange = async (status: AvailabilityStatus) => {
    if (!item || item.availability_status === status) {
      return;
    }
    setUpdatingStatus(true);
    try {
      const updated = await apiClient.updateClothingAvailability(item.id, status);
      setItem(updated);
    } catch (err) {
      Alert.alert(
        "Update failed",
        err instanceof ApiClientError
          ? err.message
          : "Could not update availability."
      );
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleDelete = () => {
    if (!item) {
      return;
    }
    Alert.alert(
      "Delete item?",
      `Remove "${item.name}" and all its stored photographs from your laptop?`,
      [
        { text: "Cancel", style: "cancel" },
        {
          text: "Delete",
          style: "destructive",
          onPress: async () => {
            try {
              await apiClient.deleteClothingItem(item.id);
              navigation.goBack();
            } catch (err) {
              Alert.alert(
                "Delete failed",
                err instanceof ApiClientError
                  ? err.message
                  : "Could not delete item."
              );
            }
          },
        },
      ]
    );
  };

  if (loading && !item) {
    return <LoadingState message="Loading item..." />;
  }

  if (error || !item) {
    return (
      <ErrorState
        title="Item unavailable"
        message={error ?? "This clothing item could not be found."}
        onRetry={() => void loadItem()}
      />
    );
  }

  return (
    <ScrollView className="flex-1 bg-canvas" contentContainerClassName="pb-12">
      {/* Photo gallery */}
      {item.images.length > 0 ? (
        <ScrollView
          horizontal
          pagingEnabled
          showsHorizontalScrollIndicator={false}
          className="bg-[#F3F2EE]"
        >
          {item.images.map((img) => (
            <View
              key={img.id}
              className="relative"
              style={{ width: SCREEN_WIDTH, height: SCREEN_WIDTH * 1.15 }}
            >
              <WardrobeImage
                imageId={img.id}
                serverUrl={serverUrl}
                mediaPath={img.image_url}
                version={img.uploaded_at}
                resizeMode="cover"
                fallbackIconSize={48}
                showErrorLabel
              />
              <View className="absolute bottom-3 left-3 flex-row gap-1.5">
                <View className="rounded-pill bg-ink/75 px-2.5 py-1">
                  <Text className="text-[10px] font-semibold text-white">
                    {img.image_type}
                  </Text>
                </View>
                {img.is_primary ? (
                  <View className="rounded-pill bg-white/90 px-2.5 py-1">
                    <Text className="text-[10px] font-semibold text-ink">
                      PRIMARY
                    </Text>
                  </View>
                ) : null}
              </View>
            </View>
          ))}
        </ScrollView>
      ) : (
        <View
          style={{ width: SCREEN_WIDTH, height: 320 }}
          className="items-center justify-center bg-[#F3F2EE]"
        >
          <Shirt size={48} color={colors.inkMuted} strokeWidth={1.3} />
        </View>
      )}

      <View className="gap-5 px-5 pt-5">
        {/* Header */}
        <View className="gap-2">
          <View className="flex-row items-center justify-between">
            <Text className="text-xs font-semibold uppercase tracking-widest text-ink-muted">
              {item.brand?.name ?? item.category.name}
            </Text>
            <AvailabilityBadge status={item.availability_status} />
          </View>
          <Text className="text-2xl font-bold tracking-tight text-ink">
            {item.name}
          </Text>
          {item.description ? (
            <Text className="text-sm leading-5 text-ink-secondary">
              {item.description}
            </Text>
          ) : null}
        </View>

        {/* Quick availability switcher */}
        <Card className="gap-2.5">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Availability Status
          </Text>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerClassName="gap-2"
          >
            {STATUS_LIST.map((status) => {
              const active = item.availability_status === status;
              return (
                <TouchableOpacity
                  key={status}
                  disabled={updatingStatus}
                  onPress={() => void handleStatusChange(status)}
                  className={`rounded-pill border px-3.5 py-1.5 ${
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
                    {status.replace("_", " ")}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
        </Card>

        {/* Details */}
        <Card>
          <Text className="mb-1 text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Details
          </Text>
          <AttributeRow label="Category" value={item.category.name} />
          <AttributeRow label="Subcategory" value={item.subcategory?.name} />
          <AttributeRow label="Primary Colour" value={item.primary_color} />
          <AttributeRow label="Secondary Colour" value={item.secondary_color} />
          <AttributeRow label="Fabric" value={item.fabric} />
          <AttributeRow label="Pattern" value={item.pattern} />
          <AttributeRow label="Fit" value={item.fit} />
          <AttributeRow label="Gender" value={item.gender} />
          <AttributeRow
            label="Purchase Price"
            value={formatPrice(item.purchase_price, item.currency)}
          />
          <AttributeRow
            label="Purchase Date"
            value={formatDate(item.purchase_date)}
          />
          <AttributeRow
            label="Added"
            value={formatDate(item.created_at)}
          />
        </Card>

        {/* Seasons & Occasions */}
        {item.seasons.length > 0 || item.occasions.length > 0 ? (
          <Card className="gap-3">
            {item.seasons.length > 0 ? (
              <View className="gap-1.5">
                <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
                  Seasons
                </Text>
                <View className="flex-row flex-wrap gap-2">
                  {item.seasons.map((s) => (
                    <Badge key={s.id} label={s.name} />
                  ))}
                </View>
              </View>
            ) : null}
            {item.occasions.length > 0 ? (
              <View className="gap-1.5">
                <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
                  Occasions
                </Text>
                <View className="flex-row flex-wrap gap-2">
                  {item.occasions.map((o) => (
                    <Badge key={o.id} label={o.name} />
                  ))}
                </View>
              </View>
            ) : null}
          </Card>
        ) : null}

        {/* Actions */}
        <View className="gap-2.5">
          <Button
            label="Edit Item"
            variant="outline"
            onPress={() =>
              navigation.navigate("EditItem", { itemId: item.id })
            }
            fullWidth
            icon={<Pencil size={15} color={colors.ink} />}
          />
          <Button
            label="Delete Item"
            variant="danger"
            onPress={handleDelete}
            fullWidth
            icon={<Trash2 size={16} color={colors.danger} />}
          />
        </View>
      </View>
    </ScrollView>
  );
}
