import { Routes, Route, Navigate, Outlet } from 'react-router';
import { lazy, Suspense } from 'react';
import { useDataDispatch, useDataState } from './context/data';
import Header from './components/Header';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Settings from './pages/Settings';

// Chart.js is only needed on the Stats page: load it on demand.
const Stats = lazy(() => import('./pages/Stats'));

// Pages that need a session show nothing editable until the user's data has
// loaded: edits made before that would be discarded by the load.
function RequireAuth() {
  const { token, loaded, error } = useDataState();
  const dispatch = useDataDispatch();
  if (!token) return <Navigate to="/login" replace />;
  if (loaded) return <Outlet />;
  return (
    <div className="load-status" role="status">
      {error ? (
        <>
          <p>{error}</p>
          <button onClick={() => dispatch({ type: 'RETRY_LOAD' })}>Retry</button>
        </>
      ) : (
        <p>Loading…</p>
      )}
    </div>
  );
}

// Login and registration only make sense without a session.
function GuestOnly() {
  const { token } = useDataState();
  return token ? <Navigate to="/dashboard" replace /> : <Outlet />;
}

export default function App() {
  const { error, loaded } = useDataState();
  return (
    <>
      <Header />
      {loaded && error && <p role="alert" className="error-banner">{error}</p>}
      <Routes>
        <Route element={<GuestOnly />}>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
        </Route>

        <Route element={<RequireAuth />}>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/stats" element={<Suspense fallback={null}><Stats /></Suspense>} />
          <Route path="/settings" element={<Settings />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
