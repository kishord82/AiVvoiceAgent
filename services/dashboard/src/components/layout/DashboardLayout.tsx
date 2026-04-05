'use client';

import Sidebar from './Sidebar';
import Header from './Header';

interface DashboardLayoutProps {
  title: string;
  children: React.ReactNode;
  tenantName?: string;
  activeCallsCount?: number;
  alertsCount?: number;
}

export default function DashboardLayout({
  title,
  children,
  tenantName,
  activeCallsCount,
  alertsCount,
}: DashboardLayoutProps) {
  return (
    <div className="min-h-screen bg-gray-50">
      <Sidebar />
      <Header
        title={title}
        tenantName={tenantName}
        activeCallsCount={activeCallsCount}
        alertsCount={alertsCount}
      />
      <main className="md:pl-64 pt-20 pb-8">
        <div className="px-4 md:px-8 max-w-7xl mx-auto">{children}</div>
      </main>
    </div>
  );
}
