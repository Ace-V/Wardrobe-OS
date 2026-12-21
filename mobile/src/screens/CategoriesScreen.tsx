import React, { useCallback, useState } from "react";
import {
  RefreshControl,
  ScrollView,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import { ChevronRight } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Card } from "../components/Card";
import {
  ConnectionBanner,
  EmptyState,
  ErrorState,
  LoadingState,
} from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type { Category } from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

export function CategoriesScreen() {
  const stackNav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const { apiClient, serverUrl, connectionStatus } = useServer();

  const [categories, setCategories] = useState<Category[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState<boolean>(false);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadCategories = useCallback(
    async (isRefresh = false) => {
      if (!serverUrl) {
        setCategories([]);
        setError(null);
        return;
      }
      if (isRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);
      try {
        const [cats, summary] = await Promise.all([
          apiClient.listCategories(),
          apiClient.getDashboardSummary(1),
        ]);
        const countMap: Record<string, number> = {};
        for (const c of summary.category_counts) {
          countMap[c.category_id] = c.item_count;
        }
        setCategories(cats);
        setCounts(countMap);
      } catch (err) {
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to load categories."
        );
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [apiClient, serverUrl]
  );

  useFocusEffect(
    useCallback(() => {
      void loadCategories();
    }, [loadCategories])
  );

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <ScrollView
        className="flex-1"
        contentContainerClassName="pb-10"
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => void loadCategories(true)}
            tintColor={colors.ink}
          />
        }
      >
        <View className="px-5 pb-4 pt-3">
          <Text className="text-2xl font-bold tracking-tight text-ink">
            Categories
          </Text>
          <Text className="mt-1 text-sm text-ink-secondary">
            Explore your collection by garment type.
          </Text>
        </View>

        {connectionStatus === "unconfigured" ||
        connectionStatus === "unreachable" ? (
          <ConnectionBanner
            status={connectionStatus}
            onPress={() => tabNav.navigate("Settings")}
          />
        ) : null}

        {loading && categories.length === 0 ? (
          <LoadingState message="Loading categories..." />
        ) : error && categories.length === 0 ? (
          <ErrorState
            title="Could not load categories"
            message={error}
            onRetry={() => void loadCategories()}
          />
        ) : categories.length === 0 ? (
          <EmptyState
            title="No categories available"
            message="Connect your laptop backend in Settings to load categories."
            actionLabel="Open Settings"
            onAction={() => tabNav.navigate("Settings")}
          />
        ) : (
          <View className="gap-3 px-5">
            {categories.map((cat) => {
              const count = counts[cat.id] ?? 0;
              return (
                <TouchableOpacity
                  key={cat.id}
                  onPress={() =>
                    stackNav.navigate("CategoryDetail", {
                      categoryId: cat.id,
                      title: cat.name,
                    })
                  }
                  activeOpacity={0.8}
                >
                  <Card className="flex-row items-center justify-between">
                    <View className="flex-1 pr-3">
                      <Text className="text-base font-semibold text-ink">
                        {cat.name}
                      </Text>
                      <Text className="mt-0.5 text-xs text-ink-muted">
                        {count} {count === 1 ? "item" : "items"} ·{" "}
                        {cat.subcategories.length} subcategories
                      </Text>
                    </View>
                    <ChevronRight size={18} color={colors.inkMuted} />
                  </Card>
                </TouchableOpacity>
              );
            })}
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
