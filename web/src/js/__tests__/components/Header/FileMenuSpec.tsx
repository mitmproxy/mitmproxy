import * as React from "react";
import FileMenu from "../../../components/Header/FileMenu";
import { Provider } from "react-redux";
import { TStore } from "../../ducks/tutils";
import { act, fireEvent, render, screen } from "../../test-utils";
import { setFilter } from "../../../ducks/ui/filter";

describe("FileMenu Component", () => {
    const store = TStore();
    const { asFragment } = render(
        <Provider store={store}>
            <FileMenu />
        </Provider>,
    );

    it("should render correctly", () => {
        expect(asFragment()).toMatchSnapshot();
    });

    it("should use relative paths for flow dumps", async () => {
        const testStore = TStore();
        testStore.dispatch(setFilter("~u /api&v=1"));
        const replace = jest.fn();
        const originalLocation = window.location;
        Object.defineProperty(window, "location", {
            configurable: true,
            value: { ...originalLocation, replace },
        });

        try {
            render(
                <Provider store={testStore}>
                    <FileMenu />
                </Provider>,
            );

            await act(() => fireEvent.click(screen.getByText("File")));
            await act(() => fireEvent.click(screen.getByText("Save")));
            expect(replace).toHaveBeenCalledWith("./flows/dump");

            replace.mockClear();
            await act(() => fireEvent.click(screen.getByText("File")));
            await act(() => fireEvent.click(screen.getByText("Save filtered")));
            expect(replace).toHaveBeenCalledWith(
                "./flows/dump?filter=~u%20%2Fapi%26v%3D1",
            );
        } finally {
            Object.defineProperty(window, "location", {
                configurable: true,
                value: originalLocation,
            });
        }
    });
});
