import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Button, Card, Input } from '../components/ui';
import { login } from '../lib/api';

export default function Login() {
  const nav = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const data = await login(email, password);
      nav(data.role === 'CANDIDATE' ? '/candidate' : data.role === 'ADMIN' ? '/admin' : '/recruiter');
    } catch {
      setError('Invalid credentials. If you are new, please register first.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid min-h-screen place-items-center bg-gradient-to-br from-blue-50 to-slate-100 p-6">
      <Card className="w-full max-w-md">
        <h1 className="text-2xl font-bold">Secure AI Interview Platform</h1>
        <p className="mt-1 text-slate-500">Sign in to continue</p>

        <form onSubmit={submit} className="mt-6 space-y-4">
          <Input
            placeholder="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />

          <Input
            placeholder="Password"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />

          {error && <p className="text-sm text-red-600">{error}</p>}

          <Button className="w-full" disabled={loading}>
            {loading ? 'Signing in...' : 'Login'}
          </Button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          New user?{' '}
          <Link to="/register" className="font-semibold text-blue-700 hover:underline">
            Create an account
          </Link>
        </p>
      </Card>
    </div>
  );
}