import { query, mutation, internalMutation } from "./_generated/server";
import { v } from "convex/values";

export const list = query({
  args: {},
  handler: async (ctx) => {
    return await ctx.db.query("links").withIndex("by_ogdate").order("desc").collect();
  },
});

export const insert = mutation({
  args: {
    title: v.string(),
    link: v.string(),
    ogdate: v.optional(v.string()),
    gmail_id: v.optional(v.string()),
  },
  handler: async (ctx, args) => {
    // Dedupe by link
    const existing = await ctx.db
      .query("links")
      .withIndex("by_link", (q) => q.eq("link", args.link))
      .first();
    if (existing) return null;
    return await ctx.db.insert("links", args);
  },
});

export const insertBatch = mutation({
  args: {
    items: v.array(
      v.object({
        title: v.string(),
        link: v.string(),
        ogdate: v.optional(v.string()),
        gmail_id: v.optional(v.string()),
      })
    ),
  },
  handler: async (ctx, args) => {
    let added = 0;
    for (const item of args.items) {
      const existing = await ctx.db
        .query("links")
        .withIndex("by_link", (q) => q.eq("link", item.link))
        .first();
      if (!existing) {
        await ctx.db.insert("links", item);
        added++;
      }
    }
    return added;
  },
});
