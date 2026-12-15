import * as React from "react";
import { enableFetchMocks } from "jest-fetch-mock";
import OptionModal, {
    PureOptionDefault,
} from "../../../components/Modal/OptionModal";
import { fireEvent, render, screen, waitFor } from "../../test-utils";
import { TStore, testState } from "../../ducks/tutils";
import { defaultState as defaultOptions } from "../../../ducks/options";

enableFetchMocks();

describe("OptionModal Component", () => {
    it("leaves the flow table columns to the column picker", () => {
        const store = TStore({
            ...testState,
            options_meta: {
                ...testState.options_meta,
                web_columns: {
                    type: "sequence of str",
                    default: ["path", "method"],
                    value: ["path", "method"],
                    help: "Columns to show in the flow list",
                    choices: undefined,
                },
            },
        });
        render(<OptionModal />, { store });

        expect(screen.getByText("anticache")).toBeInTheDocument();
        expect(screen.queryByText("web_columns")).not.toBeInTheDocument();
    });

    it("filters options by name and help text", () => {
        render(<OptionModal />);
        const search = screen.getByLabelText("Search options");

        // Match by option name (case-insensitive)
        fireEvent.change(search, { target: { value: "LISTEN" } });
        expect(screen.getByText("listen_port")).toBeInTheDocument();
        expect(screen.queryByText("anticache")).not.toBeInTheDocument();

        // Match by help text
        fireEvent.change(search, { target: { value: "304-not-modified" } });
        expect(screen.getByText("anticache")).toBeInTheDocument();
        expect(screen.queryByText("listen_port")).not.toBeInTheDocument();

        // Match multiple space-separated terms across name and help
        fireEvent.change(search, { target: { value: "proxy port" } });
        expect(screen.getByText("listen_port")).toBeInTheDocument();
        expect(screen.queryByText("anticache")).not.toBeInTheDocument();

        // Empty state when nothing matches
        fireEvent.change(search, { target: { value: "nonexistent_option" } });
        expect(screen.getByText("No matching options.")).toBeInTheDocument();
    });

    it("clears the search input via the clear button and keeps focus", () => {
        render(<OptionModal />);
        const search = screen.getByLabelText(
            "Search options",
        ) as HTMLInputElement;

        expect(screen.queryByLabelText("Clear search")).not.toBeInTheDocument();

        fireEvent.change(search, { target: { value: "listen" } });
        const clearBtn = screen.getByLabelText("Clear search");
        expect(clearBtn).toBeInTheDocument();

        fireEvent.mouseDown(clearBtn);
        fireEvent.click(clearBtn);

        expect(search.value).toBe("");
        expect(search).toHaveFocus();
        expect(screen.queryByLabelText("Clear search")).not.toBeInTheDocument();
        expect(screen.getByText("anticache")).toBeInTheDocument();
        expect(screen.getByText("listen_port")).toBeInTheDocument();
    });

    it("stops non-Escape keys and clears active search on Escape before letting Escape bubble", () => {
        const parentKeyDown = jest.fn();
        render(
            <div onKeyDown={parentKeyDown}>
                <OptionModal />
            </div>,
        );
        const search = screen.getByLabelText(
            "Search options",
        ) as HTMLInputElement;

        // Regular keys must not bubble to global flow shortcuts.
        fireEvent.keyDown(search, { key: "d" });
        expect(parentKeyDown).not.toHaveBeenCalled();

        // First Escape with non-empty query clears the search without bubbling.
        fireEvent.change(search, { target: { value: "listen" } });
        fireEvent.keyDown(search, { key: "Escape" });
        expect(search.value).toBe("");
        expect(parentKeyDown).not.toHaveBeenCalled();

        // Keys on the clear button must not bubble to global shortcuts,
        // and Escape on it clears the query and returns focus to the input.
        fireEvent.change(search, { target: { value: "listen" } });
        const clearBtn = screen.getByLabelText("Clear search");
        clearBtn.focus();
        fireEvent.keyDown(clearBtn, { key: " " });
        expect(parentKeyDown).not.toHaveBeenCalled();
        fireEvent.keyDown(clearBtn, { key: "Escape" });
        expect(search.value).toBe("");
        expect(search).toHaveFocus();
        expect(parentKeyDown).not.toHaveBeenCalled();

        // Second Escape with empty query bubbles so the global handler closes the modal.
        fireEvent.keyDown(search, { key: "Escape" });
        expect(parentKeyDown).toHaveBeenCalledTimes(1);
    });

    it("filters modified options and combines with search", () => {
        render(<OptionModal />);
        const modifiedCheckbox = screen.getByLabelText("Modified only");

        // Initially all options are shown.
        expect(screen.getByText("anticache")).toBeInTheDocument();
        expect(screen.getByText("listen_port")).toBeInTheDocument();

        // In testState, only listen_port differs from its default (undefined vs 8080).
        fireEvent.click(modifiedCheckbox);
        expect(screen.getByText("listen_port")).toBeInTheDocument();
        expect(screen.queryByText("anticache")).not.toBeInTheDocument();
        expect(screen.queryByText("body_size_limit")).not.toBeInTheDocument();
        expect(
            screen.queryByText("connection_strategy"),
        ).not.toBeInTheDocument();

        // Combining with search further narrows modified options.
        const search = screen.getByLabelText("Search options");
        fireEvent.change(search, { target: { value: "anticache" } });
        expect(screen.getByText("No matching options.")).toBeInTheDocument();

        // Empty state when no options are modified and search is empty.
        fireEvent.change(search, { target: { value: "" } });
        const cleanStore = TStore({
            ...testState,
            options: {
                ...defaultOptions,
                listen_port: 8080,
            },
        });
        render(<OptionModal />, { store: cleanStore });
        const allCheckboxes = screen.getAllByLabelText("Modified only");
        fireEvent.click(allCheckboxes[1]);
        expect(screen.getByText("No modified options.")).toBeInTheDocument();
    });

    it("resets an option to default and isolates non-Escape keys on controls", async () => {
        fetchMock.resetMocks();
        fetchMock.mockResponseOnce("", { status: 200 });
        const parentKeyDown = jest.fn();
        render(
            <div onKeyDown={parentKeyDown}>
                <OptionModal />
            </div>,
        );

        const modifiedCheckbox = screen.getByLabelText("Modified only");
        fireEvent.keyDown(modifiedCheckbox, { key: " " });
        expect(parentKeyDown).not.toHaveBeenCalled();

        const resetBtn = screen.getByRole("button", {
            name: "Reset listen_port to default",
        });
        fireEvent.keyDown(resetBtn, { key: " " });
        expect(parentKeyDown).not.toHaveBeenCalled();

        fireEvent.click(resetBtn);
        await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
        expect(fetchMock.mock.calls[0][1]?.method).toBe("PUT");
        expect(fetchMock.mock.calls[0][1]?.body).toBe('{"listen_port":8080}');

        fireEvent.keyDown(modifiedCheckbox, { key: "Escape" });
        fireEvent.keyDown(resetBtn, { key: "Escape" });
        expect(parentKeyDown).toHaveBeenCalledTimes(2);
    });
});

