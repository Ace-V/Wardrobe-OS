import React, { useEffect, useState } from "react";
import {
  ActivityIndicator,
  Image,
  Text,
  View,
  type ImageErrorEvent,
  type ImageResizeMode,
  type ImageStyle,
  type StyleProp,
} from "react-native";
import { Shirt } from "lucide-react-native";

import { colors } from "../theme/tokens";
import { resolveMediaUrl } from "../utils/format";

interface WardrobeImageProps {
  /** Image record ID (used for diagnostic logging). */
  imageId?: string;
  /** Configured laptop backend base URL (never localhost). */
  serverUrl: string;
  /** Relative API media path returned by backend (e.g. /api/v1/media/{id}/thumb). */
  mediaPath?: string | null;
  /** Cache-busting version string (typically uploaded_at). */
  version?: string;
  resizeMode?: ImageResizeMode;
  style?: StyleProp<ImageStyle>;
  className?: string;
  fallbackIconSize?: number;
  /** Show a compact label beneath the icon when an existing image fails to load. */
  showErrorLabel?: boolean;
}

export function WardrobeImage({
  imageId,
  serverUrl,
  mediaPath,
  version,
  resizeMode = "cover",
  style,
  className = "h-full w-full",
  fallbackIconSize = 30,
  showErrorLabel = false,
}: WardrobeImageProps) {
  const baseUri = mediaPath ? resolveMediaUrl(serverUrl, mediaPath) : "";
  const resolvedUri =
    baseUri && version
      ? `${baseUri}${baseUri.includes("?") ? "&" : "?"}v=${encodeURIComponent(version)}`
      : baseUri;

  const [loading, setLoading] = useState<boolean>(Boolean(resolvedUri));
  const [failed, setFailed] = useState<boolean>(false);

  useEffect(() => {
    setLoading(Boolean(resolvedUri));
    setFailed(false);
  }, [resolvedUri]);

  const handleError = (event: ImageErrorEvent) => {
    const nativeError = event.nativeEvent?.error ?? "Unknown image load error";
    console.warn("[WardrobeImage] Failed to load clothing image", {
      imageId: imageId ?? "unknown",
      url: resolvedUri,
      error: nativeError,
    });
    setLoading(false);
    setFailed(true);
  };

  if (!resolvedUri || failed) {
    return (
      <View className="h-full w-full items-center justify-center bg-[#F3F2EE]">
        <Shirt size={fallbackIconSize} color={colors.inkMuted} strokeWidth={1.4} />
        {failed && showErrorLabel ? (
          <Text className="mt-2 px-4 text-center text-xs text-ink-muted">
            Could not load image
          </Text>
        ) : null}
      </View>
    );
  }

  return (
    <View className="h-full w-full items-center justify-center bg-[#F3F2EE]">
      <Image
        source={{ uri: resolvedUri }}
        className={className}
        style={style}
        resizeMode={resizeMode}
        onLoadStart={() => setLoading(true)}
        onLoadEnd={() => setLoading(false)}
        onError={handleError}
      />
      {loading ? (
        <View className="absolute inset-0 items-center justify-center bg-[#F3F2EE]/70">
          <ActivityIndicator size="small" color={colors.inkMuted} />
        </View>
      ) : null}
    </View>
  );
}
