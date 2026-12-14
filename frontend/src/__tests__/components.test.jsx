import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import AuthForm from '../components/AuthForm';
import { DataProvider } from '../context/DataContext';
import Dashboard from '../pages/Dashboard';
import * as api from '../api';

vi.mock('../api', async importOriginal => ({
  ...(await importOriginal()),
  loadData: vi.fn(),
  saveData: vi.fn(),
}));
vi.mock('../effects', () => ({ moneyBlast: vi.fn(), fireworkBlastEffect: vi.fn() }));

afterEach(cleanup);

describe('AuthForm', () => {
  it('shows the server error message', async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error('Invalid credentials'));
    render(
      <MemoryRouter>
        <AuthForm title="Login" submitLabel="Log in" onSubmit={onSubmit} alternative={{ text: '', to: '/', label: 'x' }} />
      </MemoryRouter>,
    );
    await userEvent.type(screen.getByLabelText('Email'), 'a@b.c');
    await userEvent.type(screen.getByLabelText('Password'), 'secret');
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', 'Invalid credentials');
    expect(onSubmit).toHaveBeenCalledWith({ email: 'a@b.c', password: 'secret' });
  });
});

describe('Dashboard', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.setItem('token', 'tok');
    api.saveData.mockResolvedValue({ success: true });
  });

  const renderDashboard = () =>
    render(
      <DataProvider>
        <Dashboard />
      </DataProvider>,
    );

  it('loads transactions, adds and deletes, and saves once after editing', async () => {
    api.loadData.mockResolvedValue({
      balance: 0,
      transactions: [{ id: 'a', name: 'Salary', amount: 1000, description: '', tag: 'other', date: '2026-12-01T09:00' }],
      tags: [{ id: 'other', name: 'Other' }],
    });
    renderDashboard();
    expect(await screen.findByDisplayValue('Salary')).toBeTruthy();
    expect(screen.getByText(/1000\.00/)).toBeTruthy();
    expect(api.saveData).not.toHaveBeenCalled(); // no redundant save right after loading

    await userEvent.click(screen.getByRole('button', { name: '+' }));
    expect(screen.getAllByPlaceholderText("Enter transaction's name...")).toHaveLength(2);

    await userEvent.click(screen.getAllByRole('button', { name: 'TRASH' })[1]); // delete "Salary"
    expect(screen.getByText(/0\.00/)).toBeTruthy();

    await waitFor(() => expect(api.saveData).toHaveBeenCalledTimes(1), { timeout: 3000 });
    const saved = api.saveData.mock.calls[0][1];
    expect(saved.transactions).toHaveLength(1);
    expect(saved.balance).toBe(0);
  });

  it('does not save (and overwrite server data) when loading failed', async () => {
    api.loadData.mockRejectedValue(Object.assign(new Error('Server unavailable'), { status: 502 }));
    renderDashboard();
    await userEvent.click(screen.getByRole('button', { name: '+' }));
    await new Promise(r => setTimeout(r, 1500));
    expect(api.saveData).not.toHaveBeenCalled();
    expect(localStorage.getItem('token')).toBe('tok'); // still logged in
  });
});
