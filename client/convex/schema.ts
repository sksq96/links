import { defineSchema, defineTable } from "convex/server";
import { v } from "convex/values";

export default defineSchema({
  links: defineTable({
    title: v.string(),
    link: v.string(),
    ogdate: v.optional(v.string()),
    gmail_id: v.optional(v.string()),
  })
    .index("by_link", ["link"])
    .index("by_gmail_id", ["gmail_id"])
    .index("by_ogdate", ["ogdate"]),
});
