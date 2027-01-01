import * as React from "react";
import FlowColumns from "../../../components/FlowTable/FlowColumns";
import { TFlow, TTCPFlow, TUDPFlow } from "../../ducks/tutils";
import { render } from "../../test-utils";
import type { Flow } from "../../../flow";

test("should render columns", async () => {
    const tflow = TFlow();
    Object.entries(FlowColumns).forEach(([name, Col]) => {
        const { asFragment } = render(
            <table>
                <tbody>
                    <tr>
                        <Col flow={tflow} rowNumber={0} />
                    </tr>
                </tbody>
            </table>,
        );
        expect(asFragment()).toMatchSnapshot(name);
    });
});

test("index column should display rowNumber + 1", () => {
    const tflow = TFlow();
    const { container: c1 } = render(
        <table>
            <tbody>
                <tr>
                    <FlowColumns.index flow={tflow} rowNumber={0} />
                </tr>
            </tbody>
        </table>,
    );
    expect(c1.querySelector(".col-index")!.textContent).toBe("1");

    const { container: c2 } = render(
        <table>
            <tbody>
                <tr>
                    <FlowColumns.index flow={tflow} rowNumber={4} />
                </tr>
            </tbody>
        </table>,
    );
    expect(c2.querySelector(".col-index")!.textContent).toBe("5");
});

