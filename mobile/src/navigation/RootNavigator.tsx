import React from "react";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { Grid2X2, Home, PlusCircle, Settings, Shirt, Sparkles } from "lucide-react-native";

import { AddItemScreen } from "../screens/AddItemScreen";
import { CategoriesScreen } from "../screens/CategoriesScreen";
import { CategoryDetailScreen } from "../screens/CategoryDetailScreen";
import { EditItemScreen } from "../screens/EditItemScreen";
import { HomeScreen } from "../screens/HomeScreen";
import { ItemDetailScreen } from "../screens/ItemDetailScreen";
import { SettingsScreen } from "../screens/SettingsScreen";
import { SuggestionsScreen } from "../screens/SuggestionsScreen";
import { WardrobeScreen } from "../screens/WardrobeScreen";
import { colors } from "../theme/tokens";
import type { RootStackParamList, TabParamList } from "../types/navigation";

const Tab = createBottomTabNavigator<TabParamList>();
const Stack = createNativeStackNavigator<RootStackParamList>();

function MainTabs() {
  return (
    <Tab.Navigator
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.ink,
        tabBarInactiveTintColor: colors.inkMuted,
        tabBarStyle: {
          backgroundColor: colors.surface,
          borderTopColor: colors.borderSubtle,
          height: 64,
          paddingBottom: 10,
          paddingTop: 8,
        },
        tabBarLabelStyle: {
          fontSize: 11,
          fontWeight: "600",
        },
      }}
    >
      <Tab.Screen
        name="Home"
        component={HomeScreen}
        options={{
          tabBarIcon: ({ color, size }) => (
            <Home color={color} size={size - 2} strokeWidth={1.8} />
          ),
        }}
      />
      <Tab.Screen
        name="Wardrobe"
        component={WardrobeScreen}
        options={{
          tabBarIcon: ({ color, size }) => (
            <Shirt color={color} size={size - 2} strokeWidth={1.8} />
          ),
        }}
      />
      <Tab.Screen
        name="AddItem"
        component={AddItemScreen}
        options={{
          title: "Add Item",
          tabBarIcon: ({ color, size }) => (
            <PlusCircle color={color} size={size - 1} strokeWidth={1.8} />
          ),
        }}
      />
      <Tab.Screen
        name="Categories"
        component={CategoriesScreen}
        options={{
          tabBarIcon: ({ color, size }) => (
            <Grid2X2 color={color} size={size - 2} strokeWidth={1.8} />
          ),
        }}
      />
      <Tab.Screen
        name="Suggestions"
        component={SuggestionsScreen}
        options={{
          tabBarIcon: ({ color, size }) => (
            <Sparkles color={color} size={size - 2} strokeWidth={1.8} />
          ),
        }}
      />
      <Tab.Screen
        name="Settings"
        component={SettingsScreen}
        options={{
          tabBarIcon: ({ color, size }) => (
            <Settings color={color} size={size - 2} strokeWidth={1.8} />
          ),
        }}
      />
    </Tab.Navigator>
  );
}

export function RootNavigator() {
  return (
    <Stack.Navigator
      screenOptions={{
        headerStyle: { backgroundColor: colors.surface },
        headerTintColor: colors.ink,
        headerTitleStyle: { fontWeight: "600", fontSize: 16 },
        headerShadowVisible: false,
        contentStyle: { backgroundColor: colors.canvas },
      }}
    >
      <Stack.Screen
        name="MainTabs"
        component={MainTabs}
        options={{ headerShown: false }}
      />
      <Stack.Screen
        name="ItemDetail"
        component={ItemDetailScreen}
        options={({ route }) => ({
          title: route.params.title ?? "Item Details",
          headerBackTitle: "Back",
        })}
      />
      <Stack.Screen
        name="EditItem"
        component={EditItemScreen}
        options={{
          title: "Edit Item",
          headerBackTitle: "Cancel",
        }}
      />
      <Stack.Screen
        name="CategoryDetail"
        component={CategoryDetailScreen}
        options={({ route }) => ({
          title: route.params.title,
          headerBackTitle: "Categories",
        })}
      />
    </Stack.Navigator>
  );
}
