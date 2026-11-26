import { expect, it } from "vitest";
import { useNavigation } from "./navigation";
it("toggles navigation without duplicating server state", () => {
  useNavigation.setState({ expanded: true });
  useNavigation.getState().toggle();
  expect(useNavigation.getState().expanded).toBe(false);
  useNavigation.getState().toggle();
  expect(useNavigation.getState().expanded).toBe(true);
});
