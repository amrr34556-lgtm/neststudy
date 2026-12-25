import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { PricingCatalog } from "@/components/pricing-catalog";
import { ThemeProvider } from "@/components/theme-provider";
import { ThemeSwitcher } from "@/components/theme-switcher";
import { Dialog } from "@/components/ui/dialog";
import { Tabs } from "@/components/ui/tabs";

describe("Phase 1 Design System & Public UI", () => {
  it("switches light/dark/system themes and persists to localStorage", () => {
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");

    render(
      <ThemeProvider>
        <ThemeSwitcher />
      </ThemeProvider>
    );

    const darkBtn = screen.getByRole("button", { name: "Dark theme" });
    fireEvent.click(darkBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("studynest-theme")).toBe("dark");
    expect(darkBtn).toHaveAttribute("aria-pressed", "true");

    const lightBtn = screen.getByRole("button", { name: "Light theme" });
    fireEvent.click(lightBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("studynest-theme")).toBe("light");
  });

  it("toggles PricingCatalog between monthly and yearly prices with annual disclosure", () => {
    render(<PricingCatalog />);

    expect(screen.getByText("$9")).toBeInTheDocument();
    expect(screen.getByText("Billed $9 / month")).toBeInTheDocument();

    const yearlyBtn = screen.getByRole("button", { name: "Yearly billing" });
    fireEvent.click(yearlyBtn);

    expect(yearlyBtn).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("$7")).toBeInTheDocument();
    expect(screen.getByText("Billed $84 / year")).toBeInTheDocument();
  });

  it("closes accessible Dialog on Escape key press", () => {
    const onClose = vi.fn();
    render(
      <Dialog open={true} onClose={onClose} title="Delete item">
        <p>Body content</p>
      </Dialog>
    );

    expect(screen.getByRole("dialog")).toHaveAttribute("aria-modal", "true");
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("switches accessible Tabs panels properly", () => {
    render(
      <Tabs
        ariaLabel="Study views"
        items={[
          { id: "one", label: "Sources", content: <p>Sources panel</p> },
          { id: "two", label: "Citations", content: <p>Citations panel</p> },
        ]}
      />
    );

    expect(screen.getByText("Sources panel")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Citations" }));
    expect(screen.getByText("Citations panel")).toBeInTheDocument();
  });
});
