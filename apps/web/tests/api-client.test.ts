import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient, ApiClientError } from "@/lib/api-client";

describe("ApiClient", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("parses successful health responses", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: "ok",
          service: "studynest-api",
          environment: "test",
        }),
        { status: 200, headers: { "content-type": "application/json" } }
      )
    );

    const client = new ApiClient("http://localhost:8000");
    const result = await client.getHealth();
    expect(result).toEqual({
      status: "ok",
      service: "studynest-api",
      environment: "test",
    });
  });

  it("maps structured API errors into ApiClientError", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          code: "FORBIDDEN",
          message: "Access denied.",
          request_id: "req-999",
        }),
        { status: 403, headers: { "content-type": "application/json" } }
      )
    );

    const client = new ApiClient("http://localhost:8000");
    await expect(client.request("/api/v1/protected")).rejects.toMatchObject({
      name: "ApiClientError",
      status: 403,
      code: "FORBIDDEN",
      message: "Access denied.",
      requestId: "req-999",
    });
  });

  it("aborts requests when timeout expires", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    );

    const client = new ApiClient("http://localhost:8000", 20);
    try {
      await client.getHealth({ timeoutMs: 20 });
      expect.unreachable("Expected timeout error");
    } catch (err) {
      expect(err).toBeInstanceOf(ApiClientError);
      expect((err as ApiClientError).code).toBe("REQUEST_TIMEOUT");
    }
  });

  it("propagates caller AbortSignal", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementationOnce(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    );

    const controller = new AbortController();
    const client = new ApiClient("http://localhost:8000", 5000);
    const promise = client.getHealth({ signal: controller.signal });
    controller.abort();

    await expect(promise).rejects.toMatchObject({
      code: "REQUEST_ABORTED",
    });
  });
});