describe("Flowcolumns Components", () => {
    function testFlowColumn(elem) {
        const { asFragment } = render(
            <table>
                <tbody>
                    <tr>{elem}</tr>
                </tbody>
            </table>,
        );
        expect(asFragment()).toMatchSnapshot();
    }

    it("should render IconColumn", () => {
        const testIconColumn = (flow: Flow) =>
            testFlowColumn(<FlowColumns.icon flow={flow} rowNumber={0} />);

        // TCP
        let tcpflow = TTCPFlow();
        testIconColumn(tcpflow);
        // plain
        const tflow = { ...TFlow(), websocket: undefined };
        testIconColumn(tflow);
        // not modified
        tflow.response.status_code = 304;
        testIconColumn(tflow);
        // redirect
        tflow.response.status_code = 302;
        testIconColumn(tflow);
        // image
        const imageFlow = { ...TFlow(), websocket: undefined };
        imageFlow.response.headers = [["Content-Type", "image/jpeg"]];
        testIconColumn(imageFlow);
        // javascript
        const jsFlow = { ...TFlow(), websocket: undefined };
        jsFlow.response.headers = [
            ["Content-Type", "application/x-javascript"],
        ];
        testIconColumn(jsFlow);
        // css
        const cssFlow = { ...TFlow(), websocket: undefined };
        cssFlow.response.headers = [["Content-Type", "text/css"]];
        testIconColumn(cssFlow);
        // html
        const htmlFlow = { ...TFlow(), websocket: undefined };
        htmlFlow.response.headers = [["Content-Type", "text/html"]];
        testIconColumn(htmlFlow);
        // default
        const fooFlow = { ...TFlow(), websocket: undefined };
        fooFlow.response.headers = [["Content-Type", "foo"]];
        testIconColumn(fooFlow);
        // no response
        const noResponseFlow = { ...TFlow(), response: undefined };
        testIconColumn(noResponseFlow);
    });

    it("should pick the icon matching the resource type", () => {
        const tflow = { ...TFlow(), websocket: undefined };
        tflow.response.status_code = 302;
        const { container } = render(
            <table>
                <tbody>
                    <tr>
                        <FlowColumns.icon flow={tflow} rowNumber={0} />
                    </tr>
                </tbody>
            </table>,
        );
        expect(container.querySelector(".col-icon")).toHaveAttribute(
            "title",
            "redirect",
        );
        expect(container.querySelector(".col-icon svg")).toHaveClass(
            "icon-redirect",
        );
    });

    it("should render pathColumn", () => {
        let tflow = TFlow();
        testFlowColumn(<FlowColumns.path flow={tflow} rowNumber={0} />);

        tflow.error.msg = "Connection killed.";
        tflow.intercepted = true;
        testFlowColumn(<FlowColumns.path flow={tflow} rowNumber={0} />);
    });

    it("should render TimeColumn", () => {
        let tflow = TFlow();
        testFlowColumn(<FlowColumns.time flow={tflow} rowNumber={0} />);

        const noResponseFlow = { ...tflow, response: undefined };
        testFlowColumn(
            <FlowColumns.time flow={noResponseFlow} rowNumber={0} />,
        );
    });

    describe("timestamps", () => {
        const renderCells = (flow: Flow) => {
            const { container } = render(
                <table>
                    <tbody>
                        <tr>
                            <FlowColumns.timestamp flow={flow} rowNumber={0} />
                            <FlowColumns.time flow={flow} rowNumber={0} />
                        </tr>
                    </tbody>
                </table>,
            );
            return Array.from(container.querySelectorAll("td")).map(
                (td) => td.textContent,
            );
        };

        // The backend sends null for missing timestamps.
        it.each([
            ["zero start", 0, 1, "1970-01-01 00:00:00.000", "1s"],
            ["zero start and end", 0, 0, "1970-01-01 00:00:00.000", "0ms"],
            ["zero end", -1, 0, "1969-12-31 23:59:59.000", "1s"],
            ["zero duration", 1, 1, "1970-01-01 00:00:01.000", "0ms"],
            ["positive timestamps", 1, 4, "1970-01-01 00:00:01.000", "3s"],
            ["undefined start", undefined, 1, "...", "..."],
            ["null start", null, 1, "...", "..."],
            ["undefined end", 0, undefined, "1970-01-01 00:00:00.000", "..."],
            ["null end", 0, null, "1970-01-01 00:00:00.000", "..."],
        ])("should render %s", (_, start, end, timestamp, time) => {
            const flow = { ...TFlow(), websocket: undefined };
            flow.request.timestamp_start = start as number;
            flow.response.timestamp_end = end as number;
            expect(renderCells(flow)).toEqual([timestamp, time]);
        });

        it("should render TCP and UDP flows with zero start", () => {
            const tcpFlow = TTCPFlow();
            tcpFlow.client_conn.timestamp_start = 0;
            tcpFlow.server_conn!.timestamp_end = 2;
            const udpFlow = TUDPFlow();
            udpFlow.client_conn.timestamp_start = 0;
            udpFlow.messages_meta.timestamp_last = 2;
            for (const flow of [tcpFlow, udpFlow]) {
                expect(renderCells(flow)).toEqual([
                    "1970-01-01 00:00:00.000",
                    "2s",
                ]);
            }
        });

        it("should render a flow without a response", () => {
            const flow = {
                ...TFlow(),
                websocket: undefined,
                response: undefined,
            };
            flow.request.timestamp_start = 0;
            expect(renderCells(flow)).toEqual([
                "1970-01-01 00:00:00.000",
                "...",
            ]);
        });
    });

    it("should render CommentColumn", () => {
        const tflow = TFlow();
        testFlowColumn(<FlowColumns.comment flow={tflow} rowNumber={0} />);
    });

    it("should render the status column across all status code ranges", () => {
        const statusCell = (status_code: number) => {
            const tflow = TFlow();
            tflow.response.status_code = status_code;
            const { container } = render(
                <table>
                    <tbody>
                        <tr>
                            <FlowColumns.status flow={tflow} rowNumber={0} />
                        </tr>
                    </tbody>
                </table>,
            );
            return container.querySelector(".col-status")!.textContent;
        };

        for (const status_code of [103, 200, 304, 404, 500]) {
            expect(statusCell(status_code)).toContain(String(status_code));
        }

        // no response -> empty status cell
        const noResponseFlow = { ...TFlow(), response: undefined };
        const { container } = render(
            <table>
                <tbody>
                    <tr>
                        <FlowColumns.status
                            flow={noResponseFlow}
                            rowNumber={0}
                        />
                    </tr>
                </tbody>
            </table>,
        );
        expect(container.querySelector(".col-status")!.textContent).toBe("");
    });
});
