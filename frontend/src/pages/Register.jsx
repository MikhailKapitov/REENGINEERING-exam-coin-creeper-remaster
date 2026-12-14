import AuthForm from '../components/AuthForm';
import { useDataState } from '../context/data';

export default function Register() {
  const { register } = useDataState();
  return (
    <AuthForm
      title="Registration"
      submitLabel="Register"
      onSubmit={register}
      alternative={{ text: 'Already have an account?', to: '/login', label: 'Log in instead' }}
    />
  );
}
