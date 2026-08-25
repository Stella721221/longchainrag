import { lazy, Suspense, useEffect } from "react";
import { App as AntApp, ConfigProvider, Spin } from "antd";
import zhCN from "antd/locale/zh_CN";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import client from "./api/client";
import { useAuth } from "./stores/auth";

const Login = lazy(() => import("./pages/Login"));
const Register = lazy(() => import("./pages/Register"));
const Chat = lazy(() => import("./pages/Chat"));
const AdminDocuments = lazy(() => import("./pages/AdminDocuments"));
const Profile = lazy(() => import("./pages/Profile"));
const AppLayout = lazy(() => import("./components/AppLayout"));

function RequireAuth({ children }: { children: React.ReactNode }) {
  const token = useAuth((s) => s.token);
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

/** 仅前端体验守卫，安全由后端 require_admin 403 兜底 */
function RequireAdmin({ children }: { children: React.ReactNode }) {
  const user = useAuth((s) => s.user);
  if (!user?.is_admin) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function PageLoading() {
  return (
    <div style={{ display: "flex", justifyContent: "center", marginTop: 100 }}>
      <Spin size="large" />
    </div>
  );
}

export default function App() {
  const token = useAuth((s) => s.token);

  // 启动时校验 token 有效性，同步用户信息
  useEffect(() => {
    if (!token) return;
    client
      .get("/auth/me")
      .then((r) => useAuth.getState().setUser(r.data))
      .catch(() => useAuth.getState().logout());
  }, [token]);

  return (
    <ConfigProvider locale={zhCN} theme={{ token: { colorPrimary: "#1677ff" } }}>
      <AntApp>
        <BrowserRouter>
          <Suspense fallback={<PageLoading />}>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route path="/register" element={<Register />} />
              <Route
                path="/"
                element={
                  <RequireAuth>
                    <AppLayout />
                  </RequireAuth>
                }
              >
                <Route index element={<Chat />} />
                <Route path="profile" element={<Profile />} />
                <Route
                  path="admin/documents"
                  element={
                    <RequireAdmin>
                      <AdminDocuments />
                    </RequireAdmin>
                  }
                />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AntApp>
    </ConfigProvider>
  );
}
