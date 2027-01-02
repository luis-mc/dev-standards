export function formatDate(d: Date): string {
  return d.toISOString();
}

export function formatLegacy(d: Date): string {
  return formatDate(d);
}

export const unusedConst = (x: number) => x * 2;
