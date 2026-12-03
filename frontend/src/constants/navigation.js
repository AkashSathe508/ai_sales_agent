import {
  LayoutDashboard,
  Sparkles,
  Target,
  FileSpreadsheet,
  FolderGit2,
  Settings,
} from 'lucide-react';

export const NAVIGATION_ITEMS = [
  {
    name: 'Command Center',
    path: '/',
    icon: LayoutDashboard,
  },
  {
    name: 'AI Workspace',
    path: '/workspace',
    icon: Sparkles,
    highlight: true,
  },
  {
    name: 'Leads',
    path: '/leads',
    icon: Target,
  },
  {
    name: 'Proposals',
    path: '/proposals',
    icon: FileSpreadsheet,
  },
  {
    name: 'Knowledge Base',
    path: '/knowledge',
    icon: FolderGit2,
  },
  {
    name: 'Settings',
    path: '/settings',
    icon: Settings,
  },
];
