import { selectTab } from "./flow";
import * as flowsActions from "../flows";
import * as modalActions from "./modal";
import { tabsForFlow } from "../../components/FlowView";
import { runCommand } from "../../utils";
import type { AppDispatch, RootState } from "../store";

export function onKeyDown(e: KeyboardEvent) {
    //console.debug("onKeyDown", e)
    if (e.ctrlKey || e.metaKey || e.altKey) {
        return () => {};
    }
    const key = e.key;
    return (dispatch: AppDispatch, getState: () => RootState) => {
        const { flows } = getState();
        const selectedFlows = flows.selected;
        const flow = selectedFlows[0];

        switch (key) {
            case "k":
            case "ArrowUp":
                dispatch(flowsActions.selectRelative(flows, -1));
                break;

            case "j":
            case "ArrowDown":
                dispatch(flowsActions.selectRelative(flows, +1));
                break;

            case " ":
            case "PageDown":
                dispatch(flowsActions.selectRelative(flows, +10));
                break;

            case "PageUp":
                dispatch(flowsActions.selectRelative(flows, -10));
                break;

            case "End":
                dispatch(flowsActions.selectRelative(flows, +1e10));
                break;

            case "Home":
                dispatch(flowsActions.selectRelative(flows, -1e10));
                break;

            case "Escape":
                if (getState().ui.modal.activeModal) {
                    dispatch(modalActions.hideModal());
                } else if (selectedFlows.length > 0) {
                    dispatch(flowsActions.select([]));
                } else {
                    return;
                }
                break;

            case "ArrowLeft": {
                if (!flow) return;
                const tabs = tabsForFlow(flow);
                const currentTab = getState().ui.flow.tab;
                const currentTabIndex = tabs.findIndex(
                    (tab) => tab === currentTab,
                );
                const nextTab =
                    tabs[
                        (Math.max(0, currentTabIndex) - 1 + tabs.length) %
                            tabs.length
                    ];
                dispatch(selectTab(nextTab));
                break;
            }

            case "Tab":
            case "ArrowRight": {
                if (!flow) return;
                const tabs = tabsForFlow(flow);
                const currentTab = getState().ui.flow.tab;
                const currentTabIndex = tabs.findIndex(
                    (tab) => tab === currentTab,
                );
                const nextTab =
                    tabs[(Math.max(0, currentTabIndex) + 1) % tabs.length];
                dispatch(selectTab(nextTab));
                break;
            }

            case "Delete":
            case "d": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.remove(selectedFlows));
                break;
            }

            case "n": {
                runCommand("view.flows.create", "get", "https://example.com/");
                break;
            }

            case "D": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.duplicate(selectedFlows));
                break;
            }
            case "a": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.resume(selectedFlows));
                break;
            }
            case "A": {
                dispatch(flowsActions.resumeAll());
                break;
            }

            case "r": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.replay(selectedFlows));
                break;
            }

            case "v": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.revert(selectedFlows));
                break;
            }

            case "x": {
                if (selectedFlows.length === 0) return;
                dispatch(flowsActions.kill(selectedFlows));
                break;
            }

            case "X": {
                dispatch(flowsActions.killAll());
                break;
            }

            case "z": {
                dispatch(flowsActions.clear());
                break;
            }

            default:
                return;
        }
        e.preventDefault();
    };
}
