import * as React from "react";
import classnames from "classnames";
import { useAppSelector } from "../ducks";
import type { ModeState } from "../modes";
import type { ServerInfo } from "../ducks/backendState";
import Icon from "./common/Icon";
import type { IconName } from "./common/Icon";
import { formatListenAddrs } from "./Modes/ServerStatus";
import Regular from "./Modes/Regular";
import Local from "./Modes/Local";
import Wireguard from "./Modes/Wireguard";
import Reverse from "./Modes/Reverse";
import Socks from "./Modes/Socks";
import Upstream from "./Modes/Upstream";
import Dns from "./Modes/Dns";
import Transparent from "./Modes/Transparent";
import * as regular from "../modes/regular";
import * as local from "../modes/local";
import * as wireguard from "../modes/wireguard";
import * as reverse from "../modes/reverse";
import * as socks from "../modes/socks";
import * as upstream from "../modes/upstream";
import * as dns from "../modes/dns";
import * as transparent from "../modes/transparent";

type ModeId =
    | "regular"
    | "local"
    | "wireguard"
    | "reverse"
    | "socks"
    | "upstream"
    | "dns"
    | "transparent";

interface ModeDefinition {
    id: ModeId;
    title: string;
    icon: IconName;
    description: string;
    category: "recommended" | "advanced";
    /** Anchor on https://docs.mitmproxy.org/stable/concepts/modes/ */
    docs: string;
    getSpec: (server: ModeState) => string;
    Detail: React.ComponentType;
}

const MODES: ModeDefinition[] = [
    {
        id: "regular",
        title: "Explicit HTTP(S) Proxy",
        icon: "globe",
        description:
            "You manually configure your client application or device to use an HTTP(S) proxy.",
        category: "recommended",
        docs: "regular-proxy",
        getSpec: regular.getSpec,
        Detail: Regular,
    },
    {
        id: "local",
        title: "Local Applications",
        icon: "laptop",
        description:
            "Transparently intercept applications running on this machine.",
        category: "recommended",
        docs: "local-capture",
        getSpec: local.getSpec,
        Detail: Local,
    },
    {
        id: "wireguard",
        title: "WireGuard Server",
        icon: "shield",
        description:
            "Start a WireGuard™ server and connect an external device for transparent proxying.",
        category: "recommended",
        docs: "wireguard",
        getSpec: wireguard.getSpec as (server: ModeState) => string,
        Detail: Wireguard,
    },
    {
        id: "reverse",
        title: "Reverse Proxy",
        icon: "swap",
        description: "Requests are forwarded to a preconfigured destination.",
        category: "recommended",
        docs: "reverse-proxy",
        getSpec: reverse.getSpec as (server: ModeState) => string,
        Detail: Reverse,
    },
    {
        id: "socks",
        title: "SOCKS Proxy",
        icon: "plug",
        description:
            "You manually configure your client application or device to use a SOCKS5 proxy.",
        category: "advanced",
        docs: "socks-proxy",
        getSpec: socks.getSpec,
        Detail: Socks,
    },
    {
        id: "upstream",
        title: "Upstream Proxy",
        icon: "layers",
        description:
            "An explicit HTTP(S) proxy that forwards all requests to a second HTTP(S) proxy server.",
        category: "advanced",
        docs: "upstream-proxy",
        getSpec: upstream.getSpec as (server: ModeState) => string,
        Detail: Upstream,
    },
    {
        id: "dns",
        title: "DNS Server",
        icon: "server",
        description:
            "A recursive DNS resolver using the host's DNS configuration.",
        category: "advanced",
        docs: "dns-server",
        getSpec: dns.getSpec,
        Detail: Dns,
    },
    {
        id: "transparent",
        title: "Transparent Proxy",
        icon: "route",
        description:
            "You configure your routing table to send traffic through mitmproxy.",
        category: "advanced",
        docs: "transparent-proxy",
        getSpec: transparent.getSpec,
        Detail: Transparent,
    },
];

type StatusKind = "off" | "starting" | "running" | "error" | "unavailable";

interface ModeStatus {
    kind: StatusKind;
    text: string;
}

