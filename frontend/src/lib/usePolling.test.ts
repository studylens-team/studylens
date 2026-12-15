import { renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { usePolling } from "./usePolling";

function setHidden(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
}

describe("usePolling", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    setHidden(false);
    vi.useRealTimers();
  });

  it("loads at once, then on every tick", () => {
    const load = vi.fn();
    renderHook(() => usePolling(load, 1000));
    expect(load).toHaveBeenCalledTimes(1);
    vi.advanceTimersByTime(3000);
    expect(load).toHaveBeenCalledTimes(4);
  });

  it("makes no requests while the tab is hidden and catches up when it is shown", () => {
    const load = vi.fn();
    renderHook(() => usePolling(load, 1000));
    setHidden(true);
    vi.advanceTimersByTime(5000);
    expect(load).toHaveBeenCalledTimes(1);
    setHidden(false);
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("stops when the component goes away", () => {
    const load = vi.fn();
    const { unmount } = renderHook(() => usePolling(load, 1000));
    unmount();
    vi.advanceTimersByTime(5000);
    setHidden(false);
    expect(load).toHaveBeenCalledTimes(1);
  });
});
