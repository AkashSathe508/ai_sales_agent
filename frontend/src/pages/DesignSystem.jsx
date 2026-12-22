import React, { useState } from 'react';
import { AppBackground } from '@/components/AppBackground/AppBackground';
import { useTheme, ACCENT_PRESETS } from '@/context/ThemeContext';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui';

const VARIANTS = ['vivid', 'calm', 'static'];

export function DesignSystem() {
  const { resolvedTheme, setTheme, accent, setAccent } = useTheme();
  const [variant, setVariant] = useState('vivid');
  const [showGrid, setShowGrid] = useState(true);

  return (
    <div className="mx-auto max-w-6xl p-6 sm:p-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Design System — Backgrounds &amp; Glass Surfaces
          </h1>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Compare vivid, calm, and static AppBackground variants across themes and glass levels.
          </p>
        </div>
        <Badge variant="outline">Dev Preview</Badge>
      </div>

      {/* Backgrounds Section */}
      <Card level={2} id="backgrounds">
        <CardHeader className="pb-4">
          <CardTitle className="text-base">Backgrounds</CardTitle>
          <CardDescription className="text-xs">
            Toggle variant, theme, accent preset, and grid overlay to inspect contrast and motion.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)] mr-1">Variant:</span>
              {VARIANTS.map((v) => (
                <Button
                  key={v}
                  size="xs"
                  variant={variant === v ? 'primary' : 'outline'}
                  onClick={() => {
                    setVariant(v);
                    setShowGrid(v !== 'static');
                  }}
                >
                  {v}
                </Button>
              ))}
            </div>

            <div className="flex items-center gap-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)] mr-1">Theme:</span>
              {['light', 'dark'].map((mode) => (
                <Button
                  key={mode}
                  size="xs"
                  variant={resolvedTheme === mode ? 'primary' : 'outline'}
                  onClick={() => setTheme(mode)}
                >
                  {mode}
                </Button>
              ))}
            </div>

            <div className="flex items-center gap-1.5">
              <span className="text-xs font-medium text-[var(--text-secondary)] mr-1">Accent:</span>
              {ACCENT_PRESETS.map((preset) => (
                <Button
                  key={preset}
                  size="xs"
                  variant={accent === preset ? 'primary' : 'outline'}
                  onClick={() => setAccent(preset)}
                >
                  {preset}
                </Button>
              ))}
            </div>

            <Switch
              id="ds-grid-toggle"
              checked={showGrid}
              onCheckedChange={setShowGrid}
              label="Dot Grid"
            />
          </div>

          {/* Live Embedded Variant Preview */}
          <div className="relative overflow-hidden rounded-xl border border-[var(--glass-border)] p-6 min-h-[340px]">
            <AppBackground contained variant={variant} showGrid={showGrid} />

            <div className="relative z-10 grid grid-cols-1 md:grid-cols-3 gap-4">
              <Card level={2}>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Glass-2 Card</CardTitle>
                  <CardDescription className="text-xs">
                    Variant: {variant} ({resolvedTheme})
                  </CardDescription>
                </CardHeader>
                <CardContent className="text-xs text-[var(--text-secondary)] space-y-2">
                  <p>Primary &amp; secondary text over brightest blob keeps WCAG AA contrast.</p>
                  <Dialog>
                    <DialogTrigger asChild>
                      <Button size="xs">Open Glass-3 Modal</Button>
                    </DialogTrigger>
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>Glass-3 Modal Sample</DialogTitle>
                        <DialogDescription>
                          High-opacity glass surface for focused forms and confirmation actions.
                        </DialogDescription>
                      </DialogHeader>
                    </DialogContent>
                  </Dialog>
                </CardContent>
              </Card>

              <div className="md:col-span-2">
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Glass-3 Table Sample</TableHead>
                      <TableHead>Variant</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    <TableRow>
                      <TableCell>Enterprise Proposal</TableCell>
                      <TableCell>{variant}</TableCell>
                      <TableCell>
                        <Badge variant="success">Verified AA</Badge>
                      </TableCell>
                    </TableRow>
                    <TableRow>
                      <TableCell>Quarterly Follow-up</TableCell>
                      <TableCell>{resolvedTheme}</TableCell>
                      <TableCell>
                        <Badge variant="info">Ready</Badge>
                      </TableCell>
                    </TableRow>
                  </TableBody>
                </Table>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export default DesignSystem;
