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
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { ArrowRight, Plus, Search, Settings } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Card } from "../components/Card";
import { ClothingCard } from "../components/ClothingCard";
import {
  ConnectionBanner,
  EmptyState,
  ErrorState,
  LoadingState,
} from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type { DashboardSummary } from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

export function HomeScreen() {
  const stackNav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const { apiClient, serverUrl, connectionStatus } = useServer();

  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(
    async (isRefresh = false) => {
      if (!serverUrl) {
        setSummary(null);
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
        const data = await apiClient.getDashboardSummary(6);
        setSummary(data);
      } catch (err) {
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Could not load dashboard summary."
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
      void loadSummary();
    }, [loadSummary])
  );

  const showBanner =
    connectionStatus === "unconfigured" || connectionStatus === "unreachable";

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <ScrollView
        className="flex-1"
        contentContainerClassName="pb-8"
        refreshControl={
          <RefreshControl
            refreshing={refreshing}
            onRefresh={() => void loadSummary(true)}
            tintColor={colors.ink}
          />
        }
      >
        <View className="flex-row items-center justify-between px-5 pb-4 pt-3">
          <View>
            <Text className="text-xs font-semibold uppercase tracking-widest text-ink-muted">
              Personal Archive
            </Text>
            <Text className="mt-0.5 text-2xl font-bold tracking-tight text-ink">
              WardrobeOS
            </Text>
          </View>
          <TouchableOpacity
            onPress={() => tabNav.navigate("Settings")}
            className="h-10 w-10 items-center justify-center rounded-pill border border-border-subtle bg-surface"
          >
            <Settings size={18} color={colors.ink} strokeWidth={1.75} />
          </TouchableOpacity>
        </View>

        {showBanner ? (
          <ConnectionBanner
            status={connectionStatus}
            onPress={() => tabNav.navigate("Settings")}
          />
        ) : null}

        {loading && !summary ? (
          <LoadingState message="Loading your wardrobe..." />
        ) : error && !summary ? (
          <ErrorState
            title="Unable to load dashboard"
            message={error}
            onRetry={() => void loadSummary()}
          />
        ) : (
          <View className="gap-6 px-5">
            {/* Key stats */}
            <View className="flex-row gap-3">
              <Card className="flex-1">
                <Text className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                  Total Pieces
                </Text>
                <Text className="mt-2 text-3xl font-bold text-ink">
                  {summary?.total_items ?? 0}
                </Text>
              </Card>
              <Card className="flex-1">
                <Text className="text-xs font-medium uppercase tracking-wider text-ink-muted">
                  Available
                </Text>
                <Text className="mt-2 text-3xl font-bold text-status-available">
                  {summary?.availability_distribution.AVAILABLE ?? 0}
                </Text>
              </Card>
            </View>

            {/* Quick actions */}
            <View className="flex-row gap-3">
              <TouchableOpacity
                onPress={() => tabNav.navigate("AddItem")}
                className="flex-1 flex-row items-center justify-center rounded-control bg-ink px-4 py-3.5"
              >
                <Plus size={16} color="#FFFFFF" strokeWidth={2.2} />
                <Text className="ml-2 text-sm font-semibold text-white">
                  Add Piece
                </Text>
              </TouchableOpacity>
              <TouchableOpacity
                onPress={() => tabNav.navigate("Wardrobe")}
                className="flex-1 flex-row items-center justify-center rounded-control border border-border-strong bg-surface px-4 py-3.5"
              >
                <Search size={16} color={colors.ink} strokeWidth={2} />
                <Text className="ml-2 text-sm font-semibold text-ink">
                  Browse
                </Text>
              </TouchableOpacity>
            </View>

            {/* Category breakdown */}
            {summary && summary.category_counts.length > 0 ? (
              <View className="gap-3">
                <View className="flex-row items-center justify-between">
                  <Text className="text-sm font-semibold uppercase tracking-wider text-ink-secondary">
                    Categories
                  </Text>
                  <TouchableOpacity
                    onPress={() => tabNav.navigate("Categories")}
                    className="flex-row items-center"
                  >
                    <Text className="text-xs font-semibold text-ink">
                      View all
                    </Text>
                    <ArrowRight size={13} color={colors.ink} />
                  </TouchableOpacity>
                </View>

                <View className="flex-row flex-wrap gap-2.5">
                  {summary.category_counts.map((cat) => (
                    <TouchableOpacity
                      key={cat.category_id}
                      onPress={() =>
                        tabNav.navigate("Wardrobe", {
                          categoryId: cat.category_id,
                          title: cat.name,
                        })
                      }
                      className="rounded-control border border-border-subtle bg-surface px-3.5 py-2.5"
                    >
                      <Text className="text-xs font-semibold text-ink">
                        {cat.name}
                      </Text>
                      <Text className="mt-0.5 text-[11px] text-ink-muted">
                        {cat.item_count} {cat.item_count === 1 ? "item" : "items"}
                      </Text>
                    </TouchableOpacity>
                  ))}
                </View>
              </View>
            ) : null}

            {/* Recently added */}
            <View className="gap-3">
              <Text className="text-sm font-semibold uppercase tracking-wider text-ink-secondary">
                Recently Added
              </Text>
              {summary && summary.recently_added.length > 0 ? (
                <ScrollView
                  horizontal
                  showsHorizontalScrollIndicator={false}
                  contentContainerClassName="gap-3 pr-2"
                >
                  {summary.recently_added.map((item) => (
                    <ClothingCard
                      key={item.id}
                      item={item}
                      serverUrl={serverUrl}
                      compact
                      onPress={() =>
                        stackNav.navigate("ItemDetail", {
                          itemId: item.id,
                          title: item.name,
                        })
                      }
                    />
                  ))}
                </ScrollView>
              ) : (
                <Card>
                  <EmptyState
                    title={
                      serverUrl
                        ? "Your wardrobe is empty"
                        : "Connect to view your archive"
                    }
                    message={
                      serverUrl
                        ? "Capture your first piece to start building your digital wardrobe."
                        : "Open Settings to link your phone to your laptop backend over Wi-Fi."
                    }
                    actionLabel={serverUrl ? "Add First Piece" : "Open Settings"}
                    onAction={() =>
                      serverUrl
                        ? tabNav.navigate("AddItem")
                        : tabNav.navigate("Settings")
                    }
                  />
                </Card>
              )}
            </View>
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
