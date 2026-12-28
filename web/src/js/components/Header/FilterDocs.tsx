import React, { Component } from "react";
import { fetchApi } from "../../utils";
import Icon from "../common/Icon";

type FilterDocsProps = {
    selectHandler: (cmd: string) => void;
};

type FilterCommand = [string, string];

type FilterDocsDoc = {
    commands: FilterCommand[];
};

type FilterDocsStates = {
    doc: FilterDocsDoc;
};

// The backend sends a flat, alphabetical list. Group it by what each filter matches so it is easier to scan.
// Filters not listed here (e.g. newly added ones) end up in "Other".
const FILTER_GROUPS: [string, string[]][] = [
    ["Flow type", ["~all", "~http", "~websocket", "~tcp", "~udp", "~dns"]],
    ["Request & response", ["~q", "~s", "~e", "~m", "~c"]],
    ["Host & URL", ["~d", "~u", "~src", "~dst"]],
    ["Headers", ["~h", "~hq", "~hs"]],
    ["Body", ["~b", "~bq", "~bs"]],
    ["Content type", ["~t", "~tq", "~ts", "~a"]],
    [
        "Markers & metadata",
        [
            "~marked",
            "~marker",
            "~comment",
            "~meta",
            "~replay",
            "~replayq",
            "~replays",
        ],
    ],
];

export function splitCommands(commands: FilterCommand[]) {
    return {
        filters: commands.filter(([syntax]) => syntax.startsWith("~")),
        operators: commands.filter(([syntax]) => !syntax.startsWith("~")),
    };
}

export function groupFilters(
    filters: FilterCommand[],
): { title: string; commands: FilterCommand[] }[] {
    const byCode = new Map(filters.map((cmd) => [cmd[0].split(" ")[0], cmd]));
    const groups = FILTER_GROUPS.map(([title, codes]) => {
        const commands = codes.flatMap((code) => {
            const cmd = byCode.get(code);
            byCode.delete(code);
            return cmd ? [cmd] : [];
        });
        return { title, commands };
    });
    groups.push({ title: "Other", commands: [...byCode.values()] });
    return groups.filter((group) => group.commands.length > 0);
}

// Keep focus in the filter input while clicking an entry, so the popover doesn't close mid-click.
function keepInputFocus(e: React.MouseEvent) {
    e.preventDefault();
}

export default class FilterDocs extends Component<
    FilterDocsProps,
    FilterDocsStates
> {
    // @todo move to redux

    static xhr: Promise<FilterDocsDoc> | null;
    static doc: FilterDocsDoc;

    constructor(props: FilterDocsProps) {
        super(props);
        this.state = { doc: FilterDocs.doc };
    }

    componentDidMount() {
        if (!FilterDocs.xhr) {
            FilterDocs.xhr = fetchApi("/filter-help").then((response) =>
                response.json(),
            );
            FilterDocs.xhr.catch(() => {
                FilterDocs.xhr = null;
            });
        }
        if (!this.state.doc) {
            FilterDocs.xhr.then((doc) => {
                FilterDocs.doc = doc;
                this.setState({ doc });
            });
        }
    }

    render() {
        const { doc } = this.state;
        if (!doc) {
            return <Icon name="loading" className="icon-spin" />;
        }
        const { filters, operators } = splitCommands(doc.commands);
        const select = this.props.selectHandler;
        return (
            <div className="filter-docs">
                {groupFilters(filters).map(({ title, commands }) => (
                    <section key={title} className="filter-docs-section">
                        <h4 className="filter-docs-heading">{title}</h4>
                        {commands.map(([syntax, help]) => {
                            const [code, arg] = syntax.split(" ");
                            return (
                                <button
                                    key={syntax}
                                    type="button"
                                    className="filter-docs-item"
                                    onMouseDown={keepInputFocus}
                                    onClick={() => select(code + " ")}
                                >
                                    <span className="filter-docs-syntax">
                                        <code className="filter-docs-code">
                                            {code}
                                        </code>
                                        {arg && (
                                            <span className="filter-docs-arg">
                                                {arg}
                                            </span>
                                        )}
                                    </span>
                                    <span className="filter-docs-help">
                                        {help}
                                    </span>
                                </button>
                            );
                        })}
                    </section>
                ))}
                {operators.length > 0 && (
                    <section className="filter-docs-section">
                        <h4 className="filter-docs-heading">Operators</h4>
                        <div className="filter-docs-chips">
                            {operators.map(([syntax, help]) => (
                                <button
                                    key={syntax}
                                    type="button"
                                    className="filter-docs-chip"
                                    onMouseDown={keepInputFocus}
                                    onClick={() =>
                                        select(syntax.split(" ")[0] + " ")
                                    }
                                >
                                    <code className="filter-docs-code">
                                        {syntax}
                                    </code>
                                    {help}
                                </button>
                            ))}
                        </div>
                    </section>
                )}
                <a
                    className="filter-docs-link"
                    href="https://mitmproxy.org/docs/latest/concepts-filters/"
                    target="_blank"
                    rel="noreferrer"
                >
                    <Icon name="external" />
                    &nbsp; mitmproxy docs
                </a>
            </div>
        );
    }
}
