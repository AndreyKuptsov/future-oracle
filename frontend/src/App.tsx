import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";

const AssetListPage = lazy(() => import("./pages/AssetListPage"));
const AssetDetailPage = lazy(() => import("./pages/AssetDetailPage"));
const HistoryPage = lazy(() => import("./pages/HistoryPage"));

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="min-h-screen bg-slate-950 text-slate-400 p-8">Загрузка…</div>}>
        <Routes>
          <Route path="/" element={<AssetListPage />} />
          <Route path="/asset/:asset" element={<AssetDetailPage />} />
          <Route path="/asset/:asset/history" element={<HistoryPage />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
