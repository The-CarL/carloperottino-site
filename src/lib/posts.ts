import { getCollection } from 'astro:content';
import type { CollectionEntry } from 'astro:content';

export type BlogPost = CollectionEntry<'blog'>;

/**
 * Derive a URL slug from a post id.
 * Strips the optional YYYY_MM_DD- date prefix used for filesystem sorting.
 */
export function getPostSlug(post: BlogPost): string {
  return post.id.replace(/^\d{4}_\d{2}_\d{2}-/, '');
}

/**
 * Get blog posts, sorted newest-first. Include drafts in dev and Vercel previews.
 */
export async function getPublishedPosts(): Promise<BlogPost[]> {
  const includeDrafts = import.meta.env.DEV || import.meta.env.VERCEL_ENV === 'preview';
  const posts = await getCollection('blog', ({ data }) => includeDrafts || !data.draft);
  return posts.sort((a, b) => b.data.date.valueOf() - a.data.date.valueOf());
}

/**
 * Get all unique tags from published posts with their counts.
 */
export async function getAllTags(): Promise<Map<string, number>> {
  const posts = await getPublishedPosts();
  const tagMap = new Map<string, number>();
  for (const post of posts) {
    for (const tag of post.data.tags) {
      tagMap.set(tag, (tagMap.get(tag) || 0) + 1);
    }
  }
  return tagMap;
}

/**
 * Get published posts matching a specific tag.
 */
export async function getPostsByTag(tag: string): Promise<BlogPost[]> {
  const posts = await getPublishedPosts();
  return posts.filter((post) => post.data.tags.includes(tag));
}
