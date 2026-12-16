// import.meta.env as Vite fills it in the app's build. When the shell is consumed
// from its compiled package and a bundler leaves import.meta.env alone, it is empty
// and the defaults below apply.
type Env = { BASE_URL?: string; DEV?: boolean; VITE_BASEMAP_STYLE?: string; VITE_IMAGERY_TILES?: string };

export const env: Env = (import.meta as unknown as { env?: Env }).env ?? {};
