import { create } from "zustand";

interface NavigationState { expanded: boolean; toggle: () => void }
export const useNavigation = create<NavigationState>((set) => ({ expanded: true, toggle: () => set((state) => ({ expanded: !state.expanded })) }));