function modeStatus(
    mode: ModeDefinition,
    servers: ModeState[],
    backend: { [spec: string]: ServerInfo },
    unavailable: string | null,
): ModeStatus {
    if (unavailable) return { kind: "unavailable", text: "Unavailable" };
    const active = servers.filter((s) => s.active);
    if (active.length === 0) return { kind: "off", text: "Off" };
    const infos = active.map((s) => backend[mode.getSpec(s)]);
    if (active.some((s, i) => s.error || infos[i]?.last_exception))
        return { kind: "error", text: "Error" };
    if (infos.some((info) => !info?.is_running))
        return { kind: "starting", text: "Starting…" };
    if (active.length > 1)
        return { kind: "running", text: `${active.length} servers running` };
    const addrs = formatListenAddrs(infos[0]!.listen_addrs);
    return {
        kind: "running",
        text: addrs && mode.id !== "local" ? `Listening on ${addrs}` : "Active",
    };
}

export default function Modes() {
    const modes = useAppSelector((state) => state.modes);
    const {
        platform,
        localModeUnavailable,
        servers: backend,
    } = useAppSelector((state) => state.backendState);

    const unavailable = (id: ModeId): string | null => {
        if (id === "local") return localModeUnavailable;
        if (id === "transparent" && platform.startsWith("win32"))
            return "This mode is only supported on Linux and macOS.";
        return null;
    };

    const [selectedId, setSelectedId] = React.useState<ModeId>(
        () =>
            MODES.find((m) => modes[m.id].some((s) => s.active))?.id ??
            "regular",
    );
    const detailRef = React.useRef<HTMLElement>(null);
    const select = (id: ModeId) => {
        setSelectedId(id);
        // In the stacked layout the details can be below the fold.
        const detail = detailRef.current;
        if (
            detail &&
            detail.getBoundingClientRect().top > window.innerHeight * 0.6
        )
            detail.scrollIntoView?.({ behavior: "smooth", block: "start" });
    };
    const selected = MODES.find((m) => m.id === selectedId)!;
    const selectedUnavailable = unavailable(selected.id);

    const renderItem = (mode: ModeDefinition) => {
        const servers: ModeState[] = modes[mode.id];
        const status = modeStatus(mode, servers, backend, unavailable(mode.id));
        return (
            <li
                key={mode.id}
                className={classnames("mode-list-item", status.kind, {
                    selected: mode.id === selectedId,
                })}
            >
                <button
                    type="button"
                    className="mode-list-select"
                    aria-current={mode.id === selectedId}
                    onClick={() => select(mode.id)}
                >
                    <span className="mode-icon">
                        <Icon name={mode.icon} />
                    </span>
                    <span className="mode-list-text">
                        <span className="mode-list-title">{mode.title}</span>
                        <span className="mode-list-status">
                            <span className="mode-status-dot" />
                            <span className="mode-list-status-text">
                                {status.text}
                            </span>
                        </span>
                    </span>
                </button>
            </li>
        );
    };

    return (
        <div className="modes">
            <div className="modes-content">
                <div className="modes-header">
                    <h2>Intercept Traffic</h2>
                    <p>
                        Configure how you want to intercept traffic with
                        mitmproxy.
                    </p>
                </div>

                <div className="modes-layout">
                    <nav className="mode-list" aria-label="Proxy modes">
                        <h3>Recommended</h3>
                        <ul>
                            {MODES.filter(
                                (m) => m.category === "recommended",
                            ).map(renderItem)}
                        </ul>
                        <h3>Advanced</h3>
                        <ul>
                            {MODES.filter((m) => m.category === "advanced").map(
                                renderItem,
                            )}
                        </ul>
                    </nav>

                    <section className="mode-detail" ref={detailRef}>
                        <div className="mode-detail-header">
                            <span className="mode-icon large">
                                <Icon name={selected.icon} />
                            </span>
                            <div className="mode-detail-heading">
                                <h3 className="mode-title">{selected.title}</h3>
                                <p className="mode-description">
                                    {selected.description}
                                </p>
                            </div>
                            <a
                                className="mode-icon-button mode-docs-link"
                                href={`https://docs.mitmproxy.org/stable/concepts/modes/#${selected.docs}`}
                                target="_blank"
                                rel="noreferrer"
                                title={`${selected.title} documentation`}
                                aria-label={`${selected.title} documentation`}
                            >
                                <Icon name="help" />
                            </a>
                        </div>
                        <div className="mode-detail-body">
                            {selectedUnavailable ? (
                                <div className="mode-unavailable">
                                    <Icon name="warning" />
                                    <span>{selectedUnavailable}</span>
                                </div>
                            ) : (
                                <selected.Detail />
                            )}
                        </div>
                    </section>
                </div>
            </div>
        </div>
    );
}
