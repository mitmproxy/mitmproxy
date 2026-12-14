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

    describe("flow dump downloads", () => {
        const originalLocation = window.location;
        const replace = jest.fn();

        beforeEach(() => {
            Object.defineProperty(window, "location", {
                configurable: true,
                value: { ...originalLocation, replace },
            });
        });
        afterEach(() => {
            replace.mockClear();
            Object.defineProperty(window, "location", {
                configurable: true,
                value: originalLocation,
            });
        });

        it("should use a relative path for Save", async () => {
            render(<FileMenu />);
            await act(() => fireEvent.click(screen.getByText("File")));
            await act(() => fireEvent.click(screen.getByText("Save")));
            expect(replace).toHaveBeenCalledWith("./flows/dump");
        });

        it("should use a relative path and encode the filter for Save filtered", async () => {
            const store = TStore();
            store.dispatch(setFilter("~u /api&v=1"));
            render(<FileMenu />, { store });
            await act(() => fireEvent.click(screen.getByText("File")));
            await act(() => fireEvent.click(screen.getByText("Save filtered")));
            expect(replace).toHaveBeenCalledWith(
                "./flows/dump?filter=~u%20%2Fapi%26v%3D1",
            );
        });
    });
});
