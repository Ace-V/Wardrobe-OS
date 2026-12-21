import React, { useCallback, useState } from "react";
import { Alert, ScrollView, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";

import { ApiClientError } from "../api/client";
import {
  ClothingForm,
  emptyClothingFormValues,
  type ClothingFormValues,
} from "../components/ClothingForm";
import { PhotoManager, type DraftPhoto } from "../components/PhotoManager";
import { ConnectionBanner } from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import type {
  Brand,
  Category,
  ClothingItemCreatePayload,
  Occasion,
  Season,
} from "../types/api";
import type { RootStackParamList, TabParamList } from "../types/navigation";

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

  const handleSubmit = async (payload: ClothingItemCreatePayload) => {
    if (!serverUrl) {
      Alert.alert(
        "Backend not configured",
        "Open Settings and connect your laptop backend before adding items."
      );
      return;
    }

    setSubmitting(true);
    let createdId: string | null = null;
    let createdName = payload.name;
    try {
      const created = await apiClient.createClothingItem(payload);
      createdId = created.id;
      createdName = created.name;

      const failedUploads: string[] = [];
      for (const photo of photos) {
        try {
          await apiClient.uploadClothingImage(created.id, photo, {
            imageType: photo.imageType,
            isPrimary: photo.isPrimary,
          });
        } catch (uploadErr) {
          const reason =
            uploadErr instanceof ApiClientError
              ? uploadErr.message
              : String(uploadErr);
          console.warn("[AddItem] Photo upload failed", {
            itemId: created.id,
            uri: photo.uri,
            reason,
          });
          failedUploads.push(reason);
        }
      }

      setValues({
        ...emptyClothingFormValues(defaultCurrency),
        categoryId: categories[0]?.id ?? "",
      });
      setPhotos([]);

      if (failedUploads.length > 0) {
        Alert.alert(
          "Item saved, photo upload failed",
          `${failedUploads.length} of ${photos.length} photo(s) could not be uploaded:\n${failedUploads[0]}\n\nYou can retry adding photos from Edit Item.`
        );
      }

      stackNav.navigate("ItemDetail", {
        itemId: created.id,
        title: created.name,
      });
    } catch (err) {
      Alert.alert(
        "Could not save item",
        err instanceof ApiClientError
          ? err.message
          : "Check your connection and form fields."
      );
      if (createdId) {
        stackNav.navigate("ItemDetail", {
          itemId: createdId,
          title: createdName,
        });
      }
    } finally {
      setSubmitting(false);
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
      </ScrollView>
    </SafeAreaView>
  );
}
