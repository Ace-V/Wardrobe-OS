import React, { useState } from "react";
import {
  ActivityIndicator,
  Alert,
  ScrollView,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import {
  Camera,
  ImagePlus,
  RefreshCw,
  Star,
  Trash2,
} from "lucide-react-native";

import { ApiClientError, type WardrobeApiClient } from "../api/client";
import { colors } from "../theme/tokens";
import type { ClothingImage, ImageType } from "../types/api";
import { Card } from "./Card";
import { pickImageFromCamera, pickImagesFromGallery } from "./PhotoManager";
import { WardrobeImage } from "./WardrobeImage";

const IMAGE_TYPES: ImageType[] = ["FRONT", "BACK", "DETAIL", "OTHER"];

interface ServerPhotoManagerProps {
  itemId: string;
  images: ClothingImage[];
  serverUrl: string;
  apiClient: WardrobeApiClient;
  onImagesChanged: (nextImages: ClothingImage[]) => void;
}

export function ServerPhotoManager({
  itemId,
  images,
  serverUrl,
  apiClient,
  onImagesChanged,
}: ServerPhotoManagerProps) {
  const [busyId, setBusyId] = useState<string | null>(null);
  const [uploading, setUploading] = useState<boolean>(false);

  const refresh = async () => {
    const fresh = await apiClient.getClothingItem(itemId);
    onImagesChanged(fresh.images);
  };

  const handleAddFromCamera = async () => {
    const asset = await pickImageFromCamera();
    if (!asset) {
      return;
    }
    setUploading(true);
    try {
      await apiClient.uploadClothingImage(itemId, asset, {
        imageType: images.length === 0 ? "FRONT" : "OTHER",
        isPrimary: images.length === 0,
      });
      await refresh();
    } catch (err) {
      Alert.alert(
        "Upload failed",
        err instanceof ApiClientError ? err.message : "Could not upload image."
      );
    } finally {
      setUploading(false);
    }
  };

  const handleAddFromGallery = async () => {
    const assets = await pickImagesFromGallery(true);
    if (assets.length === 0) {
      return;
    }
    setUploading(true);
    let succeeded = 0;
    const failures: string[] = [];
    try {
      for (let i = 0; i < assets.length; i += 1) {
        try {
          await apiClient.uploadClothingImage(itemId, assets[i], {
            imageType: images.length === 0 && succeeded === 0 ? "FRONT" : "OTHER",
            isPrimary: images.length === 0 && succeeded === 0,
          });
          succeeded += 1;
        } catch (err) {
          const reason =
            err instanceof ApiClientError ? err.message : "Could not upload image.";
          failures.push(`Photo ${i + 1}: ${reason}`);
        }
      }
      if (succeeded > 0) {
        await refresh();
      }
      if (failures.length > 0) {
        Alert.alert(
          succeeded > 0 ? "Some uploads failed" : "Upload failed",
          `${succeeded} of ${assets.length} uploaded.\n${failures.join("\n")}`
        );
      }
    } finally {
      setUploading(false);
    }
  };

  const handleSetPrimary = async (imageId: string) => {
    setBusyId(imageId);
    try {
      await apiClient.updateClothingImage(itemId, imageId, { is_primary: true });
      await refresh();
    } catch (err) {
      Alert.alert(
        "Update failed",
        err instanceof ApiClientError ? err.message : "Could not set primary."
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleSetType = async (imageId: string, imageType: ImageType) => {
    setBusyId(imageId);
    try {
      await apiClient.updateClothingImage(itemId, imageId, {
        image_type: imageType,
      });
      await refresh();
    } catch (err) {
      Alert.alert(
        "Update failed",
        err instanceof ApiClientError ? err.message : "Could not update type."
      );
    } finally {
      setBusyId(null);
    }
  };

  const handleReplace = (image: ClothingImage) => {
    Alert.alert("Replace photograph", "Choose a replacement source:", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Camera",
        onPress: async () => {
          const asset = await pickImageFromCamera();
          if (!asset) {
            return;
          }
          setBusyId(image.id);
          try {
            await apiClient.replaceClothingImage(itemId, image.id, asset, {
              imageType: image.image_type,
              isPrimary: image.is_primary,
            });
            await refresh();
          } catch (err) {
            Alert.alert(
              "Replace failed",
              err instanceof ApiClientError
                ? err.message
                : "Could not replace image."
            );
          } finally {
            setBusyId(null);
          }
        },
      },
      {
        text: "Gallery",
        onPress: async () => {
          const assets = await pickImagesFromGallery(false);
          if (assets.length === 0) {
            return;
          }
          setBusyId(image.id);
          try {
            await apiClient.replaceClothingImage(itemId, image.id, assets[0], {
              imageType: image.image_type,
              isPrimary: image.is_primary,
            });
            await refresh();
          } catch (err) {
            Alert.alert(
              "Replace failed",
              err instanceof ApiClientError
                ? err.message
                : "Could not replace image."
            );
          } finally {
            setBusyId(null);
          }
        },
      },
    ]);
  };

  const handleDelete = (image: ClothingImage) => {
    Alert.alert("Delete photograph?", "This removes the image from your laptop.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Delete",
        style: "destructive",
        onPress: async () => {
          setBusyId(image.id);
          try {
            await apiClient.deleteClothingImage(itemId, image.id);
            await refresh();
          } catch (err) {
            Alert.alert(
              "Delete failed",
              err instanceof ApiClientError
                ? err.message
                : "Could not delete image."
            );
          } finally {
            setBusyId(null);
          }
        },
      },
    ]);
  };

  return (
    <Card className="gap-3">
      <View className="flex-row items-center justify-between">
        <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
          Manage Photographs ({images.length})
        </Text>
        {uploading ? <ActivityIndicator size="small" color={colors.ink} /> : null}
      </View>

      <View className="flex-row gap-3">
        <TouchableOpacity
          disabled={uploading}
          onPress={() => void handleAddFromCamera()}
          className="flex-1 flex-row items-center justify-center gap-1.5 rounded-control border border-dashed border-border-strong bg-canvas py-3"
        >
          <Camera size={16} color={colors.ink} />
          <Text className="text-xs font-semibold text-ink">Add Camera</Text>
        </TouchableOpacity>
        <TouchableOpacity
          disabled={uploading}
          onPress={() => void handleAddFromGallery()}
          className="flex-1 flex-row items-center justify-center gap-1.5 rounded-control border border-dashed border-border-strong bg-canvas py-3"
        >
          <ImagePlus size={16} color={colors.ink} />
          <Text className="text-xs font-semibold text-ink">Add Gallery</Text>
        </TouchableOpacity>
      </View>

      {images.map((image) => {
        const isBusy = busyId === image.id;
        return (
          <View
            key={image.id}
            className="flex-row gap-3 rounded-control border border-border-subtle bg-canvas p-2.5"
          >
            <View className="h-24 w-20 overflow-hidden rounded-control bg-[#F3F2EE]">
              <WardrobeImage
                imageId={image.id}
                serverUrl={serverUrl}
                mediaPath={image.thumbnail_url}
                version={image.uploaded_at}
                resizeMode="cover"
                fallbackIconSize={22}
              />
            </View>
            <View className="flex-1 justify-between">
              <View className="flex-row items-center justify-between">
                <TouchableOpacity
                  disabled={isBusy || image.is_primary}
                  onPress={() => void handleSetPrimary(image.id)}
                  className={`flex-row items-center gap-1 rounded-pill border px-2.5 py-1 ${
                    image.is_primary
                      ? "border-ink bg-ink"
                      : "border-border-subtle bg-surface"
                  }`}
                >
                  <Star
                    size={11}
                    color={image.is_primary ? "#FFFFFF" : colors.inkSecondary}
                    fill={image.is_primary ? "#FFFFFF" : "transparent"}
                  />
                  <Text
                    className={`text-[10px] font-semibold ${
                      image.is_primary ? "text-white" : "text-ink-secondary"
                    }`}
                  >
                    {image.is_primary ? "Primary" : "Set Primary"}
                  </Text>
                </TouchableOpacity>

                <View className="flex-row items-center gap-2">
                  <TouchableOpacity
                    disabled={isBusy}
                    onPress={() => handleReplace(image)}
                    className="p-1"
                  >
                    <RefreshCw size={15} color={colors.inkSecondary} />
                  </TouchableOpacity>
                  <TouchableOpacity
                    disabled={isBusy}
                    onPress={() => handleDelete(image)}
                    className="p-1"
                  >
                    <Trash2 size={15} color={colors.danger} />
                  </TouchableOpacity>
                </View>
              </View>

              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerClassName="gap-1.5 pt-2"
              >
                {IMAGE_TYPES.map((type) => {
                  const active = image.image_type === type;
                  return (
                    <TouchableOpacity
                      key={type}
                      disabled={isBusy}
                      onPress={() => void handleSetType(image.id, type)}
                      className={`rounded-pill border px-2.5 py-1 ${
                        active
                          ? "border-ink bg-accent-soft"
                          : "border-border-subtle bg-surface"
                      }`}
                    >
                      <Text
                        className={`text-[10px] font-semibold ${
                          active ? "text-ink" : "text-ink-muted"
                        }`}
                      >
                        {type}
                      </Text>
                    </TouchableOpacity>
                  );
                })}
              </ScrollView>
            </View>
          </View>
        );
      })}
    </Card>
  );
}
