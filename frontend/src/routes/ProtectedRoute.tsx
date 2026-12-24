import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import type { UserRole } from '../types';
import { LoadingSpinner } from '../components/common/LoadingSpinner';

export function ProtectedRoute({ allowedRole }: { allowedRole: UserRole }) {
  const { isAuthenticated, user, isLoading } = useAuth();

  if (isLoading) return <LoadingSpinner label="Restoring secure session..." fullPage />;

  if (!isAuthenticated || !user) {
    return <Navigate to={`/login?role=${allowedRole}`} replace />;
  }

  if (user.role !== allowedRole) {
    const redirectPath =
      user.role === 'DOCTOR' ? '/doctor/dashboard' : '/patient/dashboard';
    return <Navigate to={redirectPath} replace />;
  }

  return <Outlet />;
}
