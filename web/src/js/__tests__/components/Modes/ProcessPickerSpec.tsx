import * as React from "react";
import { act, fireEvent, render, screen } from "../../test-utils";
import ProcessPicker from "../../../components/Modes/ProcessPicker";
import { TStore } from "../../ducks/tutils";
import { enableFetchMocks } from "jest-fetch-mock";
import { useAppSelector } from "../../../ducks";

// Re-render with the latest server state, as the Local panel does.
function Picker() {
    const server = useAppSelector((state) => state.modes.local[0]);
    return <ProcessPicker server={server} />;
}

const PLACEHOLDER =
    "Search running applications, or type a name and press Enter";

function renderPicker() {
    enableFetchMocks();
    return render(<Picker />, { store: TStore() });
}

const selection = (store: ReturnType<typeof TStore>) =>
    store.getState().modes.local[0].selectedProcesses;

test("ProcessPicker - lists processes and filters them", async () => {
    renderPicker();
    expect(screen.getByText("Capturing all applications")).toBeInTheDocument();
    expect(screen.getByText("curl.exe")).toBeInTheDocument();
    expect(screen.getByText("http.exe")).toBeInTheDocument();

    await act(() =>
        fireEvent.change(screen.getByPlaceholderText(PLACEHOLDER), {
            target: { value: "curl" },
        }),
    );
    expect(screen.getByText("curl.exe")).toBeInTheDocument();
    expect(screen.queryByText("http.exe")).not.toBeInTheDocument();
});

test("ProcessPicker - toggles a process", async () => {
    const { store } = renderPicker();
    await act(() => fireEvent.click(screen.getByText("curl.exe")));
    expect(selection(store)).toBe("curl.exe");
    expect(screen.getByRole("option", { name: "curl.exe" })).toHaveClass(
        "selected",
    );

    await act(() =>
        fireEvent.click(screen.getByRole("option", { name: "curl.exe" })),
    );
    expect(selection(store)).toBe("");
});

test("ProcessPicker - adds a custom name with Enter", async () => {
    const { store } = renderPicker();
    const input = screen.getByPlaceholderText(PLACEHOLDER);
    await act(() =>
        fireEvent.change(input, { target: { value: "nonexistent" } }),
    );
    expect(screen.getByText(/Press/)).toBeInTheDocument();
    await act(() => fireEvent.keyDown(input, { key: "Enter" }));
    expect(selection(store)).toBe("nonexistent");

    await act(() =>
        fireEvent.click(
            screen.getByRole("button", { name: "Remove nonexistent" }),
        ),
    );
    expect(selection(store)).toBe("");
});

test("ProcessPicker - all applications resets the selection", async () => {
    const { store } = renderPicker();
    await act(() => fireEvent.click(screen.getByText("curl.exe")));
    await act(() => fireEvent.click(screen.getByText("All applications")));
    expect(selection(store)).toBe("");
});
