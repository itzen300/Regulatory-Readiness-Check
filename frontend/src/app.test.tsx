import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import KnowledgeCentre from "./pages/knowledge-centre/KnowledgeCentre";
import Wizard from "./pages/assessment/Wizard";
import Assistant from "./pages/ai-assistant/Assistant";

const json = (data: unknown, status = 200) => Promise.resolve(new Response(JSON.stringify(data), { status, headers: { "Content-Type": "application/json" } }));
const doc = (over = {}) => ({ document_id: "1", document_name: "DPDP Act", document_type: "Act", section_reference: "Section 8(5)", title: "Reasonable security safeguards",
  category: "Security Safeguards", content: "Protect data.", practical_note: "Map to Rule 6.", keywords: [], source_url: "https://www.indiacode.nic.in/x", publication_date: null,
  effective_date: "2099-01-01", version: "v", review_status: "draft_pending_legal_review", ...over });

beforeEach(() => vi.restoreAllMocks());

describe("Knowledge Centre", () => {
  it("renders library results with legal reference, commencement badge and review flag", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      const u = String(url);
      if (u.includes("/knowledge/documents")) return json([doc(), doc({ document_id: "2", source_url: "javascript:alert(1)", section_reference: "Rule X" })]);
      if (u.includes("/knowledge/categories")) return json(["Security Safeguards"]);
      if (u.includes("/knowledge/timeline")) return json([{ date: "2027-05-13", description: "Core obligations", in_force: false, days_remaining: 100 }]);
      return json([]);
    });
    render(<MemoryRouter><KnowledgeCentre /></MemoryRouter>);
    expect(await screen.findByText("Section 8(5)")).toBeInTheDocument();
    expect(screen.getAllByText(/Pending legal review/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Commences 2099-01-01/).length).toBeGreaterThan(0);
    expect(screen.getByText("100 days to go")).toBeInTheDocument();
    // non-http(s) source URLs must never become links
    expect(screen.getAllByRole("link", { name: "Primary source" })).toHaveLength(1);
  });
});

describe("Assessment wizard", () => {
  const qn = (answer: string | null) => ({ assessment_id: "a1", status: "in_progress", profile_complete: false, scope: null, answered: answer ? 1 : 0, total: 1,
    questions: [{ id: "P-03", kind: "profile", section: "Organisation profile", text: "Do you process personal data in India?", help: "", type: "single",
      options: [["yes", "Yes"], ["no", "No"]], control_id: null, answer, evidence: null, note: null }] });

  it("saves an answer through the API and disables completion until the profile is complete", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((_url, init) => {
      if (init?.method === "PUT") return json(qn("yes"));
      return json(qn(null));
    });
    render(<MemoryRouter initialEntries={["/assessments/a1"]}><Routes><Route path="/assessments/:id" element={<Wizard />} /></Routes></MemoryRouter>);
    expect(await screen.findByText(/Do you process personal data in India/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Complete and run gap analysis/ })).toBeDisabled();
    fireEvent.click(screen.getByLabelText("Yes"));
    await waitFor(() => expect(fetchMock.mock.calls.some(([u, i]) => String(u).endsWith("/responses/P-03") && i?.method === "PUT")).toBe(true));
    const put = fetchMock.mock.calls.find(([, i]) => i?.method === "PUT")!;
    expect(JSON.parse(String(put[1]!.body)).answer).toBe("yes");
  });
});

describe("AI assistant", () => {
  it("shows citations and expert-review notice, and renders answer text as text (no HTML injection)", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
      if (String(url).endsWith("/assistant/ask")) return json({
        answer: "**What the law says**\n- Rule 6 requires logs <img src=x onerror=alert(1)> [S1]", citations: [{ id: "S1", label: "Rule 6", type: "Rule", source_url: null, effective_date: "2027-05-13" }],
        refused: false, refusal_reason: null, needs_expert_review: true, review_reasons: ["Breach reporting decisions have legal consequences."], redacted_types: ["EMAIL"],
        used_assessment_context: false, limitations: "Not legal advice.", mode: "extractive" });
      return json([]);
    });
    const { container } = render(<MemoryRouter><Assistant /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "What must we log?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("What the law says")).toBeInTheDocument();
    expect(screen.getByText(/Expert review recommended/)).toBeInTheDocument();
    expect(screen.getByText(/removed from your question/)).toBeInTheDocument();
    expect(container.querySelector("img")).toBeNull();
  });
});
