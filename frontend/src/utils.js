import { v4 as uuidv4 } from 'uuid';

export const NO_FILTER = { start: '', end: '', enabled: false };

/** Transactions whose date lies in [start, end] (either bound optional) when the filter is on. */
export function filterByDate(transactions, { start, end, enabled }) {
  if (!enabled) return transactions;
  return transactions.filter(t => (!start || t.date >= start) && (!end || t.date <= end));
}

export const sumAmounts = transactions => transactions.reduce((sum, t) => sum + t.amount, 0);

/** Local time as a datetime-local value ("2026-12-14T21:30"). toISOString() alone gives UTC. */
export function localDateTimeNow(now = new Date()) {
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

export function newTransaction() {
  return { id: uuidv4(), name: '', amount: 0, description: '', tag: 'other', date: localDateTimeNow() };
}
