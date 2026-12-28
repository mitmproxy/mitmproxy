import * as React from "react";
import FilterDocs, {
    groupFilters,
    splitCommands,
} from "../../../components/Header/FilterDocs";
import { enableFetchMocks } from "jest-fetch-mock";
import { fireEvent, render, screen, waitFor } from "../../test-utils";

enableFetchMocks();

const commands: [string, string][] = [
    ["~a", "Match asset in response: CSS, JavaScript, images, fonts."],
    ["~new regex", "Some filter added later"],
    ["~u regex", "URL"],
    ["!", "unary not"],
    ["&", "and"],
    ["(...)", "grouping"],
];

function mockFilterHelp() {
    // FilterDocs caches the help response across instances.
    FilterDocs.xhr = null;
    FilterDocs.doc = undefined as never;
    fetchMock.mockOnceIf("./filter-help", JSON.stringify({ commands }));
}

async function renderDocs(selectHandler = jest.fn()) {
    mockFilterHelp();
    const result = render(<FilterDocs selectHandler={selectHandler} />);
    await waitFor(() => screen.getByText("~u"));
    return { ...result, selectHandler };
}

test("FilterDocs Component", async () => {
    mockFilterHelp();
    const { asFragment } = render(<FilterDocs selectHandler={() => 0} />);
    expect(asFragment()).toMatchSnapshot();
    await waitFor(() => screen.getByText("~u"));
    expect(asFragment()).toMatchSnapshot();
});

test("groups filters by category and keeps unknown ones under Other", () => {
    const { filters, operators } = splitCommands(commands);
    expect(operators.map(([syntax]) => syntax)).toEqual(["!", "&", "(...)"]);
    expect(
        groupFilters(filters).map(({ title, commands }) => [
            title,
            commands.map(([syntax]) => syntax),
        ]),
    ).toEqual([
        ["Host & URL", ["~u regex"]],
        ["Content type", ["~a"]],
        ["Other", ["~new regex"]],
    ]);
});

test("clicking a filter inserts its code", async () => {
    const { selectHandler } = await renderDocs();
    fireEvent.click(screen.getByText("~u"));
    expect(selectHandler).toHaveBeenCalledWith("~u ");
});

test("clicking an operator inserts it", async () => {
    const { selectHandler } = await renderDocs();
    fireEvent.click(screen.getByText("&"));
    expect(selectHandler).toHaveBeenCalledWith("& ");
    fireEvent.click(screen.getByText("(...)"));
    expect(selectHandler).toHaveBeenCalledWith("(...) ");
});
