import React, { useMemo, useState } from "react";
import { ScrollView, Text, TextInput, TouchableOpacity, View } from "react-native";

import type { Category } from "../types/api";

export function slugifyTaxonomy(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export interface TaxonomyMatchResult {
  categoryId: string;
  subcategoryId: string;
  categoryMatched: boolean;
  subcategoryMatched: boolean;
}

/**
 * Map AI-predicted category/subcategory names to real taxonomy IDs.
 * Unmatched predictions remain unassigned ("") rather than inventing invalid values.
 */
export function matchTaxonomySuggestion(
  categories: Category[],
  categoryName: string | null | undefined,
  subcategoryName: string | null | undefined
): TaxonomyMatchResult {
  const wantedCat = categoryName ? slugifyTaxonomy(categoryName) : "";
  const matchedCategory = wantedCat
    ? categories.find(
        (cat) => cat.slug === wantedCat || slugifyTaxonomy(cat.name) === wantedCat
      )
    : undefined;

  if (!matchedCategory) {
    return {
      categoryId: "",
      subcategoryId: "",
      categoryMatched: false,
      subcategoryMatched: false,
    };
  }

  const wantedSub = subcategoryName ? slugifyTaxonomy(subcategoryName) : "";
  if (!wantedSub) {
    return {
      categoryId: matchedCategory.id,
      subcategoryId: "",
      categoryMatched: true,
      subcategoryMatched: true,
    };
  }

  const matchedSub = matchedCategory.subcategories.find(
    (sub) => sub.slug === wantedSub || slugifyTaxonomy(sub.name) === wantedSub
  );

  return {
    categoryId: matchedCategory.id,
    subcategoryId: matchedSub?.id ?? "",
    categoryMatched: true,
    subcategoryMatched: Boolean(matchedSub),
  };
}

/**
 * Parse a comma-separated tag string into a trimmed, deduplicated list.
 * Empty segments are ignored only at commit time so typing preserves trailing commas.
 */
export function parseTagList(raw: string): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const part of raw.split(",")) {
    const trimmed = part.trim();
    if (!trimmed) {
      continue;
    }
    const key = trimmed.toLowerCase();
    if (seen.has(key)) {
      continue;
    }
    seen.add(key);
    result.push(trimmed);
  }
  return result;
}

export interface TaxonomySelectorProps {
  categories: Category[];
  categoryId: string;
  subcategoryId: string;
  onChange: (next: { categoryId: string; subcategoryId: string }) => void;
  categoryLabel?: string;
  subcategoryLabel?: string;
  categoryError?: string;
  suggestedCategoryLabel?: string | null;
  suggestedSubcategoryLabel?: string | null;
  searchable?: boolean;
}

export function TaxonomySelector({
  categories,
  categoryId,
  subcategoryId,
  onChange,
  categoryLabel = "Category *",
  subcategoryLabel = "Subcategory",
  categoryError,
  suggestedCategoryLabel,
  suggestedSubcategoryLabel,
  searchable = false,
}: TaxonomySelectorProps) {
  const [searchQuery, setSearchQuery] = useState<string>("");

  const activeCategory = useMemo(
    () => categories.find((cat) => cat.id === categoryId),
    [categories, categoryId]
  );

  const normalizedQuery = searchQuery.trim().toLowerCase();

  const filteredCategories = useMemo(() => {
    if (!normalizedQuery) {
      return categories;
    }
    return categories.filter(
      (cat) =>
        cat.name.toLowerCase().includes(normalizedQuery) ||
        cat.subcategories.some((sub) =>
          sub.name.toLowerCase().includes(normalizedQuery)
        )
    );
  }, [categories, normalizedQuery]);

  const filteredSubcategories = useMemo(() => {
    const subs = activeCategory?.subcategories ?? [];
    if (!normalizedQuery) {
      return subs;
    }
    const matches = subs.filter((sub) =>
      sub.name.toLowerCase().includes(normalizedQuery)
    );
    return matches.length > 0 ? matches : subs;
  }, [activeCategory, normalizedQuery]);

  const showCategoryUnmatchedHint =
    Boolean(suggestedCategoryLabel) &&
    (!activeCategory ||
      slugifyTaxonomy(activeCategory.name) !==
        slugifyTaxonomy(suggestedCategoryLabel ?? ""));

  const activeSubcategory = activeCategory?.subcategories.find(
    (sub) => sub.id === subcategoryId
  );

  const showSubcategoryUnmatchedHint =
    Boolean(suggestedSubcategoryLabel) &&
    (!activeSubcategory ||
      slugifyTaxonomy(activeSubcategory.name) !==
        slugifyTaxonomy(suggestedSubcategoryLabel ?? ""));

  return (
    <View className="gap-3">
      {searchable && categories.length > 0 ? (
        <TextInput
          value={searchQuery}
          onChangeText={setSearchQuery}
          placeholder="Search category or subcategory..."
          placeholderTextColor="#9A9A95"
          className="rounded-control border border-border-subtle bg-surface px-3 py-2 text-xs text-ink"
        />
      ) : null}

      <View className="gap-2">
        <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
          {categoryLabel}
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
            {filteredCategories.map((cat) => {
              const active = categoryId === cat.id;
              return (
                <TouchableOpacity
                  key={cat.id}
                  onPress={() => {
                    const keepSub =
                      active &&
                      cat.subcategories.some((sub) => sub.id === subcategoryId);
                    onChange({
                      categoryId: cat.id,
                      subcategoryId: keepSub ? subcategoryId : "",
                    });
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
        {showCategoryUnmatchedHint ? (
          <Text className="text-[11px] text-ink-muted">
            AI suggested category: "{suggestedCategoryLabel}" — confirm or pick another above.
          </Text>
        ) : null}
        {categoryError ? (
          <Text className="text-xs text-status-discarded">{categoryError}</Text>
        ) : null}
      </View>

      {activeCategory && activeCategory.subcategories.length > 0 ? (
        <View className="gap-2">
          <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
            {subcategoryLabel}
          </Text>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerClassName="gap-2"
          >
            <TouchableOpacity
              onPress={() => onChange({ categoryId, subcategoryId: "" })}
              className={`rounded-pill border px-3 py-1.5 ${
                !subcategoryId
                  ? "border-ink bg-accent-soft"
                  : "border-border-subtle bg-surface"
              }`}
            >
              <Text
                className={`text-xs font-medium ${
                  !subcategoryId ? "text-ink" : "text-ink-secondary"
                }`}
              >
                None
              </Text>
            </TouchableOpacity>
            {filteredSubcategories.map((sub) => {
              const active = subcategoryId === sub.id;
              return (
                <TouchableOpacity
                  key={sub.id}
                  onPress={() =>
                    onChange({
                      categoryId,
                      subcategoryId: active ? "" : sub.id,
                    })
                  }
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
          {showSubcategoryUnmatchedHint ? (
            <Text className="text-[11px] text-ink-muted">
              AI suggested subcategory: "{suggestedSubcategoryLabel}" — left unassigned until you select one.
            </Text>
          ) : null}
        </View>
      ) : null}
    </View>
  );
}
