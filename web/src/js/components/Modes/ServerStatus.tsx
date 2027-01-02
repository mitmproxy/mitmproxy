import * as React from "react";
import { useEffect, useRef } from "react";
import type { ServerInfo } from "../../ducks/backendState";
import { formatAddress } from "../../utils";
import QRCode from "qrcode";
import Icon from "../common/Icon";

/** Formats a server's listen addresses, collapsing "all interfaces" to `*:port`. */
export function formatListenAddrs(
    listen_addrs: ServerInfo["listen_addrs"],
): string {
    if (listen_addrs.length === 0) return "";
    const all_same_port =
        listen_addrs.length === 1 ||
        (listen_addrs.length === 2 &&
            listen_addrs[0][1] === listen_addrs[1][1]);
    const unbound = listen_addrs.every((addr) =>
        ["::", "0.0.0.0"].includes(addr[0]),
    );
    if (all_same_port && unbound) {
        return formatAddress(["*", listen_addrs[0][1]]);
    }
    return listen_addrs.map(formatAddress).join(" and ");
}

export function ServerStatusLine({
    error,
    backendState,
}: {
    error?: string;
    backendState?: ServerInfo;
}) {
    if (error) {
        return (
            <div className="mode-status-line error">
                <Icon name="error" />
                <span>{error}</span>
            </div>
        );
    }
    if (!backendState) return null;
    const { description: raw, listen_addrs, is_running, type } = backendState;
    const description = raw[0].toUpperCase() + raw.substr(1);
    if (!is_running) {
        return (
            <div className="mode-status-line starting">
                <Icon name="loading" className="mode-status-spinner" />
                <span>{description} starting...</span>
            </div>
        );
    }
    return (
        <div className="mode-status-line running">
            <span className="mode-status-dot" />
            {type === "local" ? (
                <span>{description} is active.</span>
            ) : (
                <span>
                    {description} listening at{" "}
                    <code>{formatListenAddrs(listen_addrs)}</code>
                </span>
            )}
        </div>
    );
}

export function WireguardConfig({ conf }: { conf: string }) {
    const qrCode = useRef(null);
    useEffect(() => {
        if (qrCode.current)
            QRCode.toCanvas(qrCode.current, conf, {
                // Draw the quiet zone into the canvas so that the code stays scannable on dark backgrounds.
                margin: 4,
                scale: 3,
            });
    }, [conf]);
    return (
        <div className="wireguard-config">
            <div className="wireguard-config-qr">
                <h5>Scan with the WireGuard app</h5>
                <canvas ref={qrCode} />
            </div>
            <div className="wireguard-config-text">
                <h5>Or import this configuration</h5>
                <pre>{conf}</pre>
            </div>
        </div>
    );
}
