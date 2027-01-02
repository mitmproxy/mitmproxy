import * as React from "react";
import { useAppSelector } from "../../ducks";
import { setActive } from "../../ducks/modes/local";
import { getSpec } from "../../modes/local";
import { Section, ServerPanel } from "./ModeControls";
import ProcessPicker from "./ProcessPicker";

export default function Local() {
    const servers = useAppSelector((state) => state.modes.local);
    const backendState = useAppSelector((state) => state.backendState.servers);
    const fetchProcessesError = useAppSelector(
        (state) => state.processes.error,
    );
    return (
        <>
            {servers.map((server) => (
                <ServerPanel
                    key={server.ui_id}
                    server={server}
                    backendState={backendState[getSpec(server)]}
                    label="Intercept local applications"
                    setActive={setActive}
                    extraError={fetchProcessesError}
                >
                    <Section title="Applications">
                        <ProcessPicker server={server} />
                    </Section>
                </ServerPanel>
            ))}
        </>
    );
}
