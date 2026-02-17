"use client";

import { ConvexProvider as Provider, ConvexReactClient } from "convex/react";

const convex = new ConvexReactClient(process.env.NEXT_PUBLIC_CONVEX_URL);

export function ConvexProvider({ children }) {
  return <Provider client={convex}>{children}</Provider>;
}
