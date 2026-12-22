import {
  LayoutDashboard,
  Sparkles,
  Target,
  FileSpreadsheet,
  AlarmClock,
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
    name: 'Reminders',
    path: '/reminders',
    icon: AlarmClock,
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
