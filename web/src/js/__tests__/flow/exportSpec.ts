import { TFlow } from "../ducks/tutils";

const mockRunCommand = jest.fn();
const mockCopyToClipboard = jest.fn();

jest.mock("../../utils", () => ({
    ...jest.requireActual("../../utils"),
    runCommand: (...args: unknown[]) => mockRunCommand(...args),
    copyToClipboard: (p: Promise<string>) => mockCopyToClipboard(p),
}));

import { copy } from "../../flow/export";

describe("flow export copy", () => {
    afterEach(() => {
        jest.restoreAllMocks();
        mockRunCommand.mockReset();
        mockCopyToClipboard.mockReset();
    });

    it("alerts backend error message without [object Object]", async () => {
        const flow = TFlow();
        mockRunCommand.mockResolvedValue({
            error: "Can't export flow with no request.",
        });
        mockCopyToClipboard.mockImplementation(async (p: Promise<string>) => {
            await p;
        });
        const alertSpy = jest
            .spyOn(window, "alert")
            .mockImplementation(() => {});

        await copy(flow, "curl");
        expect(alertSpy).toHaveBeenCalledWith(
            "Can't export flow with no request.",
        );
    });

    it("copies value when export succeeds", async () => {
        const flow = TFlow();
        mockRunCommand.mockResolvedValue({ value: "curl http://example.com" });
        let copied = "";
        mockCopyToClipboard.mockImplementation(async (p: Promise<string>) => {
            copied = await p;
        });

        await copy(flow, "curl");
        expect(copied).toBe("curl http://example.com");
    });
});
