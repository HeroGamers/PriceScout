import { sveltekit } from "@sveltejs/kit/vite";
import { fileURLToPath } from "node:url";
import { searchForWorkspaceRoot } from "vite";

export default {
  plugins: [sveltekit()],
  server: {
    proxy: { "/api": "http://127.0.0.1:8765" },
    fs: {
      allow: [
        searchForWorkspaceRoot(process.cwd()),
        fileURLToPath(new URL("../shared", import.meta.url)),
      ],
    },
  },
};
