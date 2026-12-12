import * as utils from "../../flow/utils";
import { TFlow, TTCPFlow, TUDPFlow } from "../ducks/tutils";
import { TDNSFlow, THTTPFlow } from "../ducks/_tflow";
import type { HTTPFlow, HTTPHeader, HTTPMessage } from "../../flow";

describe("MessageUtils", () => {
    it("should be possible to get first header", () => {
        const tflow = TFlow();
        expect(
            utils.MessageUtils.get_first_header(tflow.request, /header/),
        ).toEqual("qvalue");
        expect(
            utils.MessageUtils.get_first_header(tflow.request, /123/),
        ).toEqual(undefined);
    });

    it("should be possible to get Content-Type", () => {
        const tflow = TFlow();
        tflow.request.headers = [["Content-Type", "text/html"]];
        expect(utils.MessageUtils.getContentType(tflow.request)).toEqual(
            "text/html",
        );
    });

    it("should be possible to match header", () => {
        const h1: HTTPHeader = ["foo", "bar"];
        const msg: HTTPMessage = {
            http_version: "HTTP/1.1",
            headers: [h1],
            timestamp_start: 0,
        };
        expect(utils.MessageUtils.match_header(msg, /foo/i)).toEqual(h1);
        expect(utils.MessageUtils.match_header(msg, /123/i)).toBeFalsy();
    });

    it("should be possible to get content URL", () => {
        const flow = TFlow();
        // request
        const view = "bar";
        expect(
            utils.MessageUtils.getContentURL(flow, flow.request, view),
        ).toEqual(
            "./flows/d91165be-ca1f-4612-88a9-c0f8696f3e29/request/content/bar.json",
        );
        expect(
            utils.MessageUtils.getContentURL(flow, flow.request, ""),
        ).toEqual(
            "./flows/d91165be-ca1f-4612-88a9-c0f8696f3e29/request/content.data",
        );
        // response
        expect(
            utils.MessageUtils.getContentURL(flow, flow.response, view),
        ).toEqual(
            "./flows/d91165be-ca1f-4612-88a9-c0f8696f3e29/response/content/bar.json",
        );
    });
});

describe("RequestUtils", () => {
    it("should be possible prettify url", () => {
        const flow = TFlow();
        expect(utils.RequestUtils.pretty_url(flow.request)).toEqual(
            "http://address:22/path",
        );
    });

    it("should list HTTP/2 and HTTP/3 pseudo-headers", () => {
        const { request } = TFlow();
        expect(utils.RequestUtils.pseudo_headers(request)).toEqual([]);

        request.http_version = "HTTP/2.0";
        request.authority = "example.com";
        expect(utils.RequestUtils.pseudo_headers(request)).toEqual([
            [":method", "GET"],
            [":scheme", "http"],
            [":authority", "example.com"],
            [":path", "/path"],
        ]);

        request.http_version = "HTTP/3";
        request.authority = "";
        expect(utils.RequestUtils.pseudo_headers(request)).toEqual([
            [":method", "GET"],
            [":scheme", "http"],
            [":path", "/path"],
        ]);
    });
});

describe("ResponseUtils", () => {
    it("should list HTTP/2 and HTTP/3 pseudo-headers", () => {
        const response = TFlow().response!;
        expect(utils.ResponseUtils.pseudo_headers(response)).toEqual([]);

        response.http_version = "HTTP/2.0";
        expect(utils.ResponseUtils.pseudo_headers(response)).toEqual([
            [":status", "200"],
        ]);
    });
});

describe("parseUrl", () => {
    it("should be possible to parse url", () => {
        const url = "http://foo:4444/bar";
        expect(utils.parseUrl(url)).toEqual({
            port: 4444,
            scheme: "http",
            host: "foo",
            path: "/bar",
        });

        expect(utils.parseUrl("foo:foo")).toBeFalsy();
    });
});

