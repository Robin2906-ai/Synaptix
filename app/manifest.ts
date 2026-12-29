import type { MetadataRoute } from "next";
import { SITE_DESCRIPTION } from "../lib/site";

/** Lets a phone or computer add Synaptix to its home screen. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Synaptix", short_name: "Synaptix",
    description: SITE_DESCRIPTION,
    start_url: "/", display: "standalone",
    background_color: "#faf9f6", theme_color: "#faf9f6",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
  };
}
