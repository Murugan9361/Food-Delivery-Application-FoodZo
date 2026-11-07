import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000/api/',
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      const hadToken = Boolean(localStorage.getItem('access'));
      localStorage.removeItem('access');
      localStorage.removeItem('refresh');
      localStorage.removeItem('user');

      const isAuthRoute =
        typeof window !== 'undefined' &&
        (window.location.pathname.startsWith('/login') ||
         window.location.pathname.startsWith('/register'));

      // Prevent redirect loops: only redirect if an active token expired on a protected action
      if (hadToken && !isAuthRoute && !err.config?.skipAuthRedirect) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(err);
  }
);

export default api;

