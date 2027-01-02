import * as React from "react";
import { useAppDispatch, useAppSelector } from "../../ducks";
import {
    addServer,
    removeServer,
    setActive,
    setDestination,
    setListenHost,
    setListenPort,
    setProtocol,
} from "../../ducks/modes/reverse";
import type { ReverseState } from "../../modes/reverse";
import { getSpec } from "../../modes/reverse";
import { ReverseProxyProtocols } from "../../backends/consts";
import ValueEditor from "../editors/ValueEditor";
import Icon from "../common/Icon";
import { Field, ListenFields, Section, ServerPanel } from "./ModeControls";

export default function Reverse() {
    const dispatch = useAppDispatch();
    const servers = useAppSelector((state) => state.modes.reverse);
    const backendState = useAppSelector((state) => state.backendState.servers);
    const protocols = Object.values(ReverseProxyProtocols);

    const deleteServer = async (server: ReverseState) => {
        if (server.active) {
            await dispatch(setActive({ server, value: false })).unwrap();
        }
        await dispatch(removeServer(server));
    };

    return (
        <>
            {servers.map((server, i) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label={
                        server.destination
                            ? `Forward to ${server.destination}`
                            : "Run Reverse Proxy"
                    }
                    title={servers.length > 1 ? `Server ${i + 1}` : undefined}
                    onRemove={i > 0 ? () => deleteServer(server) : undefined}
                    setActive={setActive}
                >
                    <Section title="Destination">
                        <Field label="Protocol">
                            <select
                                name="protocols"
                                className="mode-select"
                                value={server.protocol}
                                onChange={(e) =>
                                    dispatch(
                                        setProtocol({
                                            server,
                                            value: e.target
                                                .value as ReverseProxyProtocols,
                                        }),
                                    )
                                }
                            >
                                {protocols.map((prot) => (
                                    <option key={prot} value={prot}>
                                        {prot}
                                    </option>
                                ))}
                            </select>
                        </Field>
                        <Field
                            label="Host"
                            hint="Incoming requests are forwarded to this host."
                        >
                            <ValueEditor
                                className="mode-input mode-input-wide"
                                content={server.destination?.toString() || ""}
                                onEditDone={(value) =>
                                    dispatch(setDestination({ server, value }))
                                }
                                placeholder="example.com"
                            />
                        </Field>
                    </Section>
                    <ListenFields
                        server={server}
                        setListenHost={setListenHost}
                        setListenPort={setListenPort}
                    />
                </ServerPanel>
            ))}
            <button
                type="button"
                className="mode-add-server"
                onClick={() => dispatch(addServer())}
            >
                <Icon name="addSquare" />
                Add another reverse proxy
            </button>
        </>
    );
}
