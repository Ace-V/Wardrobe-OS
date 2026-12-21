import React, { useState } from "react";
import {
  Alert,
  ScrollView,
  Text,
  TouchableOpacity,
  View,
} from "react-native";

import { ApiClientError, type WardrobeApiClient } from "../api/client";
import type {
  AvailabilityStatus,
  Brand,
  Category,
  ClothingItemCreatePayload,
  Occasion,
  Season,
} from "../types/api";
import { Button } from "./Button";
import { Card } from "./Card";
import { Input } from "./Input";

export interface ClothingFormValues {
  name: string;
  description: string;
  categoryId: string;
  subcategoryId: string;
  brandId: string;
  primaryColor: string;
  secondaryColor: string;
  pattern: string;
  fabric: string;
  fit: string;
  gender: string;
  purchaseDate: string;
  purchasePrice: string;
  currency: string;
  availabilityStatus: AvailabilityStatus;
  seasonIds: string[];
  occasionIds: string[];
}

export function emptyClothingFormValues(defaultCurrency = "INR"): ClothingFormValues {
  return {
    name: "",
    description: "",
    categoryId: "",
    subcategoryId: "",
    brandId: "",
    primaryColor: "",
    secondaryColor: "",
    pattern: "",
    fabric: "",
    fit: "",
    gender: "",
    purchaseDate: "",
    purchasePrice: "",
    currency: defaultCurrency,
    availabilityStatus: "AVAILABLE",
    seasonIds: [],
    occasionIds: [],
  };
}

const AVAILABILITY_OPTIONS: Array<{ value: AvailabilityStatus; label: string }> = [
  { value: "AVAILABLE", label: "Available" },
  { value: "IN_LAUNDRY", label: "In Laundry" },
  { value: "STORED_AWAY", label: "Stored Away" },
  { value: "DONATED", label: "Donated" },
  { value: "DISCARDED", label: "Discarded" },
];

const DATE_REGEX = /^\d{4}-\d{2}-\d{2}$/;

interface ClothingFormProps {
  values: ClothingFormValues;
  onChange: (next: ClothingFormValues) => void;
  categories: Category[];
  brands: Brand[];
  onBrandCreated: (brand: Brand) => void;
  seasons: Season[];
  occasions: Occasion[];
  apiClient: WardrobeApiClient;
  submitLabel: string;
  submitting: boolean;
  onSubmit: (payload: ClothingItemCreatePayload) => void;
  headerSlot?: React.ReactNode;
}

