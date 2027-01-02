import * as React from "react";
import { useAppDispatch, useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/upstream";
import {
    setActive,
    setDestination,
    setListenHost,
    setListenPort,
} from "../../ducks/modes/upstream";
import ValueEditor from "../editors/ValueEditor";
import { Field, ListenFields, Section, ServerPanel } from "./ModeControls";

export default function Upstream() {
    const dispatch = useAppDispatch();
    const servers = useAppSelector((state) => state.modes.upstream);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run HTTP/S Proxy with upstream proxy"
                    setActive={setActive}
                >
                    <Section title="Upstream proxy">
                        <Field
                            label="Address"
                            hint="All requests are forwarded to this proxy."
                        >
                            <ValueEditor
                                className="mode-input mode-input-wide"
                                content={server.destination?.toString() || ""}
                                onEditDone={(value) =>
                                    dispatch(setDestination({ server, value }))
                                }
                                placeholder="http://example.com:8080"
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
        </>
    );
}
