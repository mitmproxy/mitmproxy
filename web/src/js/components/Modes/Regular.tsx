import * as React from "react";
import { useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/regular";
import {
    setActive,
    setListenHost,
    setListenPort,
} from "../../ducks/modes/regular";
import { ListenFields, ServerPanel } from "./ModeControls";

export default function Regular() {
    const servers = useAppSelector((state) => state.modes.regular);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run HTTP/S Proxy"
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
