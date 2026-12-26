import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { ReactNode } from "react";
import UploadDocumentsPage from "@/app/(student)/app/documents/upload/page";

const session = vi.hoisted(() => vi.fn());
const complete = vi.hoisted(() => vi.fn());

vi.mock("@/components/auth-provider", () => ({
  useAuth: () => ({ accessToken: "fixture", me: { workspace: { id: "local" } } }),
}));
vi.mock("@/components/shells/student-shell", () => ({
  StudentShell: ({ children }: { children: ReactNode }) => <main>{children}</main>,
}));
vi.mock("@/lib/api-client", () => ({
  apiClient: {
    listSubjects: async () => ({ items: [] }),
    getBaseUrl: () => "https://api.example.invalid",
    createUploadSession: session,
    completeUpload: complete,
  },
}));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it.each([
  ["/api/v1/uploads/file/content", true],
  ["https://objects.example.invalid/direct", false],
])("limits the bearer header to the API session route %s", async (url, authenticated) => {
  session.mockResolvedValue({ upload_id: "file", signed_upload_url: url });
  complete.mockResolvedValue({ status: "ready" });
  const put = vi.fn().mockResolvedValue({ ok: true });
  vi.stubGlobal("fetch", put);
  const { container } = render(<UploadDocumentsPage />);
  const file = new File(["Study notes"], "notes.txt", { type: "text/plain" });
  fireEvent.change(container.querySelector("input[type=file]")!, { target: { files: [file] } });
  fireEvent.click(screen.getByRole("button", { name: "Upload & Index Files" }));
  expect(await screen.findByText(/Indexed and ready for retrieval/)).toBeInTheDocument();
  expect(put).toHaveBeenCalledOnce();
  expect(put.mock.calls[0]?.[1]).toMatchObject({
    body: file, method: "PUT", redirect: "error",
    headers: authenticated ? { Authorization: "Bearer fixture" } : undefined,
  });
  expect(complete).toHaveBeenCalledWith("fixture", "file");
});
