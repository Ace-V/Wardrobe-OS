import React, { useCallback, useState } from "react";
import { ScrollView, Text, TouchableOpacity, View } from "react-native";
import {
  useFocusEffect,
  useNavigation,
  useRoute,
  type RouteProp,
} from "@react-navigation/native";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import { ChevronRight } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Card } from "../components/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type { Category } from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

export function CategoryDetailScreen() {
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const route = useRoute<RouteProp<RootStackParamList, "CategoryDetail">>();
  const { apiClient } = useServer();

  const [category, setCategory] = useState<Category | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadCategory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getCategory(route.params.categoryId);
      setCategory(data);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load subcategories."
      );
    } finally {
      setLoading(false);
    }
  }, [apiClient, route.params.categoryId]);

  useFocusEffect(
    useCallback(() => {
      void loadCategory();
    }, [loadCategory])
  );

  if (loading && !category) {
    return <LoadingState message="Loading subcategories..." />;
  }

  if (error || !category) {
    return (
      <ErrorState
        title="Category unavailable"
        message={error ?? "Could not find this category."}
        onRetry={() => void loadCategory()}
      />
    );
  }

  return (
    <ScrollView className="flex-1 bg-canvas" contentContainerClassName="gap-3 px-5 py-5">
      <TouchableOpacity
        onPress={() =>
          tabNav.navigate("Wardrobe", {
            categoryId: category.id,
            title: category.name,
          })
        }
        activeOpacity={0.8}
      >
        <Card className="flex-row items-center justify-between bg-ink border-ink">
          <Text className="text-sm font-semibold text-white">
            Browse all {category.name}
          </Text>
          <ChevronRight size={18} color="#FFFFFF" />
        </Card>
      </TouchableOpacity>

      {category.subcategories.length === 0 ? (
        <EmptyState
          title="No subcategories yet"
          message={`Items assigned to ${category.name} can be browsed above.`}
        />
      ) : (
        category.subcategories.map((sub) => (
          <TouchableOpacity
            key={sub.id}
            onPress={() =>
              tabNav.navigate("Wardrobe", {
                categoryId: category.id,
                subcategoryId: sub.id,
                title: sub.name,
              })
            }
            activeOpacity={0.8}
          >
            <Card className="flex-row items-center justify-between">
              <Text className="text-base font-medium text-ink">{sub.name}</Text>
              <ChevronRight size={18} color={colors.inkMuted} />
            </Card>
          </TouchableOpacity>
        ))
      )}
    </ScrollView>
  );
}
