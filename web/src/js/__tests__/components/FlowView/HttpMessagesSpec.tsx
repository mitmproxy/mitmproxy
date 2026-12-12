import * as React from "react";
import fetchMock, { enableFetchMocks } from "jest-fetch-mock";
import { render, screen, waitFor } from "../../test-utils";
import { Request, Response } from "../../../components/FlowView/HttpMessages";
import { TFlow, TStore, testState } from "../../ducks/tutils";
import type { HTTPFlow } from "../../../flow";

enableFetchMocks();

async function renderWithFlow(ui: React.ReactElement, flow: HTTPFlow) {
    const store = TStore({
        ...testState,
        flows: { ...testState.flows, selected: [flow] },
    });
    const result = render(ui, { store });
    // wait for the body to load, so that it does not update outside of the test
    await waitFor(() => screen.getByText("body"));
    return result;
}

function http2Flow(): HTTPFlow {
    const flow = TFlow();
    flow.request.http_version = "HTTP/2.0";
    flow.request.authority = "example.com";
    flow.response!.http_version = "HTTP/2.0";
    return flow;
}

describe("HTTP/2 pseudo-headers", () => {
    beforeEach(() =>
        fetchMock.mockResponse(
            JSON.stringify({
                text: "body",
                view_name: "Raw",
                description: "",
                syntax_highlight: "none",
            }),
        ),
    );

    it("shows the request's pseudo-headers before the headers", async () => {
        const { container } = await renderWithFlow(<Request />, http2Flow());
        const keys = [...container.querySelectorAll(".kv-key")].map(
            (e) => e.textContent,
        );
        expect(keys).toEqual([
            ":method",
            ":scheme",
            ":authority",
            ":path",
            "header",
            "content-length",
        ]);
        expect(screen.getByText("example.com")).toBeInTheDocument();
    });

    it("shows pseudo-headers read-only", async () => {
        const { container } = await renderWithFlow(<Request />, http2Flow());
        const pseudoHeaders = container.querySelector(".pseudo-headers")!;
        expect(
            pseudoHeaders.querySelector(".inline-input, [contenteditable]"),
        ).toBeNull();
    });

    it("shows the response's :status", async () => {
        await renderWithFlow(<Response />, http2Flow());
        expect(screen.getByText(":status")).toBeInTheDocument();
    });

    it("shows no pseudo-headers for HTTP/1.1", async () => {
        const { container } = await renderWithFlow(<Request />, TFlow());
        expect(container.querySelector(".pseudo-headers")).toBeNull();
    });
});
