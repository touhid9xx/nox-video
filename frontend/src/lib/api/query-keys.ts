/** TanStack Query key factory: one namespace per resource (never inline keys). */

export type VideoListFilters = Record<string, string | number | boolean | undefined>;

export const videoKeys = {
  all: ["videos"] as const,
  list: (filters: VideoListFilters = {}) => [...videoKeys.all, "list", filters] as const,
  byId: (id: string) => [...videoKeys.all, "detail", id] as const,
};

export const jobKeys = {
  all: ["jobs"] as const,
  byId: (id: string) => [...jobKeys.all, "detail", id] as const,
  listByVideo: (videoId: string) => [...jobKeys.all, "by-video", videoId] as const,
};

export const reportKeys = {
  all: ["reports"] as const,
  list: () => [...reportKeys.all, "list"] as const,
  byId: (id: string) => [...reportKeys.all, "detail", id] as const,
  metrics: (id: string) => [...reportKeys.all, "metrics", id] as const,
};

export const modelKeys = {
  all: ["models"] as const,
  list: () => [...modelKeys.all, "list"] as const,
};

export const dashboardKeys = {
  all: ["dashboard"] as const,
  kpis: () => [...dashboardKeys.all, "kpis"] as const,
};
