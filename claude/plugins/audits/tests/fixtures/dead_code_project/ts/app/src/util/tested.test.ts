import { onlyTested } from "./tested";

test("x", () => expect(onlyTested()).toBe(1));
