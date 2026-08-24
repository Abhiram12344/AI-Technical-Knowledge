import React, { useState } from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import Sidebar from '../components/Sidebar';
import Topbar from '../components/Topbar';
import UploadModal from '../components/UploadModal';
import { Loader2 } from 'lucide-react';

const AppLayout = () => {
  const { token, loading } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);

  if (loading) {
    return (
      <div className="h-screen w-screen flex flex-col items-center justify-center bg-background text-on-background gap-3">
        <Loader2 className="w-8 h-8 text-primary animate-spin" />
        <p className="font-technical-sm text-sm text-secondary">Initializing AI Workspace...</p>
      </div>
    );
  }

  if (!token) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="min-h-screen bg-background text-on-background flex flex-col antialiased">
      <Sidebar mobileOpen={mobileOpen} setMobileOpen={setMobileOpen} />
      <Topbar onMenuClick={() => setMobileOpen(true)} />

      <main className="ml-0 md:ml-[240px] flex-1 p-4 md:p-gutter max-w-container_max_width w-full mx-auto">
        <Outlet context={{ openUploadModal: () => setUploadModalOpen(true) }} />
      </main>

      <UploadModal
        isOpen={uploadModalOpen}
        onClose={() => setUploadModalOpen(false)}
        onUploadSuccess={() => {
          // Trigger refresh event for child pages
          window.dispatchEvent(new Event('documentUploaded'));
        }}
      />
    </div>
  );
};

export default AppLayout;
