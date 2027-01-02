import * as React from "react";
import classnames from "classnames";
import { useAppDispatch } from "../../ducks";
import type { ModeState } from "../../modes";
import type { ServerInfo } from "../../ducks/backendState";
import type { createModeUpdateThunk } from "../../ducks/modes/utils";
import ValueEditor from "../editors/ValueEditor";
import Icon from "../common/Icon";
import { ServerStatusLine, WireguardConfig } from "./ServerStatus";

type ModeThunk<T> = ReturnType<typeof createModeUpdateThunk<T>>;

export function ModeSwitch({
    checked,
    onChange,
    label,
}: {
    checked: boolean;
    onChange: () => void;
    label: string;
}) {
    return (
        <input
            type="checkbox"
            role="switch"
            className="mode-switch"
            aria-label={label}
            checked={checked}
            onChange={onChange}
        />
    );
}

export function Field({
    label,
    hint,
    children,
}: {
    label: string;
    hint?: React.ReactNode;
    children: React.ReactNode;
}) {
    return (
        <div className="mode-field">
            <div className="mode-field-label">{label}</div>
            <div className="mode-field-control">
                {children}
                {hint && <div className="mode-field-hint">{hint}</div>}
            </div>
        </div>
    );
}

export function Section({
    title,
    children,
}: {
    title: string;
    children: React.ReactNode;
}) {
    return (
        <div className="mode-section">
            <h5 className="mode-section-title">{title}</h5>
            {children}
        </div>
    );
}

export function ListenFields({
    server,
    setListenHost,
    setListenPort,
    portPlaceholder = "8080",
}: {
    server: ModeState;
    setListenHost: ModeThunk<string | undefined>;
    setListenPort: ModeThunk<number | undefined>;
    portPlaceholder?: string;
}) {
    const dispatch = useAppDispatch();
    return (
        <Section title="Listen address">
            <Field label="Host">
                <ValueEditor
                    className="mode-input"
                    content={server.listen_host || ""}
                    placeholder="(all interfaces)"
                    onEditDone={(value) =>
                        dispatch(setListenHost({ server, value }))
                    }
                />
            </Field>
            <Field label="Port">
                <ValueEditor
                    className="mode-input mode-input-short"
                    content={
                        server.listen_port ? String(server.listen_port) : ""
                    }
                    placeholder={portPlaceholder}
                    onEditDone={(value) =>
                        dispatch(
                            setListenPort({ server, value: parseInt(value) }),
                        )
                    }
                />
            </Field>
        </Section>
    );
}

export function ServerPanel({
    server,
    backendState,
    label,
    setActive,
    title,
    onRemove,
    extraError,
    children,
}: {
    server: ModeState;
    backendState?: ServerInfo;
    label: string;
    setActive: ModeThunk<boolean>;
    title?: string;
    onRemove?: () => void;
    extraError?: string;
    children?: React.ReactNode;
}) {
    const dispatch = useAppDispatch();
    const error =
        server.error || backendState?.last_exception || extraError || undefined;
    return (
        <div
            className={classnames("mode-server", {
                active: server.active,
                error: !!error,
            })}
        >
            {(title || onRemove) && (
                <div className="mode-server-title">
                    <span>{title}</span>
                    {onRemove && (
                        <button
                            type="button"
                            className="mode-icon-button"
                            title="Remove server"
                            aria-label="Remove server"
                            onClick={onRemove}
                        >
                            <Icon name="delete" />
                        </button>
                    )}
                </div>
            )}
            <div className="mode-server-toggle">
                <ModeSwitch
                    checked={server.active}
                    label={label}
                    onChange={() =>
                        dispatch(setActive({ server, value: !server.active }))
                    }
                />
                <div className="mode-server-toggle-text">
                    <div className="mode-server-toggle-label">{label}</div>
                    {error || server.active ? (
                        <ServerStatusLine
                            error={error}
                            backendState={backendState}
                        />
                    ) : (
                        <div className="mode-status-line off">Off</div>
                    )}
                </div>
            </div>
            {!error &&
                backendState?.is_running &&
                backendState.wireguard_conf && (
                    <Section title="Connect a device">
                        <WireguardConfig conf={backendState.wireguard_conf} />
                    </Section>
                )}
            {children && <div className="mode-server-settings">{children}</div>}
        </div>
    );
}
