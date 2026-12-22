import React from "react";
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import fs from "node:fs";
import path from "node:path";

import {
  AppBackground,
  resolveBackgroundVariant,
} from "@/components/AppBackground/AppBackground";

function mockMatchMedia({
  reducedMotion = false,
  mobile = false,
  finePointer = true,
} = {}) {
  window.matchMedia = vi.fn().mockImplementation((query) => {
    let matches = false;
    if (query.includes("prefers-reduced-motion")) matches = reducedMotion;
    if (query.includes("max-width: 768px")) matches = mobile;
    if (query.includes("pointer: fine")) matches = finePointer;
    return {
      matches,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
    };
  });
}

describe("AppBackground Component & Variants", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("resolves route variants cleanly (login -> vivid, dashboard -> calm, workspace/tables -> static)", () => {
    expect(resolveBackgroundVariant("/login")).toBe("vivid");
    expect(resolveBackgroundVariant("/register")).toBe("vivid");
    expect(resolveBackgroundVariant("/")).toBe("calm");
    expect(resolveBackgroundVariant("/proposals")).toBe("calm");
    expect(resolveBackgroundVariant("/workspace")).toBe("static");
    expect(resolveBackgroundVariant("/knowledge")).toBe("static");
  });

  it("renders vivid, calm, and static variants with correct blobs & grid overlay", () => {
    mockMatchMedia();
    Object.defineProperty(navigator, "hardwareConcurrency", {
      configurable: true,
      value: 8,
    });

    const { rerender, container } = render(<AppBackground variant="vivid" />);
    const bg = screen.getByTestId("app-background");
    expect(bg).toHaveAttribute("data-variant", "vivid");
    expect(bg).toHaveAttribute("aria-hidden", "true");
    expect(container.querySelectorAll(".app-bg-blob").length).toBe(4);
    expect(screen.getByTestId("app-background-grid")).toBeInTheDocument();

    rerender(<AppBackground variant="calm" />);
    expect(bg).toHaveAttribute("data-variant", "calm");
    expect(container.querySelectorAll(".app-bg-blob").length).toBe(4);
    expect(screen.getByTestId("app-background-grid")).toBeInTheDocument();

    rerender(<AppBackground variant="static" />);
    expect(bg).toHaveAttribute("data-variant", "static");
    expect(container.querySelectorAll(".app-bg-blob").length).toBe(3);
    expect(screen.queryByTestId("app-background-grid")).not.toBeInTheDocument();
  });

  it("respects prefers-reduced-motion, visibilitychange pause, and unmounts cleanly without hardcoded hex", () => {
    mockMatchMedia({ reducedMotion: true });
    Object.defineProperty(navigator, "hardwareConcurrency", {
      configurable: true,
      value: 8,
    });

    const removeDocSpy = vi.spyOn(document, "removeEventListener");
    const { unmount } = render(<AppBackground variant="vivid" />);
    const bg = screen.getByTestId("app-background");
    expect(bg).toHaveAttribute("data-reduced-motion", "true");

    Object.defineProperty(document, "visibilityState", {
      configurable: true,
      value: "hidden",
    });
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    expect(bg).toHaveAttribute("data-paused", "true");

    unmount();
    expect(removeDocSpy).toHaveBeenCalledWith(
      "visibilitychange",
      expect.any(Function),
    );

    // Confirm zero hardcoded hex colors inside AppBackground component and CSS
    const jsxSource = fs.readFileSync(
      path.resolve(__dirname, "../AppBackground.jsx"),
      "utf8",
    );
    const cssSource = fs.readFileSync(
      path.resolve(__dirname, "../AppBackground.css"),
      "utf8",
    );
    expect(jsxSource).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
    // Only mask-image uses #000 alpha mask; verify no theme hex colors exist in CSS
    const cssWithoutMask = cssSource.replace(/mask-image:[^\n;]+;/g, "");
    expect(cssWithoutMask).not.toMatch(/#[0-9a-fA-F]{3,8}\b/);
  });
});
