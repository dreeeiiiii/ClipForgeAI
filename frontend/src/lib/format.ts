export function bytes(value: number | null | undefined): string { return value == null ? "Unknown" : `${(value / 1024 ** 3).toFixed(2)} GiB`; }
