/** Build list-page URLs from the current search params, dropping empty values. */
export type Params = Record<string, string | undefined>;

export function hrefWith(base: string, params: Params, updates: Params): string {
  const next = new URLSearchParams();
  for (const [key, value] of Object.entries({ ...params, ...updates })) {
    if (value) next.set(key, value);
  }
  const qs = next.toString();
  return qs ? `${base}?${qs}` : base;
}

/** Read a single string from Next's searchParams value. */
export const one = (value: string | string[] | undefined) =>
  Array.isArray(value) ? value[0] : value;

export const pageOf = (value: string | string[] | undefined) => {
  const page = Number(one(value));
  return Number.isInteger(page) && page > 0 ? page : 1;
};
