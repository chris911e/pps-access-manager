const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium" });
const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export const formatDate = (iso: string) => date.format(new Date(iso));
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));

const DAY = 24 * 60 * 60 * 1000;

/** Full days until a date, rounded up, so that a new 7-day key shows 7. */
export const daysUntil = (iso: string, now = Date.now()) =>
  Math.max(0, Math.ceil((new Date(iso).getTime() - now) / DAY));

export const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;
