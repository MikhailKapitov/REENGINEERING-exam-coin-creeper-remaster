import { useState } from 'react';
import { Link, useNavigate } from 'react-router';

/** Shared by the Login and Register pages (previously two copies of the same form). */
export default function AuthForm({ title, submitLabel, onSubmit, alternative }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const nav = useNavigate();

  const submit = async e => {
    e.preventDefault();
    try {
      await onSubmit({ email, password });
      nav('/dashboard');
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="modal" style={{ display: 'block' }}>
      <div className="modal-content">
        <h2>{title}</h2>
        {error && <p role="alert" style={{ color: 'red' }}>{error}</p>}
        <form onSubmit={submit}>
          <label htmlFor="auth-email">Email</label>
          <input id="auth-email" type="email" required value={email} onChange={e => setEmail(e.target.value)} />
          <label htmlFor="auth-password">Password</label>
          <input id="auth-password" type="password" required value={password} onChange={e => setPassword(e.target.value)} />
          <button type="submit">{submitLabel}</button>
        </form>
        <p>
          {alternative.text} <Link to={alternative.to}>{alternative.label}</Link>
        </p>
      </div>
    </div>
  );
}
