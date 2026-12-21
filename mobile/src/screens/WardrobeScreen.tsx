import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  RefreshControl,
  ScrollView,
  Text,
  TextInput,
  TouchableOpacity,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import {
  useFocusEffect,
  useNavigation,
  useRoute,
  type RouteProp,
} from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import { ArrowUpDown, Search, X } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { ClothingCard } from "../components/ClothingCard";
import {
  ConnectionBanner,
  EmptyState,
  ErrorState,
  LoadingState,
} from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type {
  AvailabilityStatus,
  Category,
  ClothingItemSummary,
  SortField,
  SortOrder,
} from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

const PAGE_SIZE = 12;

const SORT_OPTIONS: Array<{
  label: string;
  field: SortField;
  order: SortOrder;
}> = [
  { label: "Newest", field: "created_at", order: "desc" },
  { label: "Oldest", field: "created_at", order: "asc" },
  { label: "Name A–Z", field: "name", order: "asc" },
  { label: "Price High", field: "purchase_price", order: "desc" },
];

const AVAILABILITY_FILTERS: Array<{
  label: string;
  value: AvailabilityStatus | undefined;
}> = [
  { label: "All Status", value: undefined },
  { label: "Available", value: "AVAILABLE" },
  { label: "Laundry", value: "IN_LAUNDRY" },
  { label: "Stored", value: "STORED_AWAY" },
  { label: "Donated", value: "DONATED" },
  { label: "Discarded", value: "DISCARDED" },
];

