import React, { useState } from "react";
import {
  Alert,
  Image,
  Modal,
  ScrollView,
  Text,
  TouchableOpacity,
  View,
} from "react-native";
import * as ImagePicker from "expo-image-picker";
import { Camera, ImagePlus, Star, Trash2, X } from "lucide-react-native";

import { colors } from "../theme/tokens";
import type { ImageType } from "../types/api";
import { Card } from "./Card";

export interface DraftPhoto {
  uri: string;
  fileName?: string | null;
  mimeType?: string | null;
  imageType: ImageType;
  isPrimary: boolean;
}

const IMAGE_TYPES: ImageType[] = ["FRONT", "BACK", "DETAIL", "OTHER"];

interface PhotoManagerProps {
  photos: DraftPhoto[];
  onChange: (photos: DraftPhoto[]) => void;
}

export async function pickImageFromCamera(): Promise<{
  uri: string;
  fileName?: string | null;
  mimeType?: string | null;
} | null> {
  const permission = await ImagePicker.requestCameraPermissionsAsync();
  if (!permission.granted) {
    Alert.alert(
      "Camera permission needed",
      "Allow camera access in device settings to photograph clothing items."
    );
    return null;
  }
  const result = await ImagePicker.launchCameraAsync({
    mediaTypes: ["images"],
    quality: 0.9,
    allowsEditing: false,
  });
  if (result.canceled || result.assets.length === 0) {
    return null;
  }
  const asset = result.assets[0];
  return { uri: asset.uri, fileName: asset.fileName, mimeType: asset.mimeType };
}

export async function pickImagesFromGallery(
  allowsMultipleSelection: boolean = true
): Promise<
  Array<{ uri: string; fileName?: string | null; mimeType?: string | null }>
> {
  const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
  if (!permission.granted) {
    Alert.alert(
      "Photo library permission needed",
      "Allow photo library access to select existing clothing photographs."
    );
    return [];
  }
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ["images"],
    quality: 0.9,
    allowsMultipleSelection,
    selectionLimit: allowsMultipleSelection ? 6 : 1,
  });
  if (result.canceled || result.assets.length === 0) {
    return [];
  }
  return result.assets.map((asset) => ({
    uri: asset.uri,
    fileName: asset.fileName,
    mimeType: asset.mimeType,
  }));
}

