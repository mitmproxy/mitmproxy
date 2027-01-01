import * as React from "react";
import Timing from "../../../components/FlowView/Timing";
import type { HTTPFlow } from "../../../flow";
import { THTTPFlow } from "../../ducks/_tflow";
import { render } from "../../test-utils";

describe("Timing", () => {
    const renderRows = (flow: HTTPFlow) => {
        const { container } = render(<Timing flow={flow} />);
        return Array.from(container.querySelectorAll("tr")).map((tr) =>
            Array.from(tr.querySelectorAll("td")).map((td) => td.textContent),
        );
    };

    const httpFlow = (): HTTPFlow => {
        const flow: HTTPFlow = THTTPFlow();
        flow.server_conn = undefined;
        flow.client_conn.timestamp_start = 0;
        flow.client_conn.timestamp_tls_setup = undefined;
        flow.client_conn.timestamp_end = undefined;
        flow.request.timestamp_start = 0;
        flow.request.timestamp_end = 0;
        flow.response!.timestamp_start = 1;
        flow.response!.timestamp_end = 2;
        return flow;
    };

    it("should render timestamps and deltas relative to zero", () => {
        expect(renderRows(httpFlow())).toEqual([
            ["Client conn. established:", "1970-01-01 00:00:00.000(0ms)"],
            ["First request byte:", "1970-01-01 00:00:00.000"],
            ["Request complete:", "1970-01-01 00:00:00.000(0ms)"],
            ["First response byte:", "1970-01-01 00:00:01.000(1s)"],
            ["Response complete:", "1970-01-01 00:00:02.000(2s)"],
        ]);
    });

    it("should omit missing timestamps", () => {
        const flow = httpFlow();
        flow.request.timestamp_end = undefined;
        // @ts-expect-error The backend sends null for missing timestamps.
        flow.response!.timestamp_end = null;
        expect(renderRows(flow).map(([title]) => title)).toEqual([
            "Client conn. established:",
            "First request byte:",
            "First response byte:",
        ]);

        flow.response = undefined;
        expect(renderRows(flow).map(([title]) => title)).toEqual([
            "Client conn. established:",
            "First request byte:",
        ]);
    });
});
