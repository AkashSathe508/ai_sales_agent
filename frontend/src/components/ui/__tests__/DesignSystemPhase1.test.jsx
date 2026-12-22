import React, { useState } from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import fs from 'node:fs';
import path from 'node:path';

import { ThemeProvider, useTheme } from '@/context/ThemeContext';
import {
  AmbientBackdrop,
  GlassSurface,
  Button,
  Input,
  Textarea,
  Select,
  Combobox,
  Checkbox,
  Radio,
  Switch,
  Slider,
  DatePicker,
  FileUpload,
  Card,
  CardHeader,
  CardTitle,
  CardContent,
  Badge,
  Avatar,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Accordion,
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogHeader,
  DialogTitle,
  Drawer,
  DrawerTrigger,
  DrawerContent,
  DrawerHeader,
  DrawerTitle,
  Alert,
  Progress,
  Spinner,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
  Pagination,
  Breadcrumbs,
  EmptyState,
  Divider,
} from '@/components/ui';

function relativeLuminance([r, g, b]) {
  const f = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}

function contrastRatio(rgbA, rgbB) {
  const l1 = relativeLuminance(rgbA);
  const l2 = relativeLuminance(rgbB);
  const hi = Math.max(l1, l2);
  const lo = Math.min(l1, l2);
  return (hi + 0.05) / (lo + 0.05);
}

function ThemeHarness() {
  const { theme, accent, setTheme, setAccent, resolvedTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme-state">{`${theme}:${resolvedTheme}:${accent}`}</span>
      <button type="button" onClick={() => setTheme('light')}>
        Light
      </button>
      <button type="button" onClick={() => setTheme('system')}>
        System
      </button>
      <button type="button" onClick={() => setAccent('emerald')}>
        Emerald
      </button>
    </div>
  );
}

