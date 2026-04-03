/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE?: string;
  /** 推荐；本地与根目录 `SIGNALX_API_KEY` 一致即可（仅经 TS，勿用于公网构建）。 */
  readonly VITE_ALPHAENGINE_API_KEY?: string;
  /** @deprecated 使用 `VITE_ALPHAENGINE_API_KEY` */
  readonly VITE_SIGNALX_API_KEY?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
