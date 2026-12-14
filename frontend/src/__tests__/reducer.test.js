import { describe, expect, it } from 'vitest';
import { OTHER_TAG, initialState, reducer } from '../context/data';

const txn = (id, amount, tag = 'other') => ({ id, name: id, amount, description: '', tag, date: '2026-12-14T10:00' });
const loaded = data => reducer(initialState('tok'), { type: 'LOAD_SUCCESS', data });

describe('reducer', () => {
  it('loads server data without marking it as edited', () => {
    const s = loaded({ balance: 999, transactions: [txn('a', 10), txn('b', -3)], tags: [OTHER_TAG] });
    expect(s).toMatchObject({ loaded: true, version: 0, balance: 7 }); // balance derived, not trusted
  });

  it('adds a missing "Other" tag on load and schedules a save', () => {
    const s = loaded({ transactions: [], tags: [{ id: 'x', name: 'Food' }] });
    expect(s.tags.map(t => t.id)).toEqual(['x', 'other']);
    expect(s.version).toBe(1);
  });

  it('keeps the balance in sync on add / update / delete', () => {
    let s = loaded({ transactions: [], tags: [OTHER_TAG] });
    s = reducer(s, { type: 'ADD_TXN', txn: txn('a', 0) });
    s = reducer(s, { type: 'ADD_TXN', txn: txn('b', 50) });
    expect(s.transactions.map(t => t.id)).toEqual(['b', 'a']); // newest first
    s = reducer(s, { type: 'UPDATE_TXN', txn: txn('a', -20) });
    expect(s.balance).toBe(30);
    s = reducer(s, { type: 'DELETE_TXN', id: 'b' });
    expect(s.balance).toBe(-20);
    expect(s.version).toBe(4);
  });

  it('only replaces the edited transaction object', () => {
    const s = loaded({ transactions: [txn('a', 1), txn('b', 2)], tags: [OTHER_TAG] });
    const next = reducer(s, { type: 'UPDATE_TXN', txn: txn('a', 5) });
    expect(next.transactions[1]).toBe(s.transactions[1]); // lets memoized cards skip re-rendering
  });

  it('moves transactions to "Other" when their tag is deleted', () => {
    const food = { id: 'food', name: 'Food' };
    let s = loaded({ transactions: [txn('a', 1, 'food')], tags: [OTHER_TAG, food] });
    s = reducer(s, { type: 'DELETE_TAG', id: 'food' });
    expect(s.tags).toEqual([OTHER_TAG]);
    expect(s.transactions[0].tag).toBe('other');
  });

  it('never deletes the "Other" tag', () => {
    const s = loaded({ transactions: [], tags: [OTHER_TAG] });
    expect(reducer(s, { type: 'DELETE_TAG', id: 'other' })).toBe(s);
  });

  it('resets everything on logout', () => {
    const s = reducer(loaded({ transactions: [txn('a', 1)], tags: [OTHER_TAG] }), { type: 'LOGOUT' });
    expect(s).toEqual(initialState());
  });

  it('rejects unknown actions', () => {
    expect(() => reducer(initialState(), { type: 'NOPE' })).toThrow('Unknown action');
  });
});

describe('sessions', () => {
  it('starts a clean session on a new token (no data carried over to another user)', () => {
    let s = loaded({ transactions: [txn('a', 5)], tags: [OTHER_TAG] });
    s = reducer(s, { type: 'ADD_TXN', txn: txn('b', 1) });
    expect(reducer(s, { type: 'SET_TOKEN', token: 'other' })).toEqual(initialState('other'));
  });

  it('retries a failed load', () => {
    const failed = reducer(initialState('tok'), { type: 'ERROR', error: 'offline' });
    expect(reducer(failed, { type: 'RETRY_LOAD' })).toMatchObject({ error: null, loadAttempt: 1, loaded: false });
  });
});
