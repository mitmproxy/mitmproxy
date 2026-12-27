import * as utils from "../utils";
import { enableFetchMocks } from "jest-fetch-mock";

enableFetchMocks();

describe("formatSize", () => {
    it("should return 0 when 0 byte", () => {
        expect(utils.formatSize(0)).toEqual("0");
    });

    it("should return formatted size", () => {
        expect(utils.formatSize(27104011)).toEqual("25.8mb");
        expect(utils.formatSize(1023)).toEqual("1023b");
    });
});

describe("formatTimeDelta", () => {
    it("should return formatted time", () => {
        expect(utils.formatTimeDelta(3600100)).toEqual("1h");
    });
});

describe("formatTimeStamp", () => {
    it("should return formatted time", () => {
        expect(
            utils.formatTimeStamp(1483228800, { includeMilliseconds: false }),
        ).toEqual("2017-01-01 00:00:00");
        expect(
            utils.formatTimeStamp(1483228800, { includeMilliseconds: true }),
        ).toEqual("2017-01-01 00:00:00.000");
    });
});

describe("formatAddress", () => {
    it("should return formatted addresses", () => {
        expect(utils.formatAddress(["127.0.0.1", 8080])).toEqual(
            "127.0.0.1:8080",
        );
        expect(utils.formatAddress(["::1", 8080])).toEqual("[::1]:8080");
    });
});

describe("reverseString", () => {
    it("should return reversed string", () => {
        const str1 = "abc";
        const str2 = "xyz";
        expect(
            utils.reverseString(str1) > utils.reverseString(str2),
        ).toBeTruthy();
    });
});

describe("fetchApi", () => {
    it("should handle fetch operation", () => {
        utils.fetchApi("http://foo/bar", { method: "POST" });
        expect(fetchMock.mock.calls[0][0]).toEqual("http://foo/bar");
        fetchMock.mockClear();

        utils.fetchApi("http://foo?bar=1", { method: "POST" });
        expect(fetchMock.mock.calls[0][0]).toEqual("http://foo?bar=1");
    });

    it("should be possible to do put request", () => {
        fetchMock.mockClear();
        utils.fetchApi.put("http://foo", [1, 2, 3], {});
        expect(fetchMock.mock.calls[0][0]).toEqual("http://foo");
        expect(fetchMock.mock.calls[0][1]).toEqual(
            expect.objectContaining({
                body: "[1,2,3]",
                credentials: "same-origin",
                method: "PUT",
            }),
        );
        expect(
            (fetchMock.mock.calls[0][1]?.headers as Headers).get(
                "Content-Type",
            ),
        ).toEqual("application/json");
        expect(
            (fetchMock.mock.calls[0][1]?.headers as Headers).has("X-XSRFToken"),
        ).toBeFalsy();
    });
});

describe("getDiff", () => {
    it("should return json object including only the changed keys value pairs", () => {
        const obj1 = { a: 1, b: { foo: 1 }, c: [3] };
        const obj2 = { a: 1, b: { foo: 2 }, c: [4] };
        expect(utils.getDiff(obj1, obj2)).toEqual({ b: { foo: 2 }, c: [4] });
    });
});

describe("copyToClipboard", () => {
    const origClipboard = navigator.clipboard;
    const origClipboardItem = globalThis.ClipboardItem;

    afterEach(() => {
        Object.defineProperty(navigator, "clipboard", {
            value: origClipboard,
            configurable: true,
        });
        globalThis.ClipboardItem = origClipboardItem;
        jest.restoreAllMocks();
    });

    it("writes a text/plain Blob via ClipboardItem", async () => {
        const write = jest.fn().mockResolvedValue(undefined);
        Object.defineProperty(navigator, "clipboard", {
            value: { write },
            configurable: true,
        });
        globalThis.ClipboardItem = jest.fn(
            (items) => items,
        ) as unknown as typeof ClipboardItem;

        await utils.copyToClipboard(Promise.resolve("curl http://example.com"));
        expect(write).toHaveBeenCalledTimes(1);
        const item = write.mock.calls[0][0][0];
        const blob: Blob = await item["text/plain"];
        expect(blob).toBeInstanceOf(Blob);
        expect(blob.type).toBe("text/plain");
    });

    it("rethrows the original error when textPromise rejects", async () => {
        const write = jest.fn(async (items) => {
            await items[0]["text/plain"];
        });
        Object.defineProperty(navigator, "clipboard", {
            value: { write, writeText: jest.fn() },
            configurable: true,
        });
        globalThis.ClipboardItem = jest.fn(
            (items) => items,
        ) as unknown as typeof ClipboardItem;

        await expect(
            utils.copyToClipboard(Promise.reject(new Error("Export failed"))),
        ).rejects.toThrow("Export failed");
    });

    it("falls back to writeText when ClipboardItem write fails", async () => {
        const write = jest.fn().mockRejectedValue(new Error("NotAllowed"));
        const writeText = jest.fn().mockResolvedValue(undefined);
        jest.spyOn(console, "warn").mockImplementation(() => {});
        Object.defineProperty(navigator, "clipboard", {
            value: { write, writeText },
            configurable: true,
        });
        globalThis.ClipboardItem = jest.fn(
            (items) => items,
        ) as unknown as typeof ClipboardItem;

        await utils.copyToClipboard(Promise.resolve("hello"));
        expect(writeText).toHaveBeenCalledWith("hello");
    });
});
