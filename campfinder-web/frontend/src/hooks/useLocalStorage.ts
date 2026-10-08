import { useEffect, useState } from "react";

// Bump the key's version suffix when the stored shape changes; old values are then ignored.
export function useLocalStorage<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = localStorage.getItem(key);
      return raw === null ? initial : (JSON.parse(raw) as T);
    } catch {
      return initial; // private mode, blocked storage, or corrupt JSON
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // storage unavailable: preferences just won't persist
    }
  }, [key, value]);

  return [value, setValue] as const;
}