describe("PureOptionDefault Component", () => {
    it("should return null when the value is default", () => {
        const { asFragment } = render(
            <PureOptionDefault value="foo" defaultVal="foo" />,
        );
        expect(asFragment()).toMatchSnapshot();
    });

    it("should handle boolean type", () => {
        const { asFragment } = render(
            <PureOptionDefault value={true} defaultVal={false} />,
        );
        expect(asFragment()).toMatchSnapshot();
    });

    it("should handle array", () => {
        let a = [""],
            b = [],
            c = ["c"],
            { asFragment } = render(
                <PureOptionDefault value={a} defaultVal={b} />,
            );
        expect(asFragment()).toMatchSnapshot();

        asFragment = render(
            <PureOptionDefault value={a} defaultVal={c} />,
        ).asFragment;
        expect(asFragment()).toMatchSnapshot();
    });

    it("should handle string", () => {
        const { asFragment } = render(
            <PureOptionDefault value="foo" defaultVal="" />,
        );
        expect(asFragment()).toMatchSnapshot();
    });

    it("should handle null value", () => {
        const { asFragment } = render(
            <PureOptionDefault value="foo" defaultVal={null} />,
        );
        expect(asFragment()).toMatchSnapshot();
    });

    it("returns null when non-empty array matches default and calls onReset when clicked", () => {
        const { container } = render(
            <PureOptionDefault value={["regular"]} defaultVal={["regular"]} />,
        );
        expect(container).toBeEmptyDOMElement();

        const onReset = jest.fn();
        render(
            <PureOptionDefault
                name="listen_port"
                value={9090}
                defaultVal={8080}
                onReset={onReset}
            />,
        );
        const btn = screen.getByRole("button", {
            name: "Reset listen_port to default",
        });
        fireEvent.click(btn);
        expect(onReset).toHaveBeenCalledTimes(1);
    });
});
