// @ts-check
import { defineConfig } from "astro/config";
import tailwindcss from "@tailwindcss/vite";

// 빌드 결과는 server/web 에 넣어 FastAPI 서버가 같은 주소에서 함께 제공합니다.
// 개발 중(npm run dev)에는 /api 요청을 로컬 API 서버(8000)로 넘깁니다.
export default defineConfig({
  outDir: "./server/web",
  vite: {
    plugins: [tailwindcss()],
    server: {
      proxy: { "/api": "http://127.0.0.1:8000" },
    },
  },
});
