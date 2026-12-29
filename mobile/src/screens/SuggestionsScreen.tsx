import React, { useState } from "react";
import { ScrollView, Text, TouchableOpacity, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { Check, Heart, Sparkles } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { ConnectionBanner, EmptyState, ErrorState } from "../components/StateViews";
import { Input } from "../components/Input";
import { WardrobeImage } from "../components/WardrobeImage";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type {
  ClothingItem,
  OutfitSuggestion,
  OutfitSuggestionResult,
} from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";

export function SuggestionsScreen() {
  const stackNav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const { apiClient, serverUrl, connectionStatus } = useServer();
  const [occasion, setOccasion] = useState("");
  const [weather, setWeather] = useState("");
  const [style, setStyle] = useState("");
  const [result, setResult] = useState<OutfitSuggestionResult | null>(null);
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [statusText, setStatusText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedOutfits, setSavedOutfits] = useState<Record<string, string>>({});
  const [feedbackOutfits, setFeedbackOutfits] = useState<Record<string, number>>({});

  const findItem = (itemId: string) => items.find((item) => item.id === itemId);

  const getPrimaryImage = (item: ClothingItem) =>
    item.images.find((img) => img.is_primary) ?? item.images[0] ?? null;

  const generateSuggestions = async () => {
    if (!serverUrl) {
      setError("Connect the backend in Settings before generating suggestions.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    setItems([]);
    try {
      setStatusText("AI is building outfit combinations...");
      const job = await apiClient.createOutfitSuggestionJob({
        occasion: occasion.trim() || undefined,
        weather: weather.trim() || undefined,
        style: style.trim() || undefined,
        count: 3,
      });
      const completed = await apiClient.waitForAIJob<OutfitSuggestionResult>(
        job.id,
        (current) => {
          if (current.status === "running") {
            setStatusText("AI is comparing colors, categories, and occasion fit...");
          }
        }
      );
      if (completed.status !== "succeeded" || !completed.result) {
        throw new Error(completed.error_message ?? "Could not generate outfit suggestions.");
      }

      const uniqueIds = Array.from(
        new Set(completed.result.suggestions.flatMap((suggestion) => suggestion.item_ids))
      );
      setStatusText("Loading suggested item photos...");
      const fetched = await Promise.allSettled(
        uniqueIds.map((id) => apiClient.getClothingItem(id))
      );
      const resolvedItems = fetched
        .filter((entry): entry is PromiseFulfilledResult<ClothingItem> => entry.status === "fulfilled")
        .map((entry) => entry.value);

      setItems(resolvedItems);
      setResult(completed.result);
      setStatusText(null);
    } catch (err) {
      setStatusText(null);
      setError(err instanceof ApiClientError ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  };

  const renderSuggestion = (suggestion: OutfitSuggestion, index: number) => (
    <Card key={`${suggestion.title}-${index}`} className="gap-3">
      <View className="flex-row items-start justify-between gap-3">
        <View className="flex-1 gap-1">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Outfit {index + 1}
          </Text>
          <Text className="text-lg font-bold text-ink">{suggestion.title}</Text>
        </View>
        <View className="rounded-pill bg-accent-soft px-2.5 py-1">
          <Text className="text-[11px] font-semibold text-ink">
            {Math.round(suggestion.confidence * 100)}% match
          </Text>
        </View>
      </View>

      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerClassName="gap-3">
        {suggestion.item_ids.map((itemId) => {
          const item = findItem(itemId);
          if (!item) return null;
          const primaryImage = getPrimaryImage(item);
          return (
            <TouchableOpacity
              key={item.id}
              onPress={() => stackNav.navigate("ItemDetail", { itemId: item.id, title: item.name })}
              className="w-28 overflow-hidden rounded-control border border-border-subtle bg-canvas"
            >
              <View className="h-36 bg-[#F3F2EE]">
                <WardrobeImage
                  imageId={primaryImage?.id}
                  serverUrl={serverUrl}
                  mediaPath={primaryImage?.thumbnail_url}
                  version={primaryImage?.uploaded_at}
                  resizeMode="cover"
                  fallbackIconSize={24}
                />
              </View>
              <Text numberOfLines={2} className="p-2 text-xs font-semibold text-ink">
                {item.name}
              </Text>
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <Text className="text-sm leading-5 text-ink-secondary">{suggestion.rationale}</Text>
      {suggestion.occasion_fit ? (
        <Text className="text-xs text-ink-muted">{suggestion.occasion_fit}</Text>
      ) : null}
      <View className="flex-row gap-3">
        <View className="flex-1">
          <Button
            label={savedOutfits[`${suggestion.title}-${index}`] ? "Saved" : "Save outfit"}
            variant="secondary"
            fullWidth
            icon={<Check size={15} color={colors.ink} />}
            disabled={Boolean(savedOutfits[`${suggestion.title}-${index}`])}
            onPress={() => void saveSuggestion(suggestion, index)}
          />
        </View>
        <View className="flex-1">
          <Button
            label={feedbackOutfits[`${suggestion.title}-${index}`] ? "Liked" : "Like it"}
            variant="outline"
            fullWidth
            icon={<Heart size={15} color={colors.ink} />}
            onPress={() => void likeSuggestion(suggestion, index)}
          />
        </View>
      </View>
    </Card>
  );

  const suggestionKey = (suggestion: OutfitSuggestion, index: number) =>
    `${suggestion.title}-${index}`;

  const saveSuggestion = async (suggestion: OutfitSuggestion, index: number) => {
    try {
      const saved = await apiClient.saveOutfit({
        ...suggestion,
        occasion: occasion.trim() || null,
      });
      setSavedOutfits((current) => ({ ...current, [suggestionKey(suggestion, index)]: saved.id }));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : String(err));
    }
  };

  const likeSuggestion = async (suggestion: OutfitSuggestion, index: number) => {
    const key = suggestionKey(suggestion, index);
    const savedId = savedOutfits[key];
    try {
      const outfitId = savedId ?? (
        await apiClient.saveOutfit({ ...suggestion, occasion: occasion.trim() || null })
      ).id;
      if (!savedId) {
        setSavedOutfits((current) => ({ ...current, [key]: outfitId }));
      }
      await apiClient.submitOutfitFeedback(outfitId, { rating: 5, signals: { liked: true } });
      setFeedbackOutfits((current) => ({ ...current, [key]: 5 }));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : String(err));
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <ScrollView className="flex-1" contentContainerClassName="gap-5 px-5 pb-12 pt-3">
        <View>
          <Text className="text-2xl font-bold tracking-tight text-ink">Outfit Ideas</Text>
          <Text className="mt-1 text-sm text-ink-secondary">
            See complete looks built from your own wardrobe photos.
          </Text>
        </View>

        {connectionStatus === "unconfigured" || connectionStatus === "unreachable" ? (
          <ConnectionBanner status={connectionStatus} onPress={() => tabNav.navigate("Settings")} />
        ) : null}

        <Card className="gap-3">
          <View className="flex-row items-center gap-2">
            <Sparkles size={17} color={colors.ink} />
            <Text className="text-sm font-semibold text-ink">What are you dressing for?</Text>
          </View>
          <Input label="Occasion" placeholder="Date night, office, wedding..." value={occasion} onChangeText={setOccasion} />
          <Input label="Weather" placeholder="Cool evening, hot day..." value={weather} onChangeText={setWeather} />
          <Input label="Style" placeholder="Smart casual, relaxed, elegant..." value={style} onChangeText={setStyle} />
          <Button
            label={loading ? statusText ?? "Generating ideas..." : "Generate 3 outfit ideas"}
            onPress={() => void generateSuggestions()}
            loading={loading}
            fullWidth
            icon={<Sparkles size={16} color="#FFFFFF" />}
          />
        </Card>

        {error ? <ErrorState title="Could not generate outfits" message={error} onRetry={() => void generateSuggestions()} /> : null}
        {result && result.suggestions.length > 0 ? (
          <View className="gap-4">
            {result.suggestions.map(renderSuggestion)}
          </View>
        ) : !loading && !error ? (
          <Card>
            <EmptyState title="No outfit ideas yet" message="Add a few clothing items, then ask AI to combine them into looks." />
          </Card>
        ) : null}
      </ScrollView>
    </SafeAreaView>
  );
}
