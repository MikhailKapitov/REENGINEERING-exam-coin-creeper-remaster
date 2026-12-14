import AuthForm from '../components/AuthForm';
import { useDataState } from '../context/data';

export default function Login() {
  const { login } = useDataState();
  return (
    <AuthForm
      title="Login"
      submitLabel="Log in"
      onSubmit={login}
      alternative={{ text: 'Don’t have an account?', to: '/register', label: 'Register instead' }}
    />
  );
}
