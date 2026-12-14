import { Routes, Route, Navigate, Outlet } from 'react-router';
import { lazy, Suspense } from 'react';
import { useDataState } from './context/data';
import Header from './components/Header';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import Settings from './pages/Settings';

// Chart.js is only needed on the Stats page: load it on demand.
const Stats = lazy(() => import('./pages/Stats'));

function RequireAuth() {
  const { token } = useDataState();
  return token ? <Outlet /> : <Navigate to="/login" replace />;
}

export default function App() {
  const { error } = useDataState();
  return (
    <>
      <Header />
      {error && <p role="alert" className="error-banner">{error}</p>}
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />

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
