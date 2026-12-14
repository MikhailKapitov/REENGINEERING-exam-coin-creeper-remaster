import { useEffect, useReducer } from 'react';
import { loadData, saveData, login as apiLogin, register as apiRegister } from '../api';
import { DispatchContext, StateContext, initialState, reducer } from './data';

const TOKEN_KEY = 'token';
const SAVE_DELAY_MS = 1000;

// Only an invalid/expired token ends the session; a network error does not.
const failure = (err, prefix = '') =>
  err.status === 401 ? { type: 'LOGOUT' } : { type: 'ERROR', error: prefix + err.message };

export function DataProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, localStorage.getItem(TOKEN_KEY), initialState);
  const { token, loaded, version, balance, transactions, tags } = state;

  useEffect(() => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  }, [token]);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    loadData(token)
      .then(data => !cancelled && dispatch({ type: 'LOAD_SUCCESS', data }))
      .catch(err => !cancelled && dispatch(failure(err, 'Could not load your data: ')));
    return () => { cancelled = true; };
  }, [token]);

  // Debounced save: one request after the user stops editing for a second.
  useEffect(() => {
    if (!token || !loaded || version === 0) return;
    const timer = setTimeout(() => {
      saveData(token, { balance, transactions, tags })
        .then(() => dispatch({ type: 'SAVED' }))
        .catch(err => dispatch(failure(err, 'Not saved: ')));
    }, SAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [token, loaded, version, balance, transactions, tags]);

  const login = async creds => dispatch({ type: 'SET_TOKEN', token: (await apiLogin(creds)).token });
  const register = async creds => dispatch({ type: 'SET_TOKEN', token: (await apiRegister(creds)).token });
  const logout = () => dispatch({ type: 'LOGOUT' });

  return (
    <StateContext.Provider value={{ ...state, login, register, logout }}>
      <DispatchContext.Provider value={dispatch}>{children}</DispatchContext.Provider>
    </StateContext.Provider>
  );
}
