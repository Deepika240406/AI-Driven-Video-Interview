import axios from 'axios';
import type { Role } from '../types';

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1',
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

export async function registerUser(input: {
  email: string;
  full_name: string;
  password: string;
  role: Role;
}) {
  const { data } = await api.post('/auth/register', input);
  return data;
}

export async function login(email: string, password: string) {
  const { data } = await api.post('/auth/login', { email, password });
  localStorage.setItem('access_token', data.access_token);
  localStorage.setItem('refresh_token', data.refresh_token);
  localStorage.setItem('role', data.role);
  return data;
}

export function logout() {
  localStorage.clear();
  location.href = '/login';
}
