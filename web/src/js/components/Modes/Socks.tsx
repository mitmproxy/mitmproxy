import * as React from "react";
import { useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/socks";
import {
    setActive,
    setListenHost,
    setListenPort,
} from "../../ducks/modes/socks";
import { ListenFields, ServerPanel } from "./ModeControls";

export default function Socks() {
    const servers = useAppSelector((state) => state.modes.socks);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run SOCKS Proxy"
                    setActive={setActive}
                >
                    <ListenFields
                        server={server}
                        setListenHost={setListenHost}
                        setListenPort={setListenPort}
                        portPlaceholder="1080"
                    />
                </ServerPanel>
            ))}
        </>
    );
}
