import React, { useCallback, useState } from "react";
import { Alert, ScrollView } from "react-native";
import {
  useFocusEffect,
  useNavigation,
  useRoute,
  type RouteProp,
} from "@react-navigation/native";

import { ApiClientError } from "../api/client";
import {
  ClothingForm,
  emptyClothingFormValues,
  type ClothingFormValues,
} from "../components/ClothingForm";
import { ServerPhotoManager } from "../components/ServerPhotoManager";
import { ErrorState, LoadingState } from "../components/StateViews";
import { useServer } from "../context/ServerContext";
import type {
  Brand,
  Category,
  ClothingImage,
  ClothingItemCreatePayload,
  Occasion,
  Season,
} from "../types/api";
import type { RootStackParamList } from "../types/navigation";

export function EditItemScreen() {
  const navigation = useNavigation();
  const route = useRoute<RouteProp<RootStackParamList, "EditItem">>();
  const { apiClient, serverUrl, defaultCurrency } = useServer();

  const [categories, setCategories] = useState<Category[]>([]);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [seasons, setSeasons] = useState<Season[]>([]);
  const [occasions, setOccasions] = useState<Occasion[]>([]);
  const [images, setImages] = useState<ClothingImage[]>([]);
  const [values, setValues] = useState<ClothingFormValues>(() =>
    emptyClothingFormValues(defaultCurrency)
  );
  const [loading, setLoading] = useState<boolean>(true);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [item, cats, brs, sns, occs] = await Promise.all([
        apiClient.getClothingItem(route.params.itemId),
        apiClient.listCategories(),
        apiClient.listBrands(),
        apiClient.listSeasons(),
        apiClient.listOccasions(),
      ]);
      setCategories(cats);
      setBrands(brs);
      setSeasons(sns);
      setOccasions(occs);
      setImages(item.images);
      setValues({
        name: item.name,
        description: item.description ?? "",
        categoryId: item.category.id,
        subcategoryId: item.subcategory?.id ?? "",
        brandId: item.brand?.id ?? "",
        primaryColor: item.primary_color ?? "",
        secondaryColor: item.secondary_color ?? "",
        pattern: item.pattern ?? "",
        fabric: item.fabric ?? "",
        fit: item.fit ?? "",
        gender: item.gender ?? "",
        purchaseDate: item.purchase_date ?? "",
        purchasePrice: item.purchase_price ?? "",
        currency: item.currency,
        availabilityStatus: item.availability_status,
        seasonIds: item.seasons.map((s) => s.id),
        occasionIds: item.occasions.map((o) => o.id),
      });
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load item for editing."
      );
    } finally {
      setLoading(false);
    }
  }, [apiClient, route.params.itemId]);

  useFocusEffect(
    useCallback(() => {
      void loadData();
    }, [loadData])
  );

  const handleSubmit = async (payload: ClothingItemCreatePayload) => {
    setSubmitting(true);
    try {
      await apiClient.updateClothingItem(route.params.itemId, payload);
      navigation.goBack();
    } catch (err) {
      Alert.alert(
        "Update failed",
        err instanceof ApiClientError
          ? err.message
          : "Could not save changes."
      );
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <LoadingState message="Loading item details..." />;
  }

  if (error) {
    return (
      <ErrorState
        title="Unable to edit item"
        message={error}
        onRetry={() => void loadData()}
      />
    );
  }

  return (
    <ScrollView
      className="flex-1 bg-canvas"
      contentContainerClassName="px-5 py-5 pb-12"
      keyboardShouldPersistTaps="handled"
    >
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
        submitLabel="Save Changes"
        submitting={submitting}
        onSubmit={(payload) => void handleSubmit(payload)}
        headerSlot={
          <ServerPhotoManager
            itemId={route.params.itemId}
            images={images}
            serverUrl={serverUrl}
            apiClient={apiClient}
            onImagesChanged={setImages}
          />
        }
      />
    </ScrollView>
  );
}
