import { render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import App from "./App";
import { Graveyard, stonesFor } from "./components/Graveyard";
import { VerdictPanel } from "./components/VerdictPanel";
import type { Layout, Verdict } from "./api";

afterEach(() => vi.restoreAllMocks());

const layouts: Layout[] = [
  {
    name: "TRANSACT",
    indexed: false,
    length: 20,
    fields: [
      { name: "TRAN-AMT", pic: "S9(9)V9(2)", kind: "display", offset: 0, length: 11, filler: false },
      { name: "TRAN-ID", pic: "X(9)", kind: "alnum", offset: 11, length: 9, filler: false },
      { name: "FILLER", pic: "X(1)", kind: "alnum", offset: 20, length: 1, filler: true },
    ],
  },
];

function verdict(over: Partial<Verdict>): Verdict {
  return {
    contract: "carddemo",
    old: "cobol:RUNJCL",
    new: "python:naive",
    seed: 0,
    equivalent: false,
    cases_run: 3,
    records_compared: 3,
    executions: 40,
    duration_s: 1,
    isolation: "netns",
    fields: { "TRANSACT.TRAN-AMT": { compared: 3, mismatched: 1 }, "TRANSACT.TRAN-ID": { compared: 3, mismatched: 0 } },
    counterexample: {
      inputs: { TCATBALF: [{ "TRAN-CAT-BAL": "1500.00", "TRANCAT-TYPE-CD": "01" }] },
      mismatches: [{ kind: "value", file: "TRANSACT", record: 0, field: "TRAN-AMT", old: "23.73", new: "23.74" }],
      old: "completed",
      new: "completed",
    },
    error: null,
    ...over,
  };
}

it("shows one tombstone per data field and none for FILLER", () => {
  render(<Graveyard stones={stonesFor(layouts, null, false)} casesRun={0} />);
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
  expect(screen.getByLabelText(/TRAN-AMT: awaiting the witness/)).toBeTruthy();
});

it("risen verdict raises every compared stone", () => {
  const v = verdict({
    equivalent: true,
    counterexample: null,
    fields: { "TRANSACT.TRAN-AMT": { compared: 5, mismatched: 0 }, "TRANSACT.TRAN-ID": { compared: 5, mismatched: 0 } },
  });
  const stones = stonesFor(layouts, v, false);
  expect(stones.map((s) => s.state)).toEqual(["risen", "risen"]);
});

it("restless verdict cracks only the diverging field", () => {
  const stones = stonesFor(layouts, verdict({}), false);
  expect(stones.map((s) => s.state)).toEqual(["restless", "uneasy"]);
});

it("verdict panel shows the legacy and port values side by side", () => {
  render(<VerdictPanel verdict={verdict({})} jobId="abc" />);
  const row = screen.getByText("TRANSACT[0].TRAN-AMT").closest("tr")!;
  expect(within(row).getByText("23.73")).toBeTruthy();
  expect(within(row).getByText("23.74")).toBeTruthy();
  expect(screen.getByRole("link", { name: /death certificate/ }).getAttribute("href")).toBe(
    "/api/jobs/abc/certificate?format=html",
  );
});

it("app warns when the API is offline", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("down"));
  render(<App />);
  expect(await screen.findByRole("alert")).toBeTruthy();
});

it("app loads the corpse and offers both ports", async () => {
  const detail = {
    name: "carddemo",
    title: "CardDemo interest calculation (CBACT04C)",
    language: "cobol",
    summary: "Monthly interest.",
    program: "CBACT04C",
    origin: "AWS CardDemo",
    cases: 150,
    outputs: [],
    source: "       IDENTIFICATION DIVISION.\n",
    adapters: [],
    inputs: [],
    output_layouts: layouts,
    ports: [
      { name: "cbact04c", default: true, summary: "Reference.", source: "print(1)\n" },
      { name: "naive", default: false, summary: "Naive.", source: "print(2)\n" },
    ],
    notes: "# T\n\n## Data\n\n- one `two`\n",
    spec: "",
    has_recording: false,
    public: true,
  };
  vi.spyOn(globalThis, "fetch").mockImplementation(async (url) =>
    new Response(JSON.stringify(String(url).endsWith("/api/corpses") ? [detail] : detail)),
  );
  render(<App />);
  expect(await screen.findByRole("heading", { name: /CardDemo interest/ })).toBeTruthy();
  expect(screen.getAllByRole("radio")).toHaveLength(2);
  expect(screen.getByRole("button", { name: "Summon the Witness" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Replay the agent/ })).toBeNull();
});
