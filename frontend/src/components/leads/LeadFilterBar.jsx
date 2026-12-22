import React from "react";
import { Search, X } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";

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
    searchTerm ||
    statusFilter !== "all" ||
    industryFilter !== "all" ||
    priorityFilter !== "all";

  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex flex-col lg:flex-row lg:items-center gap-3">
          <div className="relative flex-1 w-full">
            <Search
              className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-[var(--text-muted)] pointer-events-none"
              aria-hidden="true"
            />
            <Input
              aria-label="Search leads"
              placeholder="Search leads by company, ID, contact, or rep..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="pl-9 pr-8"
            />
            {searchTerm && (
              <button
                type="button"
                aria-label="Clear search"
                onClick={() => setSearchTerm("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-0.5 text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 lg:flex lg:flex-nowrap items-center gap-2 w-full lg:w-auto">
            <div className="w-full lg:w-36">
              <Select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="all">All Statuses</option>
                <option value="Qualified">Qualified</option>
                <option value="Evaluating">Evaluating</option>
                <option value="New">New</option>
                <option value="Contacted">Contacted</option>
              </Select>
            </div>

            <div className="w-full lg:w-44">
              <Select
                aria-label="Filter by industry"
                value={industryFilter}
                onChange={(e) => setIndustryFilter(e.target.value)}
              >
                <option value="all">All Industries</option>
                <option value="Financial Services">Financial Services</option>
                <option value="SaaS">SaaS &amp; Technology</option>
                <option value="Manufacturing">Manufacturing</option>
                <option value="Supply Chain">Supply Chain</option>
              </Select>
            </div>

            <div className="w-full lg:w-36">
              <Select
                aria-label="Filter by priority"
                value={priorityFilter}
                onChange={(e) => setPriorityFilter(e.target.value)}
              >
                <option value="all">All Priorities</option>
                <option value="High">High Priority</option>
                <option value="Medium">Medium Priority</option>
                <option value="Low">Low Priority</option>
              </Select>
            </div>

            {hasActiveFilters && (
              <Button
                variant="ghost"
                size="sm"
                onClick={onReset}
                className="gap-1"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                Reset
              </Button>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