export function WardrobeScreen() {
  const stackNav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const route = useRoute<RouteProp<TabParamList, "Wardrobe">>();
  const { apiClient, serverUrl, connectionStatus } = useServer();

  const [categories, setCategories] = useState<Category[]>([]);
  const categoriesLoadedRef = useRef<boolean>(false);
  const [items, setItems] = useState<ClothingItemSummary[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [hasNext, setHasNext] = useState<boolean>(false);

  const [searchQuery, setSearchQuery] = useState<string>("");
  const [debouncedQuery, setDebouncedQuery] = useState<string>("");
  const [selectedCategoryId, setSelectedCategoryId] = useState<string | undefined>(
    route.params?.categoryId
  );
  const [selectedSubcategoryId, setSelectedSubcategoryId] = useState<
    string | undefined
  >(route.params?.subcategoryId);
  const [selectedStatus, setSelectedStatus] = useState<
    AvailabilityStatus | undefined
  >(undefined);
  const [sortIndex, setSortIndex] = useState<number>(0);

  const [loading, setLoading] = useState<boolean>(false);
  const [loadingMore, setLoadingMore] = useState<boolean>(false);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedCategoryId(route.params?.categoryId);
    setSelectedSubcategoryId(route.params?.subcategoryId);
  }, [route.params?.categoryId, route.params?.subcategoryId]);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(searchQuery.trim()), 300);
    return () => clearTimeout(timer);
  }, [searchQuery]);

  const fetchPage = useCallback(
    async (
      targetPage: number,
      mode: "replace" | "append" | "refresh" = "replace"
    ) => {
      if (!serverUrl) {
        setItems([]);
        setTotal(0);
        setHasNext(false);
        setError(null);
        return;
      }

      if (mode === "refresh") {
        setRefreshing(true);
      } else if (mode === "append") {
        setLoadingMore(true);
      } else {
        setLoading(true);
      }
      setError(null);

      try {
        const sort = SORT_OPTIONS[sortIndex];
        const shouldFetchCategories = !categoriesLoadedRef.current;
        const [cats, response] = await Promise.all([
          shouldFetchCategories
            ? apiClient.listCategories()
            : Promise.resolve(null),
          apiClient.listClothing({
            q: debouncedQuery || undefined,
            category_id: selectedCategoryId,
            subcategory_id: selectedSubcategoryId,
            availability_status: selectedStatus,
            sort_by: sort.field,
            sort_order: sort.order,
            page: targetPage,
            page_size: PAGE_SIZE,
          }),
        ]);

        if (cats !== null) {
          categoriesLoadedRef.current = true;
          setCategories(cats);
        }

        setItems((prev) =>
          mode === "append" ? [...prev, ...response.items] : response.items
        );
        setPage(response.page);
        setTotal(response.total);
        setHasNext(response.has_next);
      } catch (err) {
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to load wardrobe items."
        );
      } finally {
        setLoading(false);
        setLoadingMore(false);
        setRefreshing(false);
      }
    },
    [
      apiClient,
      serverUrl,
      debouncedQuery,
      selectedCategoryId,
      selectedSubcategoryId,
      selectedStatus,
      sortIndex,
    ]
  );

  useFocusEffect(
    useCallback(() => {
      void fetchPage(1, "replace");
    }, [fetchPage])
  );

  const handleLoadMore = () => {
    if (!hasNext || loading || loadingMore || refreshing) {
      return;
    }
    void fetchPage(page + 1, "append");
  };

  const cycleSort = () => {
    setSortIndex((prev) => (prev + 1) % SORT_OPTIONS.length);
  };

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <View className="px-5 pb-3 pt-3">
        <View className="flex-row items-baseline justify-between">
          <Text className="text-2xl font-bold tracking-tight text-ink">
            Wardrobe
          </Text>
          <Text className="text-xs font-medium text-ink-muted">
            {total} {total === 1 ? "piece" : "pieces"}
          </Text>
        </View>

        {/* Search + sort */}
        <View className="mt-3 flex-row items-center gap-2.5">
          <View className="flex-1 flex-row items-center rounded-control border border-border-subtle bg-surface px-3 py-2.5">
            <Search size={16} color={colors.inkMuted} />
            <TextInput
              value={searchQuery}
              onChangeText={setSearchQuery}
              placeholder="Search clothing..."
              placeholderTextColor={colors.inkMuted}
              className="ml-2 flex-1 text-sm text-ink"
              returnKeyType="search"
              onSubmitEditing={() => void fetchPage(1, "replace")}
            />
            {searchQuery ? (
              <TouchableOpacity onPress={() => setSearchQuery("")}>
                <X size={15} color={colors.inkMuted} />
              </TouchableOpacity>
            ) : null}
          </View>
          <TouchableOpacity
            onPress={cycleSort}
            className="flex-row items-center rounded-control border border-border-subtle bg-surface px-3 py-2.5"
          >
            <ArrowUpDown size={15} color={colors.ink} />
            <Text className="ml-1.5 text-xs font-semibold text-ink">
              {SORT_OPTIONS[sortIndex].label}
            </Text>
          </TouchableOpacity>
        </View>

        {/* Category chips */}
        {categories.length > 0 ? (
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerClassName="mt-3 gap-2 pr-2"
          >
            <TouchableOpacity
              onPress={() => {
                setSelectedCategoryId(undefined);
                setSelectedSubcategoryId(undefined);
              }}
              className={`rounded-pill border px-3.5 py-1.5 ${
                !selectedCategoryId
                  ? "border-ink bg-ink"
                  : "border-border-subtle bg-surface"
              }`}
            >
              <Text
                className={`text-xs font-semibold ${
                  !selectedCategoryId ? "text-white" : "text-ink-secondary"
                }`}
              >
                All
              </Text>
            </TouchableOpacity>
            {categories.map((cat) => {
              const active = selectedCategoryId === cat.id;
              return (
                <TouchableOpacity
                  key={cat.id}
                  onPress={() => {
                    setSelectedCategoryId(active ? undefined : cat.id);
                    setSelectedSubcategoryId(undefined);
                  }}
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
                    {cat.name}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
        ) : null}

        {/* Availability filter chips */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerClassName="mt-2 gap-2 pr-2"
        >
          {AVAILABILITY_FILTERS.map((flt) => {
            const active = selectedStatus === flt.value;
            return (
              <TouchableOpacity
                key={flt.label}
                onPress={() => setSelectedStatus(flt.value)}
                className={`rounded-pill border px-3 py-1 ${
                  active
                    ? "border-ink bg-accent-soft"
                    : "border-border-subtle bg-surface"
                }`}
              >
                <Text
                  className={`text-[11px] font-semibold ${
                    active ? "text-ink" : "text-ink-muted"
                  }`}
                >
                  {flt.label}
                </Text>
              </TouchableOpacity>
            );
          })}
        </ScrollView>
      </View>

      {connectionStatus === "unconfigured" ||
      connectionStatus === "unreachable" ? (
        <ConnectionBanner
          status={connectionStatus}
          onPress={() => tabNav.navigate("Settings")}
        />
      ) : null}

      {loading && items.length === 0 ? (
        <LoadingState message="Fetching wardrobe..." />
      ) : error && items.length === 0 ? (
        <ErrorState
          title="Could not load wardrobe"
          message={error}
          onRetry={() => void fetchPage(1, "replace")}
        />
      ) : (
        <FlatList
          data={items}
          keyExtractor={(item) => item.id}
          numColumns={2}
          columnWrapperStyle={{ gap: 12 }}
          contentContainerStyle={{
            paddingHorizontal: 20,
            paddingTop: 8,
            paddingBottom: 28,
            gap: 12,
          }}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={() => void fetchPage(1, "refresh")}
              tintColor={colors.ink}
            />
          }
          onEndReached={handleLoadMore}
          onEndReachedThreshold={0.4}
          ListFooterComponent={
            loadingMore ? (
              <View className="items-center py-4">
                <ActivityIndicator size="small" color={colors.ink} />
              </View>
            ) : undefined
          }
          renderItem={({ item }) => (
            <ClothingCard
              item={item}
              serverUrl={serverUrl}
              onPress={() =>
                stackNav.navigate("ItemDetail", {
                  itemId: item.id,
                  title: item.name,
                })
              }
            />
          )}
          ListEmptyComponent={
            <EmptyState
              title="No matching pieces"
              message={
                serverUrl
                  ? "Try clearing your filters or add a new item to your wardrobe."
                  : "Connect your laptop backend in Settings to browse your collection."
              }
              actionLabel={serverUrl ? "Add Item" : "Open Settings"}
              onAction={() =>
                serverUrl
                  ? tabNav.navigate("AddItem")
                  : tabNav.navigate("Settings")
              }
            />
          }
        />
      )}
    </SafeAreaView>
  );
}
