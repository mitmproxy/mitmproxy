import * as React from "react";
import { ChoicesOption, Options } from "../../../components/Modal/OptionInput";
import { fireEvent, render, screen } from "../../test-utils";

describe("BooleanOption Component", () => {
    const BooleanOption = Options["bool"];

    it("should handle onChange", () => {
        const onChangeFn = jest.fn();
        render(<BooleanOption value={true} onChange={onChangeFn} />);
        fireEvent.click(screen.getByText("Enable"));
        expect(onChangeFn).toBeCalled();
    });
});

describe("StringOption Component", () => {
    const StringOption = Options["str"];

    it("should render", async () => {
        render(<StringOption value="foo" onChange={() => 0} />);
    });
});

describe("NumberOption Component", () => {
    const NumberOption = Options["int"];
    const onChangeFn = jest.fn();
    const { asFragment } = render(
        <NumberOption value={1} onChange={onChangeFn} />,
    );

    it("should render correctly", () => {
        expect(asFragment()).toMatchSnapshot();
    });

    it("renders empty string when value is null or undefined and preserves zero", () => {
        const { rerender } = render(
            <NumberOption value={null} onChange={onChangeFn} />,
        );
        const input = screen.getByRole("spinbutton") as HTMLInputElement;
        expect(input.value).toBe("");

        rerender(<NumberOption value={undefined} onChange={onChangeFn} />);
        expect(input.value).toBe("");

        rerender(<NumberOption value={0} onChange={onChangeFn} />);
        expect(input.value).toBe("0");
    });
});

describe("FloatOption Component", () => {
    const FloatOption = Options["float"];

    it("should render correctly", () => {
        const { asFragment } = render(
            <FloatOption value={0.42} onChange={() => 0} />,
        );
        expect(asFragment()).toMatchSnapshot();
    });

    it("renders empty string when value is null or undefined and preserves zero", () => {
        const onChangeFn = jest.fn();
        const { rerender } = render(
            <FloatOption value={null} onChange={onChangeFn} />,
        );
        const input = screen.getByRole("spinbutton") as HTMLInputElement;
        expect(input.value).toBe("");

        rerender(<FloatOption value={undefined} onChange={onChangeFn} />);
        expect(input.value).toBe("");

        rerender(<FloatOption value={0} onChange={onChangeFn} />);
        expect(input.value).toBe("0");
    });

    it("should parse floats", () => {
        const onChangeFn = jest.fn();
        render(<FloatOption value={0.42} onChange={onChangeFn} />);
        const input = screen.getByRole("spinbutton");
        expect(input).toHaveAttribute("step", "any");

        fireEvent.change(input, { target: { value: "1.5" } });
        expect(onChangeFn).toHaveBeenLastCalledWith(1.5);

        fireEvent.change(input, { target: { value: "not-a-number" } });
        expect(onChangeFn).toHaveBeenLastCalledWith(NaN);
    });
});

describe("ChoiceOption Component", () => {
    const onChangeFn = jest.fn();
    const { asFragment } = render(
        <ChoicesOption
            value="a"
            choices={["a", "b", "c"]}
            onChange={onChangeFn}
        />,
    );

    it("should render correctly", () => {
        expect(asFragment()).toMatchSnapshot();
    });
});

describe("StringOption Component", () => {
    const onChangeFn = jest.fn();
    const StringSequenceOption = Options["sequence of str"];
    const { asFragment } = render(
        <StringSequenceOption value={["a", "b"]} onChange={onChangeFn} />,
    );

    it("should render correctly", () => {
        expect(asFragment()).toMatchSnapshot();
    });

    it("syncs external value resets while preserving in-progress newlines", () => {
        const onChange = jest.fn();
        const { rerender } = render(
            <StringSequenceOption value={["a", "b"]} onChange={onChange} />,
        );
        const textarea = screen.getByRole("textbox") as HTMLTextAreaElement;
        expect(textarea.value).toBe("a\nb");

        // User types a trailing newline while editing: parsed lines match ["a", "b"],
        // so rerendering with the same value array keeps the trailing newline intact.
        fireEvent.change(textarea, { target: { value: "a\nb\n" } });
        expect(onChange).toHaveBeenLastCalledWith(["a", "b"]);
        rerender(
            <StringSequenceOption value={["a", "b"]} onChange={onChange} />,
        );
        expect(textarea.value).toBe("a\nb\n");

        // External reset (e.g. Reset button sets value to []) updates the textarea.
        rerender(<StringSequenceOption value={[]} onChange={onChange} />);
        expect(textarea.value).toBe("");
    });
});
