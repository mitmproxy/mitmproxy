/* eslint-disable react/prop-types */
import React, { useRef, useState } from "react";
import * as modalAction from "../../ducks/ui/modal";
import { type Option, update as updateOptions } from "../../ducks/options";
import { compact, isEmpty, isEqual } from "lodash";
import { useAppDispatch, useAppSelector } from "../../ducks";
import OptionInput from "./OptionInput";
import Icon from "../common/Icon";

// The column picker in Options ▸ Appearance sets this one; a raw list of column names is a second, worse way to edit the same thing.
const HIDDEN_OPTIONS: Option[] = ["web_columns"];

function OptionHelp({ name }: { name: Option }) {
    const help = useAppSelector((state) => state.options_meta[name]?.help);
    return <div className="help-block text-small">{help}</div>;
}

function OptionError({ name }) {
    const error = useAppSelector((state) => state.options_meta[name]?.error);
    if (!error) return null;
    return <div className="text-small text-danger">{error}</div>;
}

const stopNonEscapePropagation = (e: React.KeyboardEvent<HTMLElement>) => {
    if (e.key !== "Escape") {
        e.stopPropagation();
    }
};

export function isOptionModified(value: unknown, defaultVal: unknown): boolean {
    if (Array.isArray(defaultVal)) {
        const currentItems = Array.isArray(value) ? compact(value) : [];
        return !isEqual(currentItems, compact(defaultVal));
    }
    return value !== defaultVal;
}

function formatDefaultValue(defaultVal: unknown): string {
    if (typeof defaultVal === "boolean") {
        return defaultVal ? "true" : "false";
    }
    if (Array.isArray(defaultVal)) {
        return isEmpty(defaultVal) ? "[ ]" : `[ ${defaultVal.join(", ")} ]`;
    }
    if (defaultVal === "") {
        return '""';
    }
    if (defaultVal === null || defaultVal === undefined) {
        return "null";
    }
    return String(defaultVal);
}

type PureOptionDefaultProps = {
    value: unknown;
    defaultVal: unknown;
    name?: Option;
    onReset?: () => void;
};

export function PureOptionDefault({
    value,
    defaultVal,
    name,
    onReset,
}: PureOptionDefaultProps) {
    if (!isOptionModified(value, defaultVal)) {
        return null;
    }
    const displayDefault = formatDefaultValue(defaultVal);
    const resetLabel = name ? `Reset ${name} to default` : "Reset to default";
    return (
        <div className="option-default text-small">
            <span>
                Default: <strong>{displayDefault}</strong>
            </span>
            {onReset && (
                <button
                    type="button"
                    className="btn btn-default btn-xs option-reset"
                    aria-label={resetLabel}
                    title={resetLabel}
                    onClick={onReset}
                    onKeyDown={stopNonEscapePropagation}
                >
                    <Icon name="revert" size={12} /> Reset
                </button>
            )}
        </div>
    );
}

function OptionDefault({ name }: { name: Option }) {
    const dispatch = useAppDispatch();
    const value = useAppSelector((state) => state.options[name]);
    const defaultVal = useAppSelector(
        (state) => state.options_meta[name]?.default,
    );
    return (
        <PureOptionDefault
            name={name}
            value={value}
            defaultVal={defaultVal}
            onReset={() => dispatch(updateOptions(name, defaultVal))}
        />
    );
}

function matchesSearch(
    name: Option,
    help: string | undefined,
    terms: string[],
) {
    if (terms.length === 0) return true;
    const haystack = `${name} ${help ?? ""}`.toLowerCase();
    return terms.every((term) => haystack.includes(term));
}

type OptionSearchProps = {
    value: string;
    onChange: (value: string) => void;
};

function OptionSearch({ value, onChange }: OptionSearchProps) {
    const inputRef = useRef<HTMLInputElement>(null);

    const clear = () => {
        onChange("");
        inputRef.current?.focus();
    };

    const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
        // Clear an active search on Escape instead of closing the modal;
        // once empty, let Escape bubble up to the global handler to close it.
        if (e.key === "Escape") {
            if (value) {
                e.stopPropagation();
                clear();
            }
            return;
        }
        e.stopPropagation();
    };

    return (
        <div className="option-modal-search input-group" onKeyDown={onKeyDown}>
            <span className="input-group-addon">
                <Icon name="search" size={14} />
            </span>
            <input
                ref={inputRef}
                type="text"
                className="input"
                placeholder="Search options..."
                aria-label="Search options"
                value={value}
                autoFocus
                onChange={(e) => onChange(e.target.value)}
            />
            {value && (
                <button
                    type="button"
                    className="option-modal-search-clear"
                    aria-label="Clear search"
                    title="Clear search"
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={clear}
                >
                    <Icon name="close" size={14} />
                </button>
            )}
        </div>
    );
}

export default function OptionModal() {
    const dispatch = useAppDispatch();
    const [query, setQuery] = useState("");
    const [modifiedOnly, setModifiedOnly] = useState(false);
    const optionsMeta = useAppSelector((state) => state.options_meta);
    const currentOptions = useAppSelector((state) => state.options);

    const terms = query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const options = (Object.keys(optionsMeta) as Option[])
        .filter(
            (name) =>
                !HIDDEN_OPTIONS.includes(name) &&
                (!modifiedOnly ||
                    isOptionModified(
                        currentOptions[name],
                        optionsMeta[name]?.default,
                    )) &&
                matchesSearch(name, optionsMeta[name]?.help, terms),
        )
        .sort();

    return (
        <div>
            <div className="modal-header">
                <button
                    type="button"
                    className="close"
                    data-dismiss="modal"
                    onClick={() => dispatch(modalAction.hideModal())}
                >
                    <Icon name="close" />
                </button>
                <div className="modal-title">
                    <h4>Options</h4>
                </div>
                <div className="option-modal-toolbar">
                    <OptionSearch value={query} onChange={setQuery} />
                    <label className="option-modal-modified">
                        <input
                            type="checkbox"
                            checked={modifiedOnly}
                            onChange={(e) => setModifiedOnly(e.target.checked)}
                            onKeyDown={stopNonEscapePropagation}
                        />
                        Modified only
                    </label>
                </div>
            </div>

            <div className="modal-body">
                {options.length > 0 ? (
                    <div className="form-horizontal">
                        {options.map((name) => (
                            <div key={name} className="form-row">
                                <div className="col-6">
                                    <label
                                        className="control-label"
                                        htmlFor={name}
                                    >
                                        {name}
                                    </label>
                                    <OptionHelp name={name} />
                                </div>
                                <div className="col-6">
                                    <OptionInput name={name} />
                                    <OptionError name={name} />
                                    <OptionDefault name={name} />
                                </div>
                            </div>
                        ))}
                    </div>
                ) : (
                    <div className="option-modal-empty text-muted">
                        {modifiedOnly && terms.length === 0
                            ? "No modified options."
                            : "No matching options."}
                    </div>
                )}
            </div>

            <div className="modal-footer"></div>
        </div>
    );
}
