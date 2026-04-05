'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import {
  LayoutDashboard,
  Users,
  BookOpen,
  Mic,
  Users2,
  UserCog,
  BarChart3,
  Settings,
  ChevronDown,
  Menu,
} from 'lucide-react';
import { useState } from 'react';
import { classNames } from '@/lib/utils';

interface NavItem {
  name: string;
  href: string;
  icon: React.ReactNode;
  children?: { name: string; href: string }[];
}

const navItems: NavItem[] = [
  {
    name: 'Supervisor',
    href: '/supervisor',
    icon: <LayoutDashboard size={20} />,
  },
  {
    name: 'Admin',
    href: '/admin',
    icon: <UserCog size={20} />,
    children: [
      { name: 'Tenants', href: '/admin/tenants' },
      { name: 'Knowledge Base', href: '/admin/knowledge' },
      { name: 'Providers', href: '/admin/providers' },
      { name: 'Voice Personas', href: '/admin/personas' },
      { name: 'Onboarding', href: '/admin/onboarding' },
    ],
  },
  {
    name: 'Analytics',
    href: '/analytics',
    icon: <BarChart3 size={20} />,
  },
  {
    name: 'Settings',
    href: '/settings',
    icon: <Settings size={20} />,
  },
];

export default function Sidebar() {
  const pathname = usePathname();
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [expandedItem, setExpandedItem] = useState<string | null>(null);

  const toggleExpand = (name: string) => {
    setExpandedItem(expandedItem === name ? null : name);
  };

  const isActive = (href: string) => {
    return pathname === href || pathname.startsWith(href + '/');
  };

  const navContent = (
    <>
      <div className="p-6 border-b border-gray-200">
        <Link href="/" className="flex items-center gap-2">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
            <Mic size={16} className="text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-gray-900">Vaya</h1>
            <p className="text-xs text-gray-500">Voice Platform</p>
          </div>
        </Link>
      </div>

      <nav className="flex-1 p-4 space-y-2 overflow-y-auto">
        {navItems.map((item) => (
          <div key={item.name}>
            <Link
              href={item.href}
              onClick={() => {
                if (item.children) {
                  toggleExpand(item.name);
                }
              }}
              className={classNames(
                'flex items-center gap-3 px-4 py-3 rounded-lg font-medium text-sm transition-colors',
                isActive(item.href) ? 'bg-blue-50 text-blue-600' : 'text-gray-700 hover:bg-gray-100'
              )}
            >
              {item.icon}
              <span className="flex-1">{item.name}</span>
              {item.children && (
                <ChevronDown
                  size={16}
                  className={classNames(
                    'transition-transform',
                    expandedItem === item.name ? 'rotate-180' : ''
                  )}
                />
              )}
            </Link>

            {item.children && expandedItem === item.name && (
              <div className="pl-4 space-y-1 mt-1">
                {item.children.map((child) => (
                  <Link
                    key={child.href}
                    href={child.href}
                    onClick={() => setIsMobileOpen(false)}
                    className={classNames(
                      'block px-4 py-2 rounded-lg text-sm transition-colors',
                      isActive(child.href)
                        ? 'bg-blue-50 text-blue-600 font-medium'
                        : 'text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                    )}
                  >
                    {child.name}
                  </Link>
                ))}
              </div>
            )}
          </div>
        ))}
      </nav>

      <div className="p-4 border-t border-gray-200 text-xs text-gray-500">
        <p>v0.1.0</p>
      </div>
    </>
  );

  return (
    <>
      {/* Mobile menu button */}
      <button
        onClick={() => setIsMobileOpen(!isMobileOpen)}
        className="fixed bottom-6 right-6 z-40 md:hidden bg-blue-600 text-white p-3 rounded-lg shadow-lg"
      >
        <Menu size={20} />
      </button>

      {/* Desktop sidebar */}
      <aside className="hidden md:flex fixed left-0 top-0 h-screen w-64 bg-white border-r border-gray-200 flex-col">
        {navContent}
      </aside>

      {/* Mobile sidebar */}
      {isMobileOpen && (
        <div className="fixed inset-0 z-30 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setIsMobileOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-64 bg-white flex flex-col">
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
}
