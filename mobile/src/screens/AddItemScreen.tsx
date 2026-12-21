import React, { useCallback, useRef, useState } from "react";
import { Alert, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import { AlertCircle, CheckCircle2, RefreshCw } from "lucide-react-native";

import { ApiClientError } from "../api/client";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import {
  ClothingForm,
  emptyClothingFormValues,
  type ClothingFormValues,
} from "../components/ClothingForm";
import { PhotoManager, type DraftPhoto } from "../components/PhotoManager";
import { ConnectionBanner } from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import { colors } from "../theme/tokens";
import type {
  Brand,
  Category,
  ClothingItemCreatePayload,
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
            headerSlot={<PhotoManager photos={photos} onChange={setPhotos} />}
          />
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
