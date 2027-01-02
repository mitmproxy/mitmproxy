import * as React from "react";
import { useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/transparent";
import {
    setActive,
    setListenHost,
    setListenPort,
} from "../../ducks/modes/transparent";
import { ListenFields, ServerPanel } from "./ModeControls";

export default function Transparent() {
    const servers = useAppSelector((state) => state.modes.transparent);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run Transparent Proxy"
                    setActive={setActive}
                >
                    <ListenFields
                        server={server}
                        setListenHost={setListenHost}
                        setListenPort={setListenPort}
                        portPlaceholder="8080"
                    />
                </ServerPanel>
            ))}
        </>
    );
}