export function PhotoManager({ photos, onChange }: PhotoManagerProps) {
  const [previewUri, setPreviewUri] = useState<string | null>(null);

  const appendAssets = (
    assets: Array<{ uri: string; fileName?: string | null; mimeType?: string | null }>
  ) => {
    if (assets.length === 0) {
      return;
    }
    const hasPrimary = photos.some((p) => p.isPrimary);
    const additions: DraftPhoto[] = assets.map((asset, idx) => ({
      ...asset,
      imageType: !hasPrimary && idx === 0 ? "FRONT" : "OTHER",
      isPrimary: !hasPrimary && idx === 0,
    }));
    onChange([...photos, ...additions]);
  };

  const handleCamera = async () => {
    const asset = await pickImageFromCamera();
    if (asset) {
      appendAssets([asset]);
    }
  };

  const handleGallery = async () => {
    const assets = await pickImagesFromGallery(true);
    appendAssets(assets);
  };

  const setPrimary = (index: number) => {
    onChange(
      photos.map((photo, idx) => ({
        ...photo,
        isPrimary: idx === index,
      }))
    );
  };

  const setType = (index: number, imageType: ImageType) => {
    onChange(
      photos.map((photo, idx) =>
        idx === index ? { ...photo, imageType } : photo
      )
    );
  };

  const removePhoto = (index: number) => {
    const removed = photos[index];
    const next = photos.filter((_, idx) => idx !== index);
    if (removed?.isPrimary && next.length > 0) {
      next[0] = { ...next[0], isPrimary: true };
    }
    onChange(next);
  };

  return (
    <Card className="gap-3">
      <View className="flex-row items-center justify-between">
        <Text className="text-xs font-semibold uppercase tracking-wider text-ink-secondary">
          Photographs ({photos.length})
        </Text>
        <Text className="text-[11px] text-ink-muted">Tap image to preview</Text>
      </View>

      <View className="flex-row gap-3">
        <TouchableOpacity
          onPress={() => void handleCamera()}
          className="flex-1 items-center justify-center rounded-control border border-dashed border-border-strong bg-canvas py-5"
        >
          <Camera size={22} color={colors.ink} strokeWidth={1.7} />
          <Text className="mt-1.5 text-xs font-semibold text-ink">Camera</Text>
        </TouchableOpacity>
        <TouchableOpacity
          onPress={() => void handleGallery()}
          className="flex-1 items-center justify-center rounded-control border border-dashed border-border-strong bg-canvas py-5"
        >
          <ImagePlus size={22} color={colors.ink} strokeWidth={1.7} />
          <Text className="mt-1.5 text-xs font-semibold text-ink">Gallery</Text>
        </TouchableOpacity>
      </View>

      {photos.length > 0 ? (
        <View className="gap-3 pt-1">
          {photos.map((photo, idx) => (
            <View
              key={`${photo.uri}-${idx}`}
              className="flex-row gap-3 rounded-control border border-border-subtle bg-canvas p-2.5"
            >
              <TouchableOpacity onPress={() => setPreviewUri(photo.uri)}>
                <Image
                  source={{ uri: photo.uri }}
                  className="h-24 w-20 rounded-control bg-[#F3F2EE]"
                  resizeMode="cover"
                />
              </TouchableOpacity>

              <View className="flex-1 justify-between">
                <View className="flex-row items-center justify-between">
                  <TouchableOpacity
                    onPress={() => setPrimary(idx)}
                    className={`flex-row items-center gap-1 rounded-pill border px-2.5 py-1 ${
                      photo.isPrimary
                        ? "border-ink bg-ink"
                        : "border-border-subtle bg-surface"
                    }`}
                  >
                    <Star
                      size={11}
                      color={photo.isPrimary ? "#FFFFFF" : colors.inkSecondary}
                      fill={photo.isPrimary ? "#FFFFFF" : "transparent"}
                    />
                    <Text
                      className={`text-[10px] font-semibold ${
                        photo.isPrimary ? "text-white" : "text-ink-secondary"
                      }`}
                    >
                      {photo.isPrimary ? "Primary" : "Set Primary"}
                    </Text>
                  </TouchableOpacity>

                  <TouchableOpacity
                    onPress={() => removePhoto(idx)}
                    className="p-1"
                  >
                    <Trash2 size={15} color={colors.danger} />
                  </TouchableOpacity>
                </View>

                <ScrollView
                  horizontal
                  showsHorizontalScrollIndicator={false}
                  contentContainerClassName="gap-1.5 pt-2"
                >
                  {IMAGE_TYPES.map((type) => {
                    const active = photo.imageType === type;
                    return (
                      <TouchableOpacity
                        key={type}
                        onPress={() => setType(idx, type)}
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
          ))}
        </View>
      ) : null}

      <Modal
        visible={previewUri !== null}
        transparent
        animationType="fade"
        onRequestClose={() => setPreviewUri(null)}
      >
        <View className="flex-1 items-center justify-center bg-black/90 p-5">
          <TouchableOpacity
            onPress={() => setPreviewUri(null)}
            className="absolute right-5 top-12 z-10 h-10 w-10 items-center justify-center rounded-pill bg-white/15"
          >
            <X size={20} color="#FFFFFF" />
          </TouchableOpacity>
          {previewUri ? (
            <Image
              source={{ uri: previewUri }}
              className="h-4/5 w-full rounded-card"
              resizeMode="contain"
            />
          ) : null}
        </View>
      </Modal>
    </Card>
  );
}
