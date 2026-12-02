import { Link, Outlet } from 'react-router-dom';
import { logout } from '../lib/api';
import { Button } from './ui';

export default function Layout() {
  const role = localStorage.getItem('role');

  const home = role === 'ADMIN' ? '/admin' : role === 'CANDIDATE' ? '/candidate' : '/recruiter';

  return (
    <div className="min-h-screen">
      <nav className="sticky top-0 z-10 border-b bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between p-4">
          <Link to={home} className="font-bold text-xl text-blue-700">
            AI Secure Interviews
          </Link>

          <div className="flex gap-4 items-center text-sm">
            <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold text-slate-700">
              {role}
            </span>

            {role === 'CANDIDATE' && <Link to="/candidate">My Interviews</Link>}
            {role === 'RECRUITER' && <Link to="/recruiter">Recruiter Dashboard</Link>}
            {role === 'ADMIN' && <Link to="/admin">Admin Dashboard</Link>}

            <Button onClick={logout} className="py-1.5">Logout</Button>
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-7xl p-6">
        <Outlet />
      </main>
    </div>
  );
}
