// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { act, useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { closeTopOverlay } from "@/lib/overlay-stack";

afterEach(cleanup);

function Example() {
  const [open, setOpen] = useState(true);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent>
        <DialogTitle>Sure?</DialogTitle>
        <DialogDescription>Details</DialogDescription>
      </DialogContent>
    </Dialog>
  );
}

describe("the Back button and open dialogs", () => {
  it("closes the open dialog first, then reports nothing left to close", async () => {
    render(<Example />);
    expect(await screen.findByText("Sure?")).toBeTruthy();
    let consumed = false;
    await act(async () => { consumed = closeTopOverlay(); });
    expect(consumed).toBe(true);
    await act(async () => {});
    expect(screen.queryByText("Sure?")).toBeNull();
    expect(closeTopOverlay()).toBe(false);
  });
});
