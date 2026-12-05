import React from 'react';
import {
  Search,
  Filter,
  ArrowUpDown,
  X,
  SlidersHorizontal,
} from 'lucide-react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';

export function LeadFilterBar({
  searchTerm,
  setSearchTerm,
  statusFilter,
  setStatusFilter,
  industryFilter,
  setIndustryFilter,
  priorityFilter,
  setPriorityFilter,
  onReset,
}) {
  const hasActiveFilters =
    searchTerm || statusFilter !== 'all' || industryFilter !== 'all' || priorityFilter !== 'all';

  return (
    <div className="rounded-xl border border-slate-200/80 bg-white p-3.5 shadow-subtle dark:border-slate-800/80 dark:bg-slate-900/90 space-y-3">
      <div className="flex flex-col md:flex-row items-center gap-3">
        {/* Search input */}
        <div className="relative flex-1 w-full">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none" />
          <Input
            placeholder="Search leads by company, ID, contact, or rep..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="pl-9 pr-8 h-9 text-xs"
          />
          {searchTerm && (
            <button
              type="button"
              aria-label="Clear search"
              onClick={() => setSearchTerm('')}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-slate-400 transition-colors hover:text-slate-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:hover:text-slate-200"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Dropdown Filters */}
        <div className="flex flex-wrap items-center gap-2 w-full md:w-auto">
          {/* Status filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:focus-visible:border-indigo-400"
          >
            <option value="all">All Statuses</option>
            <option value="Qualified">Qualified</option>
            <option value="Evaluating">Evaluating</option>
            <option value="New">New</option>
            <option value="Contacted">Contacted</option>
          </select>

          {/* Industry filter */}
          <select
            value={industryFilter}
            onChange={(e) => setIndustryFilter(e.target.value)}
            className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:focus-visible:border-indigo-400"
          >
            <option value="all">All Industries</option>
            <option value="Financial Services">Financial Services</option>
            <option value="SaaS">SaaS & Technology</option>
            <option value="Manufacturing">Manufacturing</option>
            <option value="Supply Chain">Supply Chain</option>
          </select>

          {/* Priority filter */}
          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="h-9 rounded-md border border-slate-200 bg-white px-2.5 text-xs text-slate-700 shadow-sm transition-colors focus-visible:outline-none focus-visible:border-indigo-500 focus-visible:ring-2 focus-visible:ring-indigo-500/25 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:focus-visible:border-indigo-400"
          >
            <option value="all">All Priorities</option>
            <option value="High">High Priority</option>
            <option value="Medium">Medium Priority</option>
            <option value="Low">Low Priority</option>
          </select>

          {hasActiveFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={onReset}
              className="text-xs text-slate-500 hover:text-slate-900 dark:hover:text-slate-100 gap-1"
            >
              <X className="h-3.5 w-3.5" />
              Reset
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

export default LeadFilterBar;
