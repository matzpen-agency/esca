import createClient from "openapi-fetch";
import type { paths } from "./schema";

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:7010";

export const client = createClient<paths>({
  baseUrl: API_URL,
});

// Helper to set auth header globally if needed
export const setAuthToken = (token: string) => {
  client.use({
    onRequest: ({ request }) => {
      request.headers.set("Authorization", `Bearer ${token}`);
    },
  });
};
