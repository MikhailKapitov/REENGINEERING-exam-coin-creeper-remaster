// Session handling in DataProvider + App: the scenarios found in the independent review.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { useEffect } from 'react';
import App from '../App';
import { DataProvider } from '../context/DataContext';
import { useDataState } from '../context/data';
import Dashboard from '../pages/Dashboard';
import * as api from '../api';

vi.mock('../api', async importOriginal => ({
  ...(await importOriginal()),
  loadData: vi.fn(),
  saveData: vi.fn(),
  login: vi.fn(),
}));
vi.mock('../effects', () => ({ moneyBlast: vi.fn() }));

const OTHER = { id: 'other', name: 'Other' };
const dataOf = name => ({
  balance: 1,
  transactions: [{ id: name, name, amount: 1, description: '', tag: 'other', date: '2026-12-01T09:00' }],
  tags: [OTHER],
});

let session;
function Expose() {
  const state = useDataState();
  useEffect(() => {
    session = state;
  });
  return null;
}

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  api.saveData.mockResolvedValue({ success: true });
});
afterEach(cleanup);

describe('DataProvider sessions', () => {
  it("never saves one user's data under another user's token", async () => {
    localStorage.setItem('token', 'token-A');
    // B's data arrives only after the 1 s save debounce: the window in which the old code saved A's data as B's.
    api.loadData.mockImplementation(t => t === 'token-A'
      ? Promise.resolve(dataOf('A-data'))
      : new Promise(r => setTimeout(() => r(dataOf('B-data')), 1500)));
    api.login.mockResolvedValue({ token: 'token-B' });
    render(<DataProvider><Dashboard /><Expose /></DataProvider>);
    await screen.findByDisplayValue('A-data');

    await userEvent.click(screen.getByRole('button', { name: '+' }));      // A edits...
    await act(() => session.login({ email: 'b@x', password: 'pw' }));     // ...and B logs in
    await screen.findByDisplayValue('B-data', {}, { timeout: 3000 });
    await new Promise(r => setTimeout(r, 1200));                          // past another debounce

    const calls = api.saveData.mock.calls.map(([token, data]) => [token, data.transactions.map(t => t.name)]);
    expect(calls).toEqual([['token-A', ['', 'A-data']]]);                 // A's edit flushed with A's token only
  });

  it('sends a pending save when the user logs out right after an edit', async () => {
    localStorage.setItem('token', 'tok');
    api.loadData.mockResolvedValue(dataOf('kept'));
    render(<DataProvider><Dashboard /><Expose /></DataProvider>);
    await screen.findByDisplayValue('kept');
    await userEvent.click(screen.getByRole('button', { name: '+' }));
    act(() => session.logout());                                          // within the 1 s debounce
    expect(api.saveData).toHaveBeenCalledTimes(1);
    expect(api.saveData.mock.calls[0][0]).toBe('tok');
    expect(api.saveData.mock.calls[0][1].transactions).toHaveLength(2);
  });

  it('ends the session when the token is rejected (401)', async () => {
    localStorage.setItem('token', 'expired');
    api.loadData.mockRejectedValue(Object.assign(new Error('Invalid token'), { status: 401 }));
    render(<DataProvider><Expose /></DataProvider>);
    await waitFor(() => expect(session.token).toBeNull());
    expect(localStorage.getItem('token')).toBeNull();
  });
});

describe('App routing', () => {
  const renderApp = path =>
    render(<MemoryRouter initialEntries={[path]}><DataProvider><App /></DataProvider></MemoryRouter>);

  it('shows Retry instead of an editable page when loading fails, and recovers', async () => {
    localStorage.setItem('token', 'tok');
    api.loadData
      .mockRejectedValueOnce(Object.assign(new Error('Server unavailable'), { status: 502 }))
      .mockResolvedValueOnce(dataOf('after-retry'));
    renderApp('/dashboard');
    await userEvent.click(await screen.findByRole('button', { name: 'Retry' }));
    expect(await screen.findByDisplayValue('after-retry')).toBeTruthy();
    expect(api.loadData).toHaveBeenCalledTimes(2);
  });

  it('sends a logged-in user away from the login page', async () => {
    localStorage.setItem('token', 'tok');
    api.loadData.mockResolvedValue(dataOf('home'));
    renderApp('/login');
    expect(await screen.findByDisplayValue('home')).toBeTruthy();
    expect(screen.queryByRole('heading', { name: 'Login' })).toBeNull();
  });
});