export function ClothingForm({
  values,
  onChange,
  categories,
  brands,
  onBrandCreated,
  seasons,
  occasions,
  apiClient,
  submitLabel,
  submitting,
  onSubmit,
  headerSlot,
}: ClothingFormProps) {
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [newBrandName, setNewBrandName] = useState<string>("");
  const [addingBrand, setAddingBrand] = useState<boolean>(false);

  const setField = <K extends keyof ClothingFormValues>(
    key: K,
    val: ClothingFormValues[K]
  ) => {
    onChange({ ...values, [key]: val });
    if (errors[key]) {
      setErrors((prev) => {
        const copy = { ...prev };
        delete copy[key];
        return copy;
      });
    }
  };

  const toggleMulti = (key: "seasonIds" | "occasionIds", id: string) => {
    const current = values[key];
    const next = current.includes(id)
      ? current.filter((item) => item !== id)
      : [...current, id];
    setField(key, next);
  };

  const handleAddBrand = async () => {
    const trimmed = newBrandName.trim();
    if (!trimmed) {
      return;
    }
    setAddingBrand(true);
    try {
      const created = await apiClient.createBrand(trimmed);
      onBrandCreated(created);
      setField("brandId", created.id);
      setNewBrandName("");
    } catch (err) {
      Alert.alert(
        "Could not add brand",
        err instanceof ApiClientError ? err.message : "Please try again."
      );
    } finally {
      setAddingBrand(false);
    }
  };

  const validateAndSubmit = () => {
    const nextErrors: Record<string, string> = {};
    if (!values.name.trim()) {
      nextErrors.name = "Item name is required.";
    }
    if (!values.categoryId) {
      nextErrors.categoryId = "Select a category.";
    }
    if (values.purchasePrice.trim()) {
      const price = Number(values.purchasePrice.trim());
      if (Number.isNaN(price) || price < 0) {
        nextErrors.purchasePrice = "Enter a valid non-negative price.";
      }
    }
    if (values.purchaseDate.trim() && !DATE_REGEX.test(values.purchaseDate.trim())) {
      nextErrors.purchaseDate = "Use YYYY-MM-DD format (e.g. 2026-06-15).";
    }
    if (values.currency.trim().length !== 3) {
      nextErrors.currency = "Currency must be a 3-letter ISO code (e.g. INR).";
    }

    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    const payload: ClothingItemCreatePayload = {
      name: values.name.trim(),
      description: values.description.trim() || null,
      category_id: values.categoryId,
      subcategory_id: values.subcategoryId || null,
      brand_id: values.brandId || null,
      primary_color: values.primaryColor.trim() || null,
      secondary_color: values.secondaryColor.trim() || null,
      pattern: values.pattern.trim() || null,
      fabric: values.fabric.trim() || null,
      fit: values.fit.trim() || null,
      gender: values.gender.trim() || null,
      purchase_date: values.purchaseDate.trim() || null,
      purchase_price: values.purchasePrice.trim() || null,
      currency: values.currency.trim().toUpperCase(),
      availability_status: values.availabilityStatus,
      season_ids: values.seasonIds,
      occasion_ids: values.occasionIds,
    };

    onSubmit(payload);
  };

  const activeCategory = categories.find((c) => c.id === values.categoryId);

  return (
    <View className="gap-5">
      {headerSlot}

      <Card className="gap-4">
        <Input
          label="Item Name *"
          value={values.name}
          onChangeText={(text) => setField("name", text)}
          placeholder="e.g. Navy Linen Button-Down"
          error={errors.name}
        />

        <Input
          label="Description"
          value={values.description}
          onChangeText={(text) => setField("description", text)}
          placeholder="Fit, styling, or care notes"
          multiline
          numberOfLines={3}
        />

        {/* Category */}
        <View className="gap-2">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Category *
          </Text>
          {categories.length === 0 ? (
            <Text className="text-xs text-ink-muted">
              Connect your backend in Settings to load categories.
            </Text>
          ) : (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerClassName="gap-2"
            >
              {categories.map((cat) => {
                const active = values.categoryId === cat.id;
                return (
                  <TouchableOpacity
                    key={cat.id}
                    onPress={() => {
                      onChange({ ...values, categoryId: cat.id, subcategoryId: "" });
                      if (errors.categoryId) {
                        setErrors((prev) => {
                          const copy = { ...prev };
                          delete copy.categoryId;
                          return copy;
                        });
                      }
                    }}
                    className={`rounded-pill border px-3.5 py-2 ${
                      active ? "border-ink bg-ink" : "border-border-subtle bg-surface"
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
          )}
          {errors.categoryId ? (
            <Text className="text-xs text-status-discarded">{errors.categoryId}</Text>
          ) : null}
        </View>

        {/* Subcategory */}
        {activeCategory && activeCategory.subcategories.length > 0 ? (
          <View className="gap-2">
            <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
              Subcategory
            </Text>
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerClassName="gap-2"
            >
              {activeCategory.subcategories.map((sub) => {
                const active = values.subcategoryId === sub.id;
                return (
                  <TouchableOpacity
                    key={sub.id}
                    onPress={() => setField("subcategoryId", active ? "" : sub.id)}
                    className={`rounded-pill border px-3.5 py-1.5 ${
                      active
                        ? "border-ink bg-accent-soft"
                        : "border-border-subtle bg-surface"
                    }`}
                  >
                    <Text
                      className={`text-xs font-medium ${
                        active ? "text-ink" : "text-ink-secondary"
                      }`}
                    >
                      {sub.name}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </ScrollView>
          </View>
        ) : null}

        {/* Brand picker + inline quick-add */}
        <View className="gap-2">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Brand
          </Text>
          {brands.length > 0 ? (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerClassName="gap-2"
            >
              <TouchableOpacity
                onPress={() => setField("brandId", "")}
                className={`rounded-pill border px-3.5 py-1.5 ${
                  !values.brandId
                    ? "border-ink bg-accent-soft"
                    : "border-border-subtle bg-surface"
                }`}
              >
                <Text className="text-xs font-medium text-ink-secondary">None</Text>
              </TouchableOpacity>
              {brands.map((brand) => {
                const active = values.brandId === brand.id;
                return (
                  <TouchableOpacity
                    key={brand.id}
                    onPress={() => setField("brandId", active ? "" : brand.id)}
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
                      {brand.name}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </ScrollView>
          ) : null}
          <View className="flex-row items-center gap-2">
            <View className="flex-1">
              <Input
                value={newBrandName}
                onChangeText={setNewBrandName}
                placeholder="Add new brand (e.g. Uniqlo)"
              />
            </View>
            <Button
              label="Add"
              variant="outline"
              loading={addingBrand}
              onPress={() => void handleAddBrand()}
            />
          </View>
        </View>
      </Card>

      {/* Attributes */}
      <Card className="gap-4">
        <View className="flex-row gap-3">
          <View className="flex-1">
            <Input
              label="Primary Colour"
              value={values.primaryColor}
              onChangeText={(text) => setField("primaryColor", text)}
              placeholder="Navy"
            />
          </View>
          <View className="flex-1">
            <Input
              label="Secondary Colour"
              value={values.secondaryColor}
              onChangeText={(text) => setField("secondaryColor", text)}
              placeholder="White"
            />
          </View>
        </View>

        <View className="flex-row gap-3">
          <View className="flex-1">
            <Input
              label="Fabric"
              value={values.fabric}
              onChangeText={(text) => setField("fabric", text)}
              placeholder="Cotton / Linen"
            />
          </View>
          <View className="flex-1">
            <Input
              label="Pattern"
              value={values.pattern}
              onChangeText={(text) => setField("pattern", text)}
              placeholder="Solid / Striped"
            />
          </View>
        </View>

        <View className="flex-row gap-3">
          <View className="flex-1">
            <Input
              label="Fit"
              value={values.fit}
              onChangeText={(text) => setField("fit", text)}
              placeholder="Relaxed / Slim"
            />
          </View>
          <View className="flex-1">
            <Input
              label="Gender (optional)"
              value={values.gender}
              onChangeText={(text) => setField("gender", text)}
              placeholder="Unisex / Mens"
            />
          </View>
        </View>

        {/* Seasons */}
        {seasons.length > 0 ? (
          <View className="gap-2">
            <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
              Seasons
            </Text>
            <View className="flex-row flex-wrap gap-2">
              {seasons.map((season) => {
                const active = values.seasonIds.includes(season.id);
                return (
                  <TouchableOpacity
                    key={season.id}
                    onPress={() => toggleMulti("seasonIds", season.id)}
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
                      {season.name}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </View>
          </View>
        ) : null}

        {/* Occasions */}
        {occasions.length > 0 ? (
          <View className="gap-2">
            <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
              Occasions
            </Text>
            <View className="flex-row flex-wrap gap-2">
              {occasions.map((occasion) => {
                const active = values.occasionIds.includes(occasion.id);
                return (
                  <TouchableOpacity
                    key={occasion.id}
                    onPress={() => toggleMulti("occasionIds", occasion.id)}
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
                      {occasion.name}
                    </Text>
                  </TouchableOpacity>
                );
              })}
            </View>
          </View>
        ) : null}
      </Card>

      {/* Purchase & availability */}
      <Card className="gap-4">
        <View className="flex-row gap-3">
          <View className="flex-1">
            <Input
              label="Purchase Price"
              value={values.purchasePrice}
              onChangeText={(text) => setField("purchasePrice", text)}
              placeholder="2499"
              keyboardType="decimal-pad"
              error={errors.purchasePrice}
            />
          </View>
          <View className="w-24">
            <Input
              label="Currency"
              value={values.currency}
              onChangeText={(text) => setField("currency", text.toUpperCase())}
              autoCapitalize="characters"
              maxLength={3}
              error={errors.currency}
            />
          </View>
        </View>

        <Input
          label="Purchase Date"
          value={values.purchaseDate}
          onChangeText={(text) => setField("purchaseDate", text)}
          placeholder="YYYY-MM-DD"
          error={errors.purchaseDate}
        />

        <View className="gap-2">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            Availability Status
          </Text>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerClassName="gap-2"
          >
            {AVAILABILITY_OPTIONS.map((opt) => {
              const active = values.availabilityStatus === opt.value;
              return (
                <TouchableOpacity
                  key={opt.value}
                  onPress={() => setField("availabilityStatus", opt.value)}
                  className={`rounded-pill border px-3.5 py-1.5 ${
                    active ? "border-ink bg-ink" : "border-border-subtle bg-surface"
                  }`}
                >
                  <Text
                    className={`text-xs font-semibold ${
                      active ? "text-white" : "text-ink-secondary"
                    }`}
                  >
                    {opt.label}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </ScrollView>
        </View>
      </Card>

      <Button
        label={submitting ? "Saving..." : submitLabel}
        onPress={validateAndSubmit}
        loading={submitting}
        fullWidth
      />
    </View>
  );
}
