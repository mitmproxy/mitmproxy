import { copy } from "../../flow/export";
import * as utils from "../../utils";
import { TFlow } from "../ducks/tutils";

describe("flow export copy", () => {
    afterEach(() => {
        jest.restoreAllMocks();
    });

    it("alerts backend error message without [object Object]", async () => {
        const flow = TFlow();
        jest.spyOn(utils, "runCommand").mockResolvedValue({
            error: "Can't export flow with no request.",
        });
        jest.spyOn(utils, "copyToClipboard").mockImplementation(async (p) => {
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
});
