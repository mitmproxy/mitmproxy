import * as React from "react";
import QRCode from "qrcode";
import { render, screen } from "../../test-utils";
import {
    ServerStatusLine,
    WireguardConfig,
} from "../../../components/Modes/ServerStatus";

jest.mock("qrcode", () => ({ toCanvas: jest.fn() }));

test("WireGuard QR code has a quiet zone", () => {
    render(<WireguardConfig conf={"[Interface]\nPrivateKey = foo"} />);
    expect(QRCode.toCanvas).toHaveBeenCalledWith(
        expect.any(HTMLCanvasElement),
        "[Interface]\nPrivateKey = foo",
        expect.objectContaining({ margin: 4 }),
    );
});

test("ServerStatusLine", () => {
    const info = {
        description: "HTTP(S) proxy",
        full_spec: "regular",
        is_running: true,
        last_exception: null,
        listen_addrs: [["0.0.0.0", 8080] as [string, number]],
        type: "regular",
    };
    const { rerender } = render(<ServerStatusLine backendState={info} />);
    expect(screen.getByText("*:8080")).toBeInTheDocument();

    rerender(
        <ServerStatusLine backendState={{ ...info, is_running: false }} />,
    );
    expect(screen.getByText("HTTP(S) proxy starting...")).toBeInTheDocument();

    rerender(<ServerStatusLine error="port in use" backendState={info} />);
    expect(screen.getByText("port in use")).toBeInTheDocument();
});