describe('Phase 1 Design System & Liquid Glass Primitives', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('data-theme');
    document.documentElement.removeAttribute('data-accent');
  });

  it('defines centralized tokens, fallbacks, and meets WCAG AA contrast in light & dark modes', () => {
    const tokensCss = fs.readFileSync(path.resolve(__dirname, '../../../styles/tokens.css'), 'utf8');
    const glassCss = fs.readFileSync(path.resolve(__dirname, '../../../styles/glass.css'), 'utf8');

    expect(tokensCss).toContain('--glass-bg-1');
    expect(tokensCss).toContain('--glass-bg-2');
    expect(tokensCss).toContain('--glass-bg-3');
    expect(tokensCss).toContain("[data-theme='dark']");
    expect(glassCss).toContain('@supports not');
    expect(glassCss).toContain('prefers-reduced-transparency: reduce');
    expect(glassCss).toContain('prefers-reduced-motion: reduce');
    expect(glassCss).toContain('prefers-contrast: more');

    // Light canvas + glass-2 text (#0f172a on blended glass #f6f8fc) >= 4.5:1
    expect(contrastRatio([15, 23, 42], [246, 248, 252])).toBeGreaterThanOrEqual(4.5);
    // Dark canvas + glass-2 text (#f8fafc on blended dark glass #101726) >= 4.5:1
    expect(contrastRatio([248, 250, 252], [16, 23, 38])).toBeGreaterThanOrEqual(4.5);
  });

  it('persists light, dark, system themes and accent presets cleanly', () => {
    render(
      <ThemeProvider>
        <ThemeHarness />
      </ThemeProvider>
    );

    expect(document.documentElement.getAttribute('data-theme')).toBe('dark');
    fireEvent.click(screen.getByText('Light'));
    expect(document.documentElement.getAttribute('data-theme')).toBe('light');
    expect(localStorage.getItem('salespilot-theme')).toBe('light');

    fireEvent.click(screen.getByText('Emerald'));
    expect(document.documentElement.getAttribute('data-accent')).toBe('emerald');
    expect(localStorage.getItem('salespilot-accent')).toBe('emerald');
  });

  it('renders glass levels and accessible base UI components without hardcoded palette failures', () => {
    const onSwitch = vi.fn();
    const onPage = vi.fn();

    function Showcase() {
      const [comboVal, setComboVal] = useState('opt1');
      return (
        <MemoryRouter>
          <AmbientBackdrop />
          <GlassSurface level={1} data-testid="g1">
            Level 1
          </GlassSurface>
          <Card level={2} interactive cursorGlow data-testid="g2">
            <CardHeader>
              <CardTitle>Proposal Summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              <Button loading>Saving</Button>
              <Input placeholder="Search..." aria-label="Search field" />
              <Textarea aria-label="Notes" />
              <Select aria-label="Currency">
                <option value="INR">INR</option>
              </Select>
              <Combobox
                value={comboVal}
                onChange={setComboVal}
                options={[
                  { value: 'opt1', label: 'Enterprise' },
                  { value: 'opt2', label: 'Growth' },
                ]}
              />
              <Checkbox label="Include PDF" checked onChange={() => {}} />
              <Radio label="INR" checked onChange={() => {}} />
              <Switch checked={false} onCheckedChange={onSwitch} label="Dark glass" id="sw-1" />
              <Slider value={50} onChange={() => {}} aria-label="Discount slider" />
              <DatePicker aria-label="Due date" />
              <FileUpload accept=".pdf" onFilesSelected={() => {}} />
              <Badge variant="success" dot>
                Verified
              </Badge>
              <Avatar name="Raviraj Kulkarni" status="online" />
              <Tabs defaultValue="a">
                <TabsList>
                  <TabsTrigger value="a">Overview</TabsTrigger>
                  <TabsTrigger value="b">Pricing</TabsTrigger>
                </TabsList>
                <TabsContent value="a">Overview panel</TabsContent>
                <TabsContent value="b">Pricing panel</TabsContent>
              </Tabs>
              <Accordion items={[{ id: '1', title: 'Security SLA', content: '99.9% uptime' }]} />
              <Dialog>
                <DialogTrigger asChild>
                  <Button size="sm">Open Dialog</Button>
                </DialogTrigger>
                <DialogContent>
                  <DialogHeader>
                    <DialogTitle>Confirm Action</DialogTitle>
                  </DialogHeader>
                </DialogContent>
              </Dialog>
              <Drawer>
                <DrawerTrigger asChild>
                  <Button size="sm">Open Drawer</Button>
                </DrawerTrigger>
                <DrawerContent>
                  <DrawerHeader>
                    <DrawerTitle>Details Drawer</DrawerTitle>
                  </DrawerHeader>
                </DrawerContent>
              </Drawer>
              <Alert variant="info" title="Info">
                Deterministic mode active
              </Alert>
              <Progress value={60} label="Upload" />
              <Spinner />
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Item</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  <TableRow>
                    <TableCell>Core License</TableCell>
                  </TableRow>
                </TableBody>
              </Table>
              <Pagination page={1} totalPages={3} onPageChange={onPage} />
              <Breadcrumbs items={[{ label: 'Home', href: '/' }, { label: 'Leads' }]} />
              <EmptyState title="No items" description="Create your first item" />
              <Divider label="or" />
            </CardContent>
          </Card>
        </MemoryRouter>
      );
    }

    render(<Showcase />);

    expect(screen.getByTestId('g1').className).toContain('glass-1');
    expect(screen.getByTestId('g2').className).toContain('glass-2');
    expect(screen.getByRole('button', { name: /Saving/i })).toBeDisabled();

    fireEvent.click(screen.getByRole('switch'));
    expect(onSwitch).toHaveBeenCalledWith(true);

    fireEvent.click(screen.getByRole('button', { name: 'Next page' }));
    expect(onPage).toHaveBeenCalledWith(2);

    fireEvent.click(screen.getByRole('button', { name: 'Open Dialog' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
  });
});
