// ponytail: in-memory, per-process, never evicts expired keys. On Netlify this only
// survives warm invocations. Move to Netlify Blobs if cold-start refetches hurt.
const store = new Map<string, { at: number; value: unknown }>();

export async function cached<T>(
  key: string,
  ttlMs: number,
  load: () => Promise<T>,
): Promise<{ value: T; ageS: number }> {
  const hit = store.get(key);
  if (hit && Date.now() - hit.at < ttlMs) {
    return { value: hit.value as T, ageS: Math.round((Date.now() - hit.at) / 1000) };
  }
  const value = await load();
  store.set(key, { at: Date.now(), value });
  return { value, ageS: 0 };
}
