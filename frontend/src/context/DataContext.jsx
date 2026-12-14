import { useCallback, useEffect, useReducer, useRef } from 'react';
import { loadData, saveData, login as apiLogin, register as apiRegister } from '../api';
import { DispatchContext, StateContext, initialState, reducer } from './data';

const TOKEN_KEY = 'token';
const SAVE_DELAY_MS = 1000;

export function DataProvider({ children }) {
  const [state, dispatch] = useReducer(reducer, localStorage.getItem(TOKEN_KEY), initialState);
  const { token, loaded, version, loadAttempt, balance, transactions, tags } = state;

  // The current session's token, for callbacks of requests started in an earlier session.
  const currentToken = useRef(token);
  // The save waiting for the debounce timer: { token, data } or null.
  const pendingSave = useRef(null);

  useEffect(() => {
    currentToken.current = token;
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  }, [token]);

  // Results of a request only count if its session is still the current one;
  // only an invalid/expired token ends the session, a network error does not.
  const settle = useCallback((requestToken, prefix) => [
    () => currentToken.current === requestToken && dispatch({ type: 'SAVED' }),
    err => {
      if (currentToken.current !== requestToken) return;
      dispatch(err.status === 401 ? { type: 'LOGOUT' } : { type: 'ERROR', error: prefix + err.message });
    },
  ], []);

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    const [, onError] = settle(token, 'Could not load your data: ');
    loadData(token)
      .then(data => !cancelled && dispatch({ type: 'LOAD_SUCCESS', data }))
      .catch(err => !cancelled && onError(err));
    return () => { cancelled = true; };
  }, [token, loadAttempt, settle]);

  const send = useCallback((job, keepalive = false) => {
    if (pendingSave.current === job) pendingSave.current = null;
    const [onSaved, onError] = settle(job.token, 'Not saved: ');
    return saveData(job.token, job.data, { keepalive }).then(onSaved, onError);
  }, [settle]);

  // Send a save that is still waiting for its debounce timer right away.
  const flush = useCallback((keepalive = false) => {
    if (pendingSave.current) send(pendingSave.current, keepalive);
  }, [send]);

  // Debounced save: one request after the user stops editing for a second.
  useEffect(() => {
    if (!token || !loaded || version === 0) return;
    const job = { token, data: { balance, transactions, tags } };
    pendingSave.current = job;
    const timer = setTimeout(() => send(job), SAVE_DELAY_MS);
    return () => clearTimeout(timer);
  }, [token, loaded, version, balance, transactions, tags, send]);

  // Closing or reloading the tab inside the debounce window must not lose the last edit.
  useEffect(() => {
    const onHide = () => flush(true);
    window.addEventListener('pagehide', onHide);
    return () => window.removeEventListener('pagehide', onHide);
  }, [flush]);

  const login = async creds => {
    const { token: newToken } = await apiLogin(creds);
    flush();
    dispatch({ type: 'SET_TOKEN', token: newToken });
  };
  const register = async creds => {
    const { token: newToken } = await apiRegister(creds);
    flush();
    dispatch({ type: 'SET_TOKEN', token: newToken });
  };
  const logout = () => {
    flush();
    dispatch({ type: 'LOGOUT' });
  };

  return (
    <StateContext.Provider value={{ ...state, login, register, logout }}>
      <DispatchContext.Provider value={dispatch}>{children}</DispatchContext.Provider>
    </StateContext.Provider>
  );
}
