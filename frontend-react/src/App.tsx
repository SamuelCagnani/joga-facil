import { useEffect } from 'react';
import {
  BrowserRouter,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { Layout } from './components/Layout';
import { ProtectedRoute } from './components/ProtectedRoute';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { OAuthCallbackPage } from './pages/OAuthCallbackPage';
import { VerifyEmailPage } from './pages/VerifyEmailPage';
import { ForgotPasswordPage } from './pages/ForgotPasswordPage';
import { ResetPasswordPage } from './pages/ResetPasswordPage';
import { CourtsPage } from './pages/CourtsPage';
import { CourtDetailPage } from './pages/CourtDetailPage';
import { MatchesPage } from './pages/MatchesPage';
import { MatchDetailPage } from './pages/MatchDetailPage';
import { MyMatchesPage } from './pages/MyMatchesPage';
import { ProfilePage } from './pages/ProfilePage';
import { OwnerDashboardPage } from './pages/OwnerDashboardPage';
import { AdminPage } from './pages/AdminPage';
import { NotFoundPage } from './pages/NotFoundPage';

function ScrollToTop() {
  const { pathname, search } = useLocation();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname, search]);

  return null;
}

export default function App() {
  return (
    <BrowserRouter>
      <ScrollToTop />
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<HomePage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="cadastro" element={<RegisterPage role="PLAYER" />} />
          <Route
            path="cadastro-dono"
            element={<RegisterPage role="OWNER" />}
          />
          <Route
            path="oauth/callback"
            element={<OAuthCallbackPage />}
          />
          <Route
            path="verificar-email"
            element={<VerifyEmailPage />}
          />
          <Route
            path="esqueci-senha"
            element={<ForgotPasswordPage />}
          />
          <Route
            path="redefinir-senha"
            element={<ResetPasswordPage />}
          />
          <Route path="quadras" element={<CourtsPage />} />
          <Route path="quadras/:id" element={<CourtDetailPage />} />
          <Route path="partidas" element={<MatchesPage />} />
          <Route path="partidas/:id" element={<MatchDetailPage />} />
          <Route
            path="minhas-partidas"
            element={
              <ProtectedRoute>
                <MyMatchesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="perfil"
            element={
              <ProtectedRoute>
                <ProfilePage />
              </ProtectedRoute>
            }
          />
          <Route
            path="painel"
            element={
              <ProtectedRoute roles={['OWNER', 'ADMIN']}>
                <OwnerDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="admin"
            element={
              <ProtectedRoute roles={['ADMIN']}>
                <AdminPage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
