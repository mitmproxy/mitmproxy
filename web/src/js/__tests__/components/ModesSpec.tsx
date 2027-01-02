import * as React from "react";
import { within } from "@testing-library/react";
import { act, fireEvent, render, screen } from "../test-utils";
import Modes from "../../components/Modes";
import { TStore } from "../ducks/tutils";
import * as backendState from "../../ducks/backendState";
import { enableFetchMocks } from "jest-fetch-mock";

const listItem = (title: string) =>
    screen.getByText(title, { selector: ".mode-list-title" }).closest("li")!;

test("Modes - shows status in the list and the selected mode's details", async () => {
    enableFetchMocks();
    const store = TStore();
    render(<Modes />, { store });

    // The regular proxy is running in the test store, so it is selected first.
    expect(
        within(listItem("Explicit HTTP(S) Proxy")).getByText(
            "Listening on 127.0.0.1:8080 and [::1]:8080",
        ),
    ).toBeInTheDocument();
    expect(listItem("Explicit HTTP(S) Proxy")).toHaveClass(
        "selected",
        "running",
    );

    await act(() =>
        fireEvent.click(
            within(listItem("WireGuard Server")).getByRole("button"),
        ),
    );
    expect(listItem("WireGuard Server")).toHaveClass("selected");
    expect(
        screen.getByRole("heading", { name: "WireGuard Server" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Configuration file")).toBeInTheDocument();
});

test("Modes - modes are only switched in the detail panel", async () => {
    enableFetchMocks();
    const store = TStore();
    render(<Modes />, { store });
    expect(
        within(screen.getByRole("navigation")).queryByRole("switch"),
    ).toBeNull();

    await act(() =>
        fireEvent.click(within(listItem("SOCKS Proxy")).getByRole("button")),
    );
    await act(() =>
        fireEvent.click(
            screen.getByRole("switch", { name: "Run SOCKS Proxy" }),
        ),
    );
    expect(store.getState().modes.socks[0].active).toBe(true);
});

test("Modes - multiple reverse servers are switched in the detail panel", async () => {
    enableFetchMocks();
    const store = TStore();
    render(<Modes />, { store });
    // The test store has two reverse servers.
    await act(() =>
        fireEvent.click(within(listItem("Reverse Proxy")).getByRole("button")),
    );
    expect(screen.getByText("Server 1")).toBeInTheDocument();
    expect(screen.getByText("Server 2")).toBeInTheDocument();
    await act(() =>
        fireEvent.click(
            screen.getByRole("button", { name: "Add another reverse proxy" }),
        ),
    );
    expect(store.getState().modes.reverse).toHaveLength(3);
});

test("Modes - errors and unavailable modes", async () => {
    enableFetchMocks();
    const store = TStore();
    render(<Modes />, { store });
    act(() =>
        store.dispatch(
            backendState.STATE_UPDATE({
                localModeUnavailable: "Local mode is not supported here.",
                servers: {
                    regular: {
                        description: "HTTP(S) proxy",
                        full_spec: "regular",
                        is_running: false,
                        last_exception: "port already in use",
                        listen_addrs: [],
                        type: "regular",
                    },
                },
            }),
        ),
    );
    expect(listItem("Explicit HTTP(S) Proxy")).toHaveClass("error");
    expect(screen.getByText("port already in use")).toBeInTheDocument();

    expect(listItem("Local Applications")).toHaveClass("unavailable");
    await act(() =>
        fireEvent.click(
            within(listItem("Local Applications")).getByRole("button"),
        ),
    );
    expect(
        screen.getByText("Local mode is not supported here."),
    ).toBeInTheDocument();
});
