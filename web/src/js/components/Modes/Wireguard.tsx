import * as React from "react";
import { useAppDispatch, useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/wireguard";
import {
    setActive,
    setFilePath,
    setListenHost,
    setListenPort,
} from "../../ducks/modes/wireguard";
import ValueEditor from "../editors/ValueEditor";
import { Field, ListenFields, Section, ServerPanel } from "./ModeControls";

export default function Wireguard() {
    const dispatch = useAppDispatch();
    const servers = useAppSelector((state) => state.modes.wireguard);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run WireGuard Server"
                    setActive={setActive}
                >
                    <Section title="Keys">
                        <Field
                            label="Configuration file"
                            hint="Server and client keys are stored here and created on first start."
                        >
                            <ValueEditor
                                className="mode-input mode-input-wide"
                                content={server.file_path || ""}
                                placeholder="~/.mitmproxy/wireguard.conf"
                                onEditDone={(value) =>
                                    dispatch(setFilePath({ server, value }))
                                }
                            />
                        </Field>
                    </Section>
                    <ListenFields
                        server={server}
                        setListenHost={setListenHost}
                        setListenPort={setListenPort}
                        portPlaceholder="51820"
                    />
                </ServerPanel>
            ))}
        </>
    );
}
