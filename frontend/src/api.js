import { sha256 } from '@noble/hashes/sha2.js';
import { bytesToHex, utf8ToBytes } from '@noble/hashes/utils.js';

// Same origin as the page: nginx (production) or the Vite dev server proxies /api to the backend.
export const BASE_URL = '/api';

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

async function request(path, opts = {}) {
  const res = await fetch(`${BASE_URL}${path}`, opts);
  const payload = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(payload.error || 'Server unavailable, please try again later', res.status);
  return payload;
}

export function register({ email, password }) {
  password = bytesToHex(sha256(utf8ToBytes(password)));
  return request('/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
}

export function login({ email, password }) {
  password = bytesToHex(sha256(utf8ToBytes(password)));
  return request('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  });
}

export function loadData(token) {
  return request('/data', {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
  });
}

// keepalive: lets a save started while the page is being closed still complete
// (browsers cap keepalive bodies at 64 KB; larger saves may not survive a closing tab).
export function saveData(token, data, { keepalive = false } = {}) {
  return request('/data', {
    method: 'POST',
    keepalive,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  });
}
