import type { ReactElement } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import Login from './pages/Login';
import Register from './pages/Register';
import RecruiterDashboard from './pages/RecruiterDashboard';
import CandidateDashboard from './pages/CandidateDashboard';
import InterviewRoom from './pages/InterviewRoom';
import AdminDashboard from './pages/AdminDashboard';
import JobCreate from './pages/JobCreate';
import IntegrityDashboard from './pages/IntegrityDashboard';
import type { Role } from './types';

function homeForRole(role: string | null) {
  if (role === 'ADMIN') return '/admin';
  if (role === 'CANDIDATE') return '/candidate';
  return '/recruiter';
}

function Protected({ children }: { children: ReactElement }) {
  return localStorage.getItem('access_token') ? children : <Navigate to="/login" />;
}

function RoleRoute({ allowed, children }: { allowed: Role[]; children: ReactElement }) {
  const role = localStorage.getItem('role') as Role | null;
  if (!role || !allowed.includes(role)) {
    return <Navigate to={homeForRole(role)} replace />;
  }
  return children;
}

function HomeRedirect() {
  return <Navigate to={homeForRole(localStorage.getItem('role'))} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      <Route element={<Protected><Layout /></Protected>}>
        <Route path="/" element={<HomeRedirect />} />

        <Route path="/recruiter" element={<RoleRoute allowed={['RECRUITER']}><RecruiterDashboard /></RoleRoute>} />
        <Route path="/recruiter/jobs/new" element={<RoleRoute allowed={['RECRUITER']}><JobCreate /></RoleRoute>} />
        <Route path="/recruiter/interviews/:id/integrity" element={<RoleRoute allowed={['RECRUITER', 'ADMIN']}><IntegrityDashboard /></RoleRoute>} />

        <Route path="/candidate" element={<RoleRoute allowed={['CANDIDATE']}><CandidateDashboard /></RoleRoute>} />
        <Route path="/interview/:id" element={<RoleRoute allowed={['CANDIDATE']}><InterviewRoom /></RoleRoute>} />

        <Route path="/admin" element={<RoleRoute allowed={['ADMIN']}><AdminDashboard /></RoleRoute>} />
      </Route>
    </Routes>
  );
}
