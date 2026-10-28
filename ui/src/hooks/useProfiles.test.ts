import { act, renderHook, waitFor } from "@testing-library/react";

import { notifyProfilesChanged, useProfiles } from "./useProfiles";

const profile = (id: string) => ({ id, version: 1 });

test("refreshes when profiles change elsewhere", async () => {
  window.pywebview = { api: { get_token: async () => "t" } };
  const responses = [[profile("a")], [profile("a"), profile("b")]];
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(responses.shift() ?? []))));
  const { result } = renderHook(() => useProfiles());
  await waitFor(() => expect(result.current.map((p) => p.id)).toEqual(["a"]));
  act(() => notifyProfilesChanged());
  await waitFor(() => expect(result.current.map((p) => p.id)).toEqual(["a", "b"]));
});
