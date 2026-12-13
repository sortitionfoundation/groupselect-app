/// <reference types="svelte" />
/// <reference types="vite/client" />

declare module "@sf/base-app/worker?worker&url" {
  const url: string;
  export default url;
}
