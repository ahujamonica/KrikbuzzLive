import "@/App.css";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { AuthProvider, useAuth } from "@/context/AuthContext";
import AuthPage from "@/pages/AuthPage";
import HomePage from "@/pages/HomePage";
import { HOME } from "@/constants/testIds";
import { Toaster } from "@/components/ui/sonner";
import { Shell } from "@/components/Shell";
import { OfflineScorecard } from "@/components/match/OfflineScorecard";

const Gate = () => {
  const { user, loading, offline } = useAuth();
  if (loading) return (
    <div data-testid={HOME.loading} role="status" aria-label="Loading" className="kb-app min-h-screen grid place-items-center">
      <Loader2 className="h-8 w-8 animate-spin text-[#FF8F1C]" />
    </div>
  );
  if (!user && offline) return <Shell><OfflineScorecard matchId="demo" /></Shell>;
  return user ? <HomePage /> : <AuthPage />;
};

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Gate />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      <Toaster theme="dark" position="top-center" />
    </AuthProvider>
  );
}

export default App;
