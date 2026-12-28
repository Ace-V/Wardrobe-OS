import React, { useCallback, useRef, useState } from "react";
import { Alert, Image, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import { AlertCircle, CheckCircle2, RefreshCw, Sparkles } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import {
  ClothingForm,
  emptyClothingFormValues,
  type ClothingFormValues,
} from "../components/ClothingForm";
import { PhotoManager, type DraftPhoto } from "../components/PhotoManager";
import { ConnectionBanner } from "../components/StateViews";
import {
  TaxonomySelector,
  matchTaxonomySuggestion,
  parseTagList,
} from "../components/TaxonomySelector";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type {
  Brand,
  Category,
  ClothingItemCreatePayload,
  AIJob,
  ClothingAnalysisResult,
  Occasion,
  Season,
} from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

interface PendingUploadResult {
  photo: DraftPhoto;
  error: string;
}

interface SavedItemState {
  id: string;
  name: string;
  uploadedCount: number;
  failed: PendingUploadResult[];
}

interface AiReviewDraft {
  name: string;
  categoryId: string;
  subcategoryId: string;
  primaryColor: string;
  secondaryColor: string;
  pattern: string;
  fabric: string;
  fit: string;
  description: string;
  styleTagsText: string;
}

export function AddItemScreen() {
  const stackNav = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const tabNav = useNavigation<BottomTabNavigationProp<TabParamList>>();
  const { apiClient, serverUrl, defaultCurrency, connectionStatus } = useServer();

  const [categories, setCategories] = useState<Category[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [seasons, setSeasons] = useState<Season[]>([]);
  const [occasions, setOccasions] = useState<Occasion[]>([]);
  const [values, setValues] = useState<ClothingFormValues>(() =>
    emptyClothingFormValues(defaultCurrency)
  );
  const [photos, setPhotos] = useState<DraftPhoto[]>([]);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [retryingPhotos, setRetryingPhotos] = useState<boolean>(false);
  const [savedItem, setSavedItem] = useState<SavedItemState | null>(null);
  const [uploadStatusText, setUploadStatusText] = useState<string | null>(null);
  const [aiAnalysis, setAiAnalysis] = useState<ClothingAnalysisResult | null>(null);
  const [aiDraft, setAiDraft] = useState<AiReviewDraft | null>(null);
  const [aiJob, setAiJob] = useState<AIJob<ClothingAnalysisResult> | null>(null);
  const [aiAnalyzing, setAiAnalyzing] = useState<boolean>(false);

  // Synchronous ref guard prevents rapid double-taps from sending duplicate POST /clothing requests.
  const isSubmittingRef = useRef<boolean>(false);

  const loadMetadata = useCallback(async () => {
    if (!serverUrl) {
      return;
    }
    try {
      const [cats, brs, sns, occs] = await Promise.all([
        apiClient.listCategories(),
        apiClient.listBrands(),
        apiClient.listSeasons(),
        apiClient.listOccasions(),
      ]);
      setCategories(cats);
      setBrands(brs);
      setSeasons(sns);
      setOccasions(occs);
      setValues((prev) => ({
        ...prev,
        categoryId: prev.categoryId || (cats[0]?.id ?? ""),
        currency: prev.currency || defaultCurrency,
      }));
    } catch {
      // Errors surfaced via Settings banner or on submit
    }
  }, [apiClient, serverUrl, defaultCurrency]);

  useFocusEffect(
    useCallback(() => {
      void loadMetadata();
    }, [loadMetadata])
  );

  const uploadPhotosForItem = async (
    itemId: string,
    targetPhotos: DraftPhoto[]
  ): Promise<{ uploadedCount: number; failed: PendingUploadResult[] }> => {
    let uploadedCount = 0;
    const failed: PendingUploadResult[] = [];

    for (let i = 0; i < targetPhotos.length; i += 1) {
      const photo = targetPhotos[i];
      setUploadStatusText(`Uploading photo ${i + 1} of ${targetPhotos.length}...`);
      try {
        await apiClient.uploadClothingImage(itemId, photo, {
          imageType: photo.imageType,
          isPrimary: photo.isPrimary,
          onProgress: (percent) => {
            setUploadStatusText(
              `Uploading photo ${i + 1} of ${targetPhotos.length} (${percent}%)...`
            );
          },
        });
        uploadedCount += 1;
      } catch (uploadErr) {
        const reason =
          uploadErr instanceof ApiClientError
            ? uploadErr.message
            : String(uploadErr);
        console.warn("[AddItem] Photo upload failed", {
          itemId,
          index: i + 1,
          uri: photo.uri,
          reason,
        });
        failed.push({ photo, error: reason });
      }
    }

    setUploadStatusText(null);
    return { uploadedCount, failed };
  };

  const resetForm = () => {
    setValues({
      ...emptyClothingFormValues(defaultCurrency),
      categoryId: categories[0]?.id ?? "",
    });
    setPhotos([]);
    setSavedItem(null);
    setUploadStatusText(null);
    setAiAnalysis(null);
    setAiDraft(null);
    setAiJob(null);
  };

  const primaryPhoto = photos.find((photo) => photo.isPrimary) ?? photos[0] ?? null;

  const analyzePhotoWithAI = async () => {
    const sourcePhoto = primaryPhoto;
    if (!sourcePhoto) {
      Alert.alert("Add a photo first", "Choose a clothing photo before using AI analysis.");
      return;
    }
    if (!serverUrl) {
      Alert.alert("Backend not configured", "Connect the backend in Settings first.");
      return;
    }

    setAiAnalyzing(true);
    setAiAnalysis(null);
    setAiDraft(null);
    try {
      setUploadStatusText("Uploading photo for AI analysis...");
      const queued = await apiClient.createClothingAnalysisJob(sourcePhoto);
      setAiJob(queued);
      setUploadStatusText("AI is categorizing your clothing...");
      const completed = await apiClient.waitForAIJob<ClothingAnalysisResult>(
        queued.id,
        (job) => setAiJob(job)
      );
      if (completed.status !== "succeeded" || !completed.result) {
        throw new Error(completed.error_message ?? "AI could not categorize this photo.");
      }
      const matched = matchTaxonomySuggestion(
        categories,
        completed.result.category,
        completed.result.subcategory
      );
      setAiAnalysis(completed.result);
      setAiDraft({
        name: completed.result.name,
        categoryId: matched.categoryId,
        subcategoryId: matched.subcategoryId,
        primaryColor: completed.result.primary_color ?? "",
        secondaryColor: completed.result.secondary_color ?? "",
        pattern: completed.result.pattern ?? "",
        fabric: completed.result.fabric ?? "",
        fit: completed.result.fit ?? "",
        description: completed.result.description ?? "",
        styleTagsText: completed.result.style_tags.join(", "),
      });
      setUploadStatusText(null);
    } catch (err) {
      setUploadStatusText(null);
      Alert.alert(
        "AI analysis failed",
        err instanceof ApiClientError ? err.message : String(err)
      );
    } finally {
      setAiAnalyzing(false);
    }
  };

  const applyAIAnalysis = async () => {
    if (!aiJob || aiJob.status !== "succeeded" || !aiDraft) {
      return;
    }
    const selectedCategory = categories.find((cat) => cat.id === aiDraft.categoryId);
    if (!selectedCategory) {
      Alert.alert(
        "Select a category",
        "Choose a configured wardrobe category before adding this item."
      );
      return;
    }
    const selectedSubcategory = selectedCategory.subcategories.find(
      (sub) => sub.id === aiDraft.subcategoryId
    );

    setSubmitting(true);
    setUploadStatusText("Adding AI-categorized item to your wardrobe...");
    try {
      const overrides: Record<string, unknown> = {
        ...(aiAnalysis ?? {}),
        name: aiDraft.name.trim() || aiAnalysis?.name || "Clothing item",
        category: selectedCategory.name,
        subcategory: selectedSubcategory ? selectedSubcategory.name : null,
        primary_color: aiDraft.primaryColor.trim() || null,
        secondary_color: aiDraft.secondaryColor.trim() || null,
        pattern: aiDraft.pattern.trim() || null,
        fabric: aiDraft.fabric.trim() || null,
        fit: aiDraft.fit.trim() || null,
        description: aiDraft.description.trim() || null,
        style_tags: parseTagList(aiDraft.styleTagsText),
        currency: defaultCurrency,
      };
      const applied = await apiClient.applyClothingAnalysis(aiJob.id, overrides);
      resetForm();
      stackNav.navigate("ItemDetail", {
        itemId: applied.item_id,
        title: applied.item?.name ?? aiDraft.name.trim() ?? "New item",
      });
    } catch (err) {
      setUploadStatusText(null);
      Alert.alert(
        "Could not add item",
        err instanceof ApiClientError ? err.message : String(err)
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (payload: ClothingItemCreatePayload) => {
    if (isSubmittingRef.current) {
      return;
    }
    if (!serverUrl) {
      Alert.alert(
        "Backend not configured",
        "Open Settings and connect your laptop backend before adding items."
      );
      return;
    }

    isSubmittingRef.current = true;
    setSubmitting(true);
    setUploadStatusText("Saving clothing details...");

    let createdId: string | null = null;
    let createdName = payload.name;

    try {
      // Step 1: Create clothing record independently (never tied to photo upload success).
      const created = await apiClient.createClothingItem(payload);
      createdId = created.id;
      createdName = created.name;

      // Step 2: Upload each photograph independently using the returned item ID.
      if (photos.length === 0) {
        resetForm();
        stackNav.navigate("ItemDetail", {
          itemId: created.id,
          title: created.name,
        });
        return;
      }

      const { uploadedCount, failed } = await uploadPhotosForItem(
        created.id,
        photos
      );

      if (failed.length === 0) {
        resetForm();
        stackNav.navigate("ItemDetail", {
          itemId: created.id,
          title: created.name,
        });
        return;
      }

      // Preserve the created item ID so retrying photos NEVER recreates the record.
      setSavedItem({
        id: created.id,
        name: created.name,
        uploadedCount,
        failed,
      });
    } catch (err) {
      setUploadStatusText(null);
      if (createdId) {
        setSavedItem({
          id: createdId,
          name: createdName,
          uploadedCount: 0,
          failed: photos.map((photo) => ({
            photo,
            error: "Upload did not complete.",
          })),
        });
      }
      Alert.alert(
        "Could not save item",
        err instanceof ApiClientError
          ? err.message
          : "Check your connection and form fields."
      );
    } finally {
      setSubmitting(false);
      isSubmittingRef.current = false;
    }
  };

  const handleRetryFailedPhotos = async () => {
    if (!savedItem || savedItem.failed.length === 0 || isSubmittingRef.current) {
      return;
    }
    isSubmittingRef.current = true;
    setRetryingPhotos(true);
    try {
      const photosToRetry = savedItem.failed.map((f) => f.photo);
      const { uploadedCount, failed } = await uploadPhotosForItem(
        savedItem.id,
        photosToRetry
      );

      if (failed.length === 0) {
        const targetId = savedItem.id;
        const targetName = savedItem.name;
        resetForm();
        stackNav.navigate("ItemDetail", {
          itemId: targetId,
          title: targetName,
        });
        return;
      }

      setSavedItem({
        ...savedItem,
        uploadedCount: savedItem.uploadedCount + uploadedCount,
        failed,
      });
    } finally {
      setRetryingPhotos(false);
      isSubmittingRef.current = false;
    }
  };

  return (
    <SafeAreaView className="flex-1 bg-canvas" edges={["top"]}>
      <ScrollView
        className="flex-1"
        contentContainerClassName="gap-5 px-5 pb-12 pt-3"
        keyboardShouldPersistTaps="handled"
      >
        <View>
          <Text className="text-2xl font-bold tracking-tight text-ink">
            Add Item
          </Text>
          <Text className="mt-1 text-sm text-ink-secondary">
            Capture photos and catalogue clothing details.
          </Text>
        </View>

        {connectionStatus === "unconfigured" ||
        connectionStatus === "unreachable" ? (
          <ConnectionBanner
            status={connectionStatus}
            onPress={() => tabNav.navigate("Settings")}
          />
        ) : null}

        {uploadStatusText ? (
          <Card className="border-border-strong bg-accent-soft py-3">
            <Text className="text-xs font-semibold text-ink">
              {uploadStatusText}
            </Text>
          </Card>
        ) : null}

        {savedItem ? (
          <Card className="gap-4 border-[#E6C3C3]">
            <View className="flex-row items-start gap-3">
              <AlertCircle size={20} color={colors.danger} />
              <View className="flex-1 gap-1">
                <Text className="text-base font-semibold text-ink">
                  Item saved — {savedItem.failed.length} photo(s) failed
                </Text>
                <Text className="text-xs leading-5 text-ink-secondary">
                  "{savedItem.name}" is already saved ({savedItem.uploadedCount}{" "}
                  photo(s) uploaded). Retrying below will only upload the failed
                  photographs and will NOT create a duplicate item.
                </Text>
              </View>
            </View>

            <View className="gap-1.5 rounded-control bg-status-discardedBg p-3">
              {savedItem.failed.map((entry, idx) => (
                <Text
                  key={`${entry.photo.uri}-${idx}`}
                  className="text-xs text-status-discarded"
                >
                  • Photo {idx + 1}: {entry.error}
                </Text>
              ))}
            </View>

            <Button
              label={
                retryingPhotos ? "Retrying uploads..." : "Retry Failed Photos"
              }
              onPress={() => void handleRetryFailedPhotos()}
              loading={retryingPhotos}
              fullWidth
              icon={<RefreshCw size={15} color="#FFFFFF" />}
            />

            <View className="flex-row gap-3">
              <View className="flex-1">
                <Button
                  label="View Item"
                  variant="outline"
                  fullWidth
                  onPress={() => {
                    const targetId = savedItem.id;
                    const targetName = savedItem.name;
                    resetForm();
                    stackNav.navigate("ItemDetail", {
                      itemId: targetId,
                      title: targetName,
                    });
                  }}
                />
              </View>
              <View className="flex-1">
                <Button
                  label="Add Another"
                  variant="secondary"
                  fullWidth
                  icon={<CheckCircle2 size={15} color={colors.ink} />}
                  onPress={resetForm}
                />
              </View>
            </View>
          </Card>
        ) : (
          <ClothingForm
            values={values}
            onChange={setValues}
            categories={categories}
            brands={brands}
            onBrandCreated={(brand) =>
              setBrands((prev) =>
                prev.some((b) => b.id === brand.id) ? prev : [...prev, brand]
              )
            }
            seasons={seasons}
            occasions={occasions}
            apiClient={apiClient}
            submitLabel="Save to Wardrobe"
            submitting={submitting}
            onSubmit={(payload) => void handleSubmit(payload)}
            headerSlot={
              <View className="gap-3">
                <PhotoManager
                  photos={photos}
                  onChange={(nextPhotos) => {
                    setPhotos(nextPhotos);
                    setAiAnalysis(null);
                    setAiDraft(null);
                    setAiJob(null);
                  }}
                />
                <Button
                  label={aiAnalyzing ? "Analyzing photo..." : "Categorize with AI"}
                  onPress={() => void analyzePhotoWithAI()}
                  loading={aiAnalyzing}
                  disabled={photos.length === 0 || submitting}
                  fullWidth
                  variant="secondary"
                  icon={<Sparkles size={16} color={colors.ink} />}
                />
                {aiAnalysis && aiDraft ? (
                  <Card className="gap-3 border-border-strong bg-accent-soft">
                    <View className="flex-row items-center gap-3">
                      {primaryPhoto ? (
                        <Image
                          source={{ uri: primaryPhoto.uri }}
                          className="h-20 w-16 rounded-control bg-[#F3F2EE]"
                          resizeMode="cover"
                        />
                      ) : null}
                      <View className="flex-1 gap-1">
                        <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
                          AI suggestion — review before saving
                        </Text>
                        <Text className="text-base font-semibold text-ink">
                          {aiDraft.name || aiAnalysis.name}
                        </Text>
                        <Text className="text-xs text-ink-secondary">
                          AI detected: {aiAnalysis.category}
                          {aiAnalysis.subcategory ? ` › ${aiAnalysis.subcategory}` : ""}
                          {aiAnalysis.primary_color
                            ? ` · ${aiAnalysis.primary_color}`
                            : ""}
                        </Text>
                      </View>
                    </View>
                    <Text className="text-xs leading-5 text-ink-secondary">
                      Confirm or adjust each field below. AI suggestions never overwrite your edits.
                    </Text>
                    <View className="gap-3">
                      <Input
                        label="Name"
                        value={aiDraft.name}
                        onChangeText={(name) => setAiDraft({ ...aiDraft, name })}
                        autoCapitalize="sentences"
                      />
                      <TaxonomySelector
                        categories={categories}
                        categoryId={aiDraft.categoryId}
                        subcategoryId={aiDraft.subcategoryId}
                        suggestedCategoryLabel={aiAnalysis.category}
                        suggestedSubcategoryLabel={aiAnalysis.subcategory}
                        searchable={categories.length > 6}
                        onChange={({ categoryId, subcategoryId }) =>
                          setAiDraft({ ...aiDraft, categoryId, subcategoryId })
                        }
                      />
                      <View className="flex-row gap-3">
                        <View className="flex-1">
                          <Input
                            label="Primary color"
                            value={aiDraft.primaryColor}
                            onChangeText={(primaryColor) =>
                              setAiDraft({ ...aiDraft, primaryColor })
                            }
                          />
                        </View>
                        <View className="flex-1">
                          <Input
                            label="Secondary color"
                            value={aiDraft.secondaryColor}
                            onChangeText={(secondaryColor) =>
                              setAiDraft({ ...aiDraft, secondaryColor })
                            }
                          />
                        </View>
                      </View>
                      <View className="flex-row gap-3">
                        <View className="flex-1">
                          <Input
                            label="Pattern"
                            value={aiDraft.pattern}
                            onChangeText={(pattern) =>
                              setAiDraft({ ...aiDraft, pattern })
                            }
                          />
                        </View>
                        <View className="flex-1">
                          <Input
                            label="Fabric"
                            value={aiDraft.fabric}
                            onChangeText={(fabric) =>
                              setAiDraft({ ...aiDraft, fabric })
                            }
                          />
                        </View>
                      </View>
                      <Input
                        label="Fit"
                        value={aiDraft.fit}
                        onChangeText={(fit) => setAiDraft({ ...aiDraft, fit })}
                      />
                      <Input
                        label="Description"
                        value={aiDraft.description}
                        onChangeText={(description) =>
                          setAiDraft({ ...aiDraft, description })
                        }
                        multiline
                        numberOfLines={3}
                        textAlignVertical="top"
                      />
                      <Input
                        label="Style tags"
                        value={aiDraft.styleTagsText}
                        onChangeText={(styleTagsText) =>
                          setAiDraft({ ...aiDraft, styleTagsText })
                        }
                        helperText="Separate tags with commas. Extra spaces and duplicates are cleaned on save."
                      />
                    </View>
                    <Button
                      label="Use AI result"
                      onPress={() => void applyAIAnalysis()}
                      loading={submitting}
                      fullWidth
                      icon={<CheckCircle2 size={16} color="#FFFFFF" />}
                    />
                  </Card>
                ) : null}
              </View>
            }
          />
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
