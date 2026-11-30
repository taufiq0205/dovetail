import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Vitest globals are off, so RTL cannot register its own auto-cleanup.
afterEach(cleanup);

// jsdom lacks getAnimations, which Base UI ScrollArea calls on mount.
Element.prototype.getAnimations ??= () => [];
