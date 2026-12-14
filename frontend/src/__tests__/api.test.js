import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, login, register } from '../api';

afterEach(() => vi.unstubAllGlobals());

function stubFetch(status, body) {
  const fetch = vi.fn().mockResolvedValue({
    ok: status < 400, status,
    json: () => (body === undefined ? Promise.reject(new SyntaxError('not json')) : Promise.resolve(body)),
  });
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

describe('api', () => {
  it('sends the same SHA-256 hex digest as the legacy crypto-js code', async () => {
    const fetch = stubFetch(200, { token: 't' });
    await register({ email: 'a@b.c', password: 'пароль🔑 with spaces' });
    const [url, opts] = fetch.mock.calls[0];
    expect(url).toBe('/api/register');
    // expected value computed with crypto-js 4.2.0 (the v1.0-legacy dependency)
    expect(JSON.parse(opts.body).password).toBe('16935d7049c5faa0a358a015365096a466456edfd361c6043e0299cb9d82136a');
  });

  it('turns error responses into ApiError with the status', async () => {
    stubFetch(401, { error: 'Invalid credentials' });
    const err = await login({ email: 'a@b.c', password: 'x' }).catch(e => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ message: 'Invalid credentials', status: 401 });
  });

  it('survives a non-JSON error page (e.g. 502 from the proxy)', async () => {
    stubFetch(502, undefined);
    await expect(login({ email: 'a@b.c', password: 'x' })).rejects.toMatchObject({ status: 502 });
  });
});