describe("isValidHttpVersion", () => {
    it("should be possible to validate http version", () => {
        expect(utils.isValidHttpVersion("HTTP/1.1")).toBeTruthy();
        expect(utils.isValidHttpVersion("HTTP//1")).toBeFalsy();
    });
});

describe("statusClass", () => {
    it.each([
        [101, "status-1xx"],
        [200, "status-2xx"],
        [204, "status-2xx"],
        [301, "status-3xx"],
        [404, "status-4xx"],
        [500, "status-5xx"],
        [599, "status-5xx"],
        [700, "status-other"],
        ["NOERROR", "status-other"],
    ])("statusClass(%s) === %s", (code, expected) => {
        expect(utils.statusClass(code)).toBe(expected);
    });
});

it("should be possible to get a start time", () => {
    expect(utils.startTime(THTTPFlow())).toEqual(946681200);
    expect(utils.startTime(TTCPFlow())).toEqual(946681200);
    expect(utils.startTime(TUDPFlow())).toEqual(946681200);
    expect(utils.startTime(TDNSFlow())).toEqual(946681200);
});

it("should be possible to get an end time", () => {
    const f: HTTPFlow = THTTPFlow();
    expect(utils.endTime(f)).toEqual(946681205);
    f.websocket = undefined;
    expect(utils.endTime(f)).toEqual(946681203);
    expect(utils.endTime(TTCPFlow())).toEqual(946681205);
    expect(utils.endTime(TUDPFlow())).toEqual(946681204.5);
    expect(utils.endTime(TDNSFlow())).toEqual(946681201);
});

it("should be possible to get a total size", () => {
    expect(utils.getTotalSize(THTTPFlow())).toEqual(43);
    expect(utils.getTotalSize(TTCPFlow())).toEqual(12);
    expect(utils.getTotalSize(TUDPFlow())).toEqual(12);
    expect(utils.getTotalSize(TDNSFlow())).toEqual(8);
});

describe("getResourceType", () => {
    const httpFlow = (status_code: number, contentType?: string): HTTPFlow => {
        const flow: HTTPFlow = THTTPFlow();
        flow.websocket = undefined;
        flow.response!.status_code = status_code;
        flow.response!.headers = contentType
            ? [["Content-Type", contentType]]
            : [];
        return flow;
    };

    it("classifies non-HTTP flows by their protocol", () => {
        expect(utils.getResourceType(TTCPFlow())).toEqual("tcp");
        expect(utils.getResourceType(TUDPFlow())).toEqual("udp");
        expect(utils.getResourceType(TDNSFlow())).toEqual("dns");
    });

    it("classifies flows over QUIC as quic", () => {
        const flow = TUDPFlow();
        flow.client_conn.tls_version = "QUICv1";
        expect(utils.getResourceType(flow)).toEqual("quic");
    });

    it("classifies websocket flows", () => {
        expect(utils.getResourceType(THTTPFlow())).toEqual("websocket");
    });

    it("falls back to plain without a response", () => {
        const flow: HTTPFlow = THTTPFlow();
        flow.websocket = undefined;
        flow.response = undefined;
        expect(utils.getResourceType(flow)).toEqual("plain");
    });

    it("classifies by status code before content type", () => {
        expect(utils.getResourceType(httpFlow(304, "text/html"))).toEqual(
            "not-modified",
        );
        expect(utils.getResourceType(httpFlow(302, "text/html"))).toEqual(
            "redirect",
        );
    });

    it("classifies by content type", () => {
        expect(utils.getResourceType(httpFlow(200, "image/jpeg"))).toEqual(
            "image",
        );
        expect(
            utils.getResourceType(httpFlow(200, "application/x-javascript")),
        ).toEqual("js");
        expect(utils.getResourceType(httpFlow(200, "text/css"))).toEqual("css");
        expect(utils.getResourceType(httpFlow(200, "text/html"))).toEqual(
            "html",
        );
        expect(utils.getResourceType(httpFlow(200, "foo"))).toEqual("plain");
        expect(utils.getResourceType(httpFlow(200))).toEqual("plain");
    });
});
