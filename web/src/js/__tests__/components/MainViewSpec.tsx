import * as React from "react";
import MainView from "../../components/MainView";
import { render, screen } from "../test-utils";

test("MainView exposes a single main landmark", () => {
    render(<MainView />);
    expect(screen.getAllByRole("main")).toHaveLength(1);
});
