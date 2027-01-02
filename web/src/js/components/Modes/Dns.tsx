import * as React from "react";
import { useAppSelector } from "../../ducks";
import { getSpec } from "../../modes/dns";
import { setActive, setListenHost, setListenPort } from "../../ducks/modes/dns";
import { ListenFields, ServerPanel } from "./ModeControls";

export default function Dns() {
    const servers = useAppSelector((state) => state.modes.dns);
    const backendState = useAppSelector((state) => state.backendState.servers);
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Run DNS Server"
                    setActive={setActive}
                >
                    <ListenFields
                        server={server}
                        setListenHost={setListenHost}
                        setListenPort={setListenPort}
                        portPlaceholder="53"
                    />
                </ServerPanel>
            ))}
        </>
    );
}
