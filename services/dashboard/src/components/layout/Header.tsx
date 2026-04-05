'use client';

import { Bell, ChevronDown, LogOut } from 'lucide-react';
import { useState } from 'react';
import { classNames } from '@/lib/utils';

interface HeaderProps {
  title: string;
  tenantName?: string;
  activeCallsCount?: number;
  alertsCount?: number;
  onLogout?: () => void;
}

export default function Header({
  title,
  tenantName,
  activeCallsCount = 0,
  alertsCount = 0,
  onLogout,
}: HeaderProps) {
  const [showUserMenu, setShowUserMenu] = useState(false);

  return (
    <header className="fixed top-0 left-0 right-0 h-16 bg-white border-b border-gray-200 z-20 md:pl-64">
      <div className="h-full px-4 md:px-8 flex items-center justify-between gap-4">
        <div className="flex-1">
          <h2 className="text-xl font-semibold text-gray-900">{title}</h2>
          {tenantName && <p className="text-sm text-gray-500">{tenantName}</p>}
        </div>

        <div className="flex items-center gap-4">
          {/* Active calls badge */}
          {activeCallsCount > 0 && (
            <div className="px-3 py-1.5 bg-green-50 border border-green-200 rounded-lg text-sm font-medium text-green-800 flex items-center gap-1">
              <span className="w-2 h-2 bg-green-600 rounded-full animate-pulse" />
              {activeCallsCount} active
            </div>
          )}

          {/* Alerts button */}
          <button className="relative p-2 hover:bg-gray-100 rounded-lg transition-colors">
            <Bell size={20} className="text-gray-700" />
            {alertsCount > 0 && (
              <span className="absolute top-0 right-0 w-5 h-5 bg-red-600 text-white text-xs font-bold rounded-full flex items-center justify-center">
                {alertsCount > 99 ? '99+' : alertsCount}
              </span>
            )}
          </button>

          {/* User menu */}
          <div className="relative">
            <button
              onClick={() => setShowUserMenu(!showUserMenu)}
              className="flex items-center gap-2 px-3 py-2 hover:bg-gray-100 rounded-lg transition-colors"
            >
              <div className="w-8 h-8 bg-blue-600 rounded-full flex items-center justify-center text-white text-sm font-bold">
                U
              </div>
              <ChevronDown size={16} className="text-gray-600" />
            </button>

            {showUserMenu && (
              <div className="absolute right-0 mt-2 w-48 bg-white rounded-lg shadow-lg border border-gray-200 z-30">
                <div className="px-4 py-3 border-b border-gray-200">
                  <p className="text-sm font-medium text-gray-900">Supervisor User</p>
                  <p className="text-xs text-gray-500">supervisor@vaya.io</p>
                </div>
                <button
                  onClick={onLogout}
                  className="w-full px-4 py-2.5 text-left text-sm text-red-600 hover:bg-red-50 flex items-center gap-2 transition-colors"
                >
                  <LogOut size={16} />
                  Logout
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
