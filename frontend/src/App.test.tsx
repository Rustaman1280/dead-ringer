import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";

afterEach(() => vi.restoreAllMocks());

it("shows API status once the crypt keeper answers", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify({ status: "ok", version: "0.1.0", mode: "local" })),
  );
  render(<App />);
  expect(await screen.findByText(/Crypt keeper awake/)).toBeTruthy();
});

it("warns when the API is offline", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
  render(<App />);
  expect(await screen.findByText(/API offline/)).toBeTruthy();
});
