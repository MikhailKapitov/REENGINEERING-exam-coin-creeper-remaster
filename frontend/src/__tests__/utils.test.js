import { describe, expect, it } from 'vitest';
import { NO_FILTER, filterByDate, localDateTimeNow, newTransaction, sumAmounts } from '../utils';

const txns = [
  { id: 'a', amount: 100, date: '2026-12-01T10:00' },
  { id: 'b', amount: -40, date: '2026-12-10T10:00' },
  { id: 'c', amount: 5.5, date: '2026-12-20T10:00' },
];

describe('filterByDate', () => {
  it('returns the same array when the filter is off', () => {
    expect(filterByDate(txns, { ...NO_FILTER, start: '2026-12-15T00:00' })).toBe(txns);
  });
  it('keeps transactions within inclusive bounds', () => {
    const f = { enabled: true, start: '2026-12-01T10:00', end: '2026-12-10T10:00' };
    expect(filterByDate(txns, f).map(t => t.id)).toEqual(['a', 'b']);
  });
  it('treats empty bounds as open', () => {
    expect(filterByDate(txns, { enabled: true, start: '2026-12-05T00:00', end: '' }).map(t => t.id)).toEqual(['b', 'c']);
  });
});

it('sums amounts', () => {
  expect(sumAmounts(txns)).toBe(65.5);
  expect(sumAmounts([])).toBe(0);
});

describe('dates', () => {
  it('uses local time, not UTC (regression: legacy used toISOString)', () => {
    // 16:30 UTC is 21:30 in UTC+5 (TZ is set in vite.config.js)
    expect(localDateTimeNow(new Date('2026-12-14T16:30:00Z'))).toBe('2026-12-14T21:30');
  });
  it('creates empty transactions tagged "other" with a unique id', () => {
    const a = newTransaction();
    expect(a).toMatchObject({ name: '', amount: 0, description: '', tag: 'other' });
    expect(a.date).toMatch(/^\d{4}-\d\d-\d\dT\d\d:\d\d$/);
    expect(newTransaction().id).not.toBe(a.id);
  });
});
