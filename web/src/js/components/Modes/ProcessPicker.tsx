import * as React from "react";
import classnames from "classnames";
import type { LocalState } from "../../modes/local";
import { useAppDispatch, useAppSelector } from "../../ducks";
import { setSelectedProcesses } from "../../ducks/modes/local";
import type { Process } from "../../ducks/processes";
import { fetchProcesses } from "../../ducks/processes";
import { rpartition } from "../../utils";
import Icon from "../common/Icon";

const splitSelection = (selection: string | undefined): string[] =>
    (selection ?? "")
        .split(/,\s*/)
        .map((p) => p.trim())
        .filter((p) => p !== "");

export default function ProcessPicker({ server }: { server: LocalState }) {
    const dispatch = useAppDispatch();
    const { currentProcesses, isLoading } = useAppSelector(
        (state) => state.processes,
    );
    const { platform } = useAppSelector((state) => state.backendState);
    const [search, setSearch] = React.useState("");

    const selected = splitSelection(server.selectedProcesses);

    // We cannot use the display_name directly because it is exposed by every
    // executable and might lead to unexpected results.
    const processName = (process: Process) => {
        const separator = platform.startsWith("win32") ? "\\" : "/";
        return rpartition(process.executable, separator)[1];
    };

    const setSelection = (names: string[]) =>
        dispatch(setSelectedProcesses({ server, value: names.join(", ") }));

    const toggle = (name: string) =>
        setSelection(
            selected.includes(name)
                ? selected.filter((p) => p !== name)
                : [...selected, name],
        );

    React.useEffect(() => {
        if (currentProcesses.length === 0) dispatch(fetchProcesses());
    }, []);

    // Several instances of the same executable would render identical rows.
    const unique = [
        ...new Map(currentProcesses.map((p) => [p.executable, p])).values(),
    ];
    const filtered = search
        ? unique.filter((p) =>
              processName(p).toLowerCase().includes(search.toLowerCase()),
          )
        : unique;

    const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
        // Keep the app's keyboard shortcuts from firing while typing.
        e.stopPropagation();
        if (e.key === "Enter" && search.trim()) {
            if (!selected.includes(search.trim()))
                setSelection([...selected, search.trim()]);
            setSearch("");
        }
    };

    return (
        <div className="process-picker">
            <div className="process-picker-selection">
                {selected.length === 0 ? (
                    <span className="process-picker-all">
                        Capturing all applications
                    </span>
                ) : (
                    selected.map((p) => (
                        <span key={p} className="selected-process">
                            {p}
                            <button
                                type="button"
                                title={`Remove ${p}`}
                                aria-label={`Remove ${p}`}
                                onClick={() => toggle(p)}
                            >
                                <Icon name="close" />
                            </button>
                        </span>
                    ))
                )}
            </div>

            <div className="process-picker-search">
                <Icon name="search" className="process-picker-search-icon" />
                <input
                    type="text"
                    placeholder="Search running applications, or type a name and press Enter"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    onKeyDown={onKeyDown}
                />
            </div>

            <div className="process-list-header">
                <span>
                    Running applications
                    {!isLoading && ` (${unique.length})`}
                </span>
                <button
                    type="button"
                    className="mode-icon-button"
                    title="Refresh application list"
                    aria-label="Refresh application list"
                    disabled={isLoading}
                    onClick={() => dispatch(fetchProcesses())}
                >
                    <Icon name="refresh" />
                </button>
            </div>
            <ul className="process-list" role="listbox" aria-multiselectable>
                {!search && (
                    <li
                        role="option"
                        aria-selected={selected.length === 0}
                        className={classnames("process-item", {
                            selected: selected.length === 0,
                        })}
                        onClick={() => setSelection([])}
                    >
                        <span className="process-icon process-icon-all">
                            <Icon name="laptop" />
                        </span>
                        <span className="process-name">All applications</span>
                        {selected.length === 0 && <Icon name="confirm" />}
                    </li>
                )}
                {isLoading ? (
                    <li className="process-list-message">
                        <Icon name="loading" className="mode-status-spinner" />
                        Loading applications…
                    </li>
                ) : filtered.length > 0 ? (
                    filtered.map((process) => {
                        const name = processName(process);
                        const isSelected = selected.includes(name);
                        return (
                            <li
                                key={process.executable}
                                role="option"
                                aria-selected={isSelected}
                                className={classnames("process-item", {
                                    selected: isSelected,
                                })}
                                onClick={() => toggle(name)}
                            >
                                <img
                                    className="process-icon"
                                    src={`./executable-icon?path=${process.executable}`}
                                    loading="lazy"
                                    alt=""
                                />
                                <span className="process-name">{name}</span>
                                {isSelected && <Icon name="confirm" />}
                            </li>
                        );
                    })
                ) : (
                    <li className="process-list-message">
                        <span>
                            Press <strong>Enter</strong> to capture traffic for
                            programs matching: <strong>{search}</strong>
                        </span>
                    </li>
                )}
            </ul>
        </div>
    );
}
