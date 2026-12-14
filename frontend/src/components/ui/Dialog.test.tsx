import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { Dialog } from "./Dialog";

function Harness() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open</button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Edit thing"
        footer={<button onClick={() => setOpen(false)}>Done</button>}
      >
        <input aria-label="First" />
        <input aria-label="Second" />
      </Dialog>
    </>
  );
}

describe("Dialog", () => {
  it("is labelled by its title and modal", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: "Open" }));
    const dialog = screen.getByRole("dialog", { name: "Edit thing" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
  });

  it("moves focus into the dialog, traps Tab and restores focus on Escape", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "Open" });
    await user.click(opener);

    expect(screen.getByLabelText("First")).toHaveFocus();

    // Tab cycles First -> Second -> Close -> Done -> back to First, never leaving the dialog.
    const dialog = screen.getByRole("dialog");
    for (let i = 0; i < 8; i += 1) {
      await user.tab();
      expect(dialog.contains(document.activeElement)).toBe(true);
    }
    await user.tab({ shift: true });
    expect(dialog.contains(document.activeElement)).toBe(true);

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });

  it("closes from the close button and restores focus", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "Open" });
    await user.click(opener);
    await user.click(screen.getByRole("button", { name: "Close dialog" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });

  it("ignores Escape when not dismissible", async () => {
    const user = userEvent.setup();
    render(
      <Dialog open onClose={() => { throw new Error("closed"); }} title="Busy" dismissible={false}>
        <input aria-label="Field" />
      </Dialog>,
    );
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "Busy" })).toBeInTheDocument();
  });
});
