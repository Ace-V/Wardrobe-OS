import type { NavigatorScreenParams } from "@react-navigation/native";

export type TabParamList = {
  Home: undefined;
  Wardrobe:
    | {
        categoryId?: string;
        subcategoryId?: string;
        title?: string;
      }
    | undefined;
  AddItem: undefined;
  Categories: undefined;
  Suggestions: undefined;
  Settings: undefined;
};

export type RootStackParamList = {
  MainTabs: NavigatorScreenParams<TabParamList> | undefined;
  ItemDetail: { itemId: string; title?: string };
  EditItem: { itemId: string };
  CategoryDetail: { categoryId: string; title: string };
};
