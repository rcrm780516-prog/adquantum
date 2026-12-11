import { create } from "zustand";
import type { BriefRequest, CampaignStrategy, CompetitorAd, VectorMatch } from "../types/api";

/** Estado del asistente Estrategia IA → Creativos → Lanzamiento Meta (en memoria). */
interface DraftState {
  brief: BriefRequest | null;
  strategy: CampaignStrategy | null;
  matches: VectorMatch[];
  competitorAds: CompetitorAd[];
  adsLibrarySource: string | null;
  adsLibraryUrl: string | null;
  referenceB64: string | null;
  images: { prompt: string; image_b64: string; aspect_ratio?: string }[];
  selectedImage: number | null;
  selectedCopy: number | null;
  setBriefResult: (
    brief: BriefRequest,
    strategy: CampaignStrategy,
    matches: VectorMatch[],
    competitorAds?: CompetitorAd[],
    adsLibrarySource?: string | null,
    adsLibraryUrl?: string | null,
  ) => void;
  setReference: (b64: string | null) => void;
  setImages: (imgs: { prompt: string; image_b64: string; aspect_ratio?: string }[]) => void;
  selectImage: (i: number | null) => void;
  selectCopy: (i: number | null) => void;
  reset: () => void;
}

const empty = {
  brief: null,
  strategy: null,
  matches: [],
  competitorAds: [],
  adsLibrarySource: null,
  adsLibraryUrl: null,
  referenceB64: null,
  images: [],
  selectedImage: null,
  selectedCopy: null,
};

export const useDraft = create<DraftState>()((set) => ({
  ...empty,
  setBriefResult: (brief, strategy, matches, competitorAds = [], adsLibrarySource = null, adsLibraryUrl = null) =>
    set({
      brief,
      strategy,
      matches,
      competitorAds,
      adsLibrarySource,
      adsLibraryUrl,
      images: [],
      selectedImage: null,
      selectedCopy: 0,
    }),
  setReference: (referenceB64) => set({ referenceB64 }),
  setImages: (images) => set({ images, selectedImage: images.length ? 0 : null }),
  selectImage: (selectedImage) => set({ selectedImage }),
  selectCopy: (selectedCopy) => set({ selectedCopy }),
  reset: () => set(empty),
}));
