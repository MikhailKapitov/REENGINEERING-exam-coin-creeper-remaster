// State shape, reducer and hooks for the user's data (pure, so it can be unit-tested).
import { createContext, useContext } from 'react';
import { sumAmounts } from '../utils';

export const OTHER_TAG = { id: 'other', name: 'Other' };

export const StateContext = createContext(null);
export const DispatchContext = createContext(null);
export const useDataState = () => useContext(StateContext);
export const useDataDispatch = () => useContext(DispatchContext);

// `loaded`: server data has arrived (never save before that, or an empty local
// state could overwrite it). `version`: counts local edits; each new version is saved.
export function initialState(token = null) {
  return { token, balance: 0, transactions: [], tags: [OTHER_TAG], loaded: false, version: 0, error: null, loadAttempt: 0 };
}

function edit(state, changes) {
  const next = { ...state, ...changes, version: state.version + 1 };
  if (changes.transactions) next.balance = sumAmounts(changes.transactions);
  return next;
}

export function reducer(state, action) {
  switch (action.type) {
    case 'SET_TOKEN':
      // A new session starts empty: never carry the previous user's data over.
      return initialState(action.token);
    case 'RETRY_LOAD':
      return { ...state, error: null, loadAttempt: state.loadAttempt + 1 };
    case 'LOGOUT':
      return initialState();
    case 'LOAD_SUCCESS': {
      const transactions = action.data.transactions ?? [];
      const tags = action.data.tags ?? [];
      const hasOther = tags.some(t => t.id === OTHER_TAG.id);
      return {
        ...state, loaded: true, error: null, transactions, balance: sumAmounts(transactions),
        tags: hasOther ? tags : [...tags, OTHER_TAG],
        version: hasOther ? 0 : 1, // saving once adds the missing "Other" tag on the server
      };
    }
    case 'ERROR':
      return { ...state, error: action.error };
    case 'SAVED':
      return state.error ? { ...state, error: null } : state;
    case 'ADD_TXN':
      return edit(state, { transactions: [action.txn, ...state.transactions] });
    case 'UPDATE_TXN':
      return edit(state, { transactions: state.transactions.map(t => (t.id === action.txn.id ? action.txn : t)) });
    case 'DELETE_TXN':
      return edit(state, { transactions: state.transactions.filter(t => t.id !== action.id) });
    case 'ADD_TAG':
      return edit(state, { tags: [...state.tags, action.tag] });
    case 'DELETE_TAG':
      if (action.id === OTHER_TAG.id) return state;
      return edit(state, {
        tags: state.tags.filter(t => t.id !== action.id),
        transactions: state.transactions.map(t => (t.tag === action.id ? { ...t, tag: OTHER_TAG.id } : t)),
      });
    default:
      throw new Error(`Unknown action: ${action.type}`);
  }
}
