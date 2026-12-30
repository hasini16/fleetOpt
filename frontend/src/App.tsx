import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { getToken } from "./api/client";
import { Layout } from "./components/Layout";
import { AuthPage } from "./pages/AuthPage";
import { ComparisonsPage } from "./pages/ComparisonsPage";
import { NetworkPage } from "./pages/NetworkPage";
import { RunStudioPage } from "./pages/RunStudioPage";

const Protected: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  if (!getToken()) {
    return <Navigate to="/login" replace />;
  }
  return <Layout>{children}</Layout>;
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<AuthPage />} />
        <Route path="/network" element={<Protected><NetworkPage /></Protected>} />
        <Route path="/studio" element={<Protected><RunStudioPage /></Protected>} />
        <Route path="/comparisons" element={<Protected><ComparisonsPage /></Protected>} />
        <Route path="*" element={<Navigate to={getToken() ? "/network" : "/login"} replace />} />
      </Routes>
    </BrowserRouter>
  );
};

export default App;
